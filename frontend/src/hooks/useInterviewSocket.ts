import { useCallback, useEffect, useRef, useState } from "react";
import { InterviewAudioQueue } from "./interviewAudioQueue";
import { InterviewStreamingAudio, supportsStreamingInterviewAudio } from "./interviewStreamingAudio";
import { getWebSocketBaseUrl } from "../api/client";
import type { DsaQuestion } from "../types";

export interface TranscriptMessage {
  role: "ai" | "user" | "system";
  text: string;
}

export interface DsaWorkspaceState {
  active: boolean;
  question?: DsaQuestion;
  durationMinutes: number;
  startedAt?: number;
  submitLimit: number;
  supportedLanguages?: string[];
  lastReview?: DsaExecutionResult;
}

export interface InterviewStatus {
  state: string;
  message: string;
}

export interface CodeSnapshot {
  code: string;
  language: string;
  explanation: string;
}

export interface DsaExecutionResult {
  action?: "run" | "submit";
  final_submission?: boolean;
  status?: string;
  all_passed?: boolean;
  message?: string;
  executor?: string;
  language?: string;
  submit_count?: number;
  submit_limit?: number;
  passed?: number;
  total?: number;
  stdout?: string;
  stderr?: string;
  compile_output?: string;
  results?: Array<Record<string, unknown>>;
}

const BARGE_MIN_RMS = 0.08;
const BARGE_AMBIENT_MULTIPLIER = 3.5;
const BARGE_REQUIRED_FRAMES = 3;
const BARGE_MIN_MS = 200;
const BARGE_COOLDOWN_MS = 1500;
const BARGE_RECOVERY_MS = 1400;

export function useInterviewSocket(sessionId: number | undefined, token: string | null) {
  const [status, setStatus] = useState<InterviewStatus>({ state: "idle", message: "Ready to start" });
  const [messages, setMessages] = useState<TranscriptMessage[]>([]);
  const [dsa, setDsa] = useState<DsaWorkspaceState>({ active: false, durationMinutes: 15, submitLimit: 5 });
  const [partialTranscript, setPartialTranscript] = useState("");
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(null);
  const [serviceWarning, setServiceWarning] = useState("");
  const [isConnected, setConnected] = useState(false);
  const [isComplete, setComplete] = useState(false);
  const [error, setError] = useState("");
  const [currentRoundIndex, setCurrentRoundIndex] = useState(0);
  const [wasRestored, setWasRestored] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const processorRef = useRef<ScriptProcessorNode | AudioWorkletNode | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const audioQueueRef = useRef<InterviewAudioQueue | null>(null);
  const streamingAudioRef = useRef<InterviewStreamingAudio | null>(null);
  const ignoredResponsesRef = useRef(new Set<string>());
  const latestResponseRef = useRef<string | undefined>(undefined);
  const preRollRef = useRef<Int16Array[]>([]);
  const [pendingModeAck, setPendingModeAck] = useState(false);
  const aiSpeakingRef = useRef(false);
  const aiThinkingRef = useRef(false);
  const bargeInUntilRef = useRef(0);
  const bargeAmbientRef = useRef(0.018);
  const bargeSpeechFramesRef = useRef(0);
  const bargeSpeechStartRef = useRef(0);
  const lastBargeAudioAtRef = useRef(0);
  const bargeRecoveryTimerRef = useRef<number | null>(null);
  const activeStreamRef = useRef<{ role: TranscriptMessage["role"]; text: string; id: string } | null>(null);
  const completedRef = useRef(false);
  const startingRef = useRef(false);
  const legacyAudioIdRef = useRef(0);
  const connectionGenerationRef = useRef(0);

  const sendJson = useCallback((payload: Record<string, unknown>) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify(payload));
  }, []);

  const appendMessage = useCallback((role: TranscriptMessage["role"], text: string) => {
    if (!text.trim()) return;
    setMessages((items) => [...items, { role, text }]);
  }, []);

  useEffect(() => {
    if (pendingModeAck && dsa.active) {
      // ACK only after React has committed the workspace state.
      sendJson({ type: "mode_switch_ack", target_mode: "leetcode" });
      setPendingModeAck(false);
    }
  }, [pendingModeAck, dsa.active, sendJson]);

  const teardown = useCallback(() => {
    processorRef.current?.disconnect();
    sourceRef.current?.disconnect();
    streamRef.current?.getTracks().forEach((track) => track.stop());
    audioContextRef.current?.close().catch(() => undefined);
    audioQueueRef.current?.cancel();
    streamingAudioRef.current?.cancel();
    activeStreamRef.current = null;
    preRollRef.current = [];
    if (bargeRecoveryTimerRef.current !== null) {
      window.clearTimeout(bargeRecoveryTimerRef.current);
      bargeRecoveryTimerRef.current = null;
    }
    processorRef.current = null;
    sourceRef.current = null;
    streamRef.current = null;
    audioContextRef.current = null;
    aiSpeakingRef.current = false;
    aiThinkingRef.current = false;
    bargeSpeechFramesRef.current = 0;
    bargeSpeechStartRef.current = 0;
  }, []);

  const stop = useCallback(() => {
    connectionGenerationRef.current++;
    wsRef.current?.close();
    wsRef.current = null;
    teardown();
    setConnected(false);
    setStatus({ state: "ended", message: "Interview ended" });
  }, [teardown]);

  useEffect(() => () => {
    connectionGenerationRef.current++;
    wsRef.current?.close();
    wsRef.current = null;
    teardown();
  }, [teardown]);

  const playAudio = useCallback((base64Audio: string) => {
    aiSpeakingRef.current = true;
    audioQueueRef.current?.enqueue({ response_id: `legacy_${++legacyAudioIdRef.current}`, data: base64Audio, sequence: 0, segmented: false });
  }, [sendJson]);

  const start = useCallback(async (preferences?: { deliveryCoaching?: boolean; confidenceBefore?: number; cloudAudio?: boolean }) => {
    if (startingRef.current || wsRef.current?.readyState === WebSocket.OPEN || wsRef.current?.readyState === WebSocket.CONNECTING) return;
    if (!sessionId || !token) {
      setError("Missing session or auth token.");
      return;
    }
    startingRef.current = true;
    const generation = connectionGenerationRef.current;
    try {
    setError("");
    setPartialTranscript("");
    setServiceWarning("");
    setRemainingSeconds(null);
    setComplete(false);
    completedRef.current = false;
    const streamingSupported = supportsStreamingInterviewAudio();
    streamingAudioRef.current = streamingSupported ? new InterviewStreamingAudio(
      () => { aiSpeakingRef.current = true; aiThinkingRef.current = false; },
      (id) => {
        aiSpeakingRef.current = Boolean(streamingAudioRef.current?.busy);
        sendJson({ type: "audio_done", response_id: id });
        if (!aiSpeakingRef.current) setStatus({ state: "listening", message: "Your turn" });
      },
      (id) => sendJson({ type: "audio_started", response_id: id }),
      () => setError("Audio playback is unavailable. Read the question in the transcript and answer when ready."),
    ) : null;
    ignoredResponsesRef.current.clear();
    activeStreamRef.current = null;
    audioQueueRef.current = new InterviewAudioQueue(
      (data) => new Audio(`data:audio/mpeg;base64,${data}`),
      () => { aiSpeakingRef.current = true; aiThinkingRef.current = false; },
      (id) => {
        aiSpeakingRef.current = Boolean(audioQueueRef.current?.busy);
        sendJson({ type: "audio_done", response_id: id });
        if (!aiSpeakingRef.current) setStatus({ state: "listening", message: "Your turn" });
      },
      () => setError("Audio playback is unavailable. Read the question in the transcript and answer when ready."),
    );
    setStatus({ state: "connecting", message: "Requesting microphone access" });

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        sampleRate: 16000,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true
      }
    });
    if (generation !== connectionGenerationRef.current) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    streamRef.current = stream;
    const audioContext = new AudioContext({ sampleRate: 16000 });
    audioContextRef.current = audioContext;
    const source = audioContext.createMediaStreamSource(stream);
    let processor: ScriptProcessorNode | AudioWorkletNode;
    try {
      await audioContext.audioWorklet.addModule(`${import.meta.env.BASE_URL}interview-pcm-worklet.js`);
      processor = new AudioWorkletNode(audioContext, "interview-pcm");
    } catch {
      processor = audioContext.createScriptProcessor(4096, 1, 1);
      setServiceWarning("Using compatibility microphone capture; interruption responsiveness may be slower.");
    }
    if (generation !== connectionGenerationRef.current) { processor.disconnect(); return; }
    sourceRef.current = source;
    processorRef.current = processor;

    const options = new URLSearchParams({ token });
    if (streamingSupported) options.set("streaming_audio", "true");
    if (preferences?.deliveryCoaching) options.set("delivery_coaching", "true");
    if (preferences?.confidenceBefore) options.set("confidence_before", String(preferences.confidenceBefore));
    if (preferences?.cloudAudio) options.set("cloud_audio", "true");
    const ws = new WebSocket(`${getWebSocketBaseUrl()}/interview/${sessionId}?${options}`);
    wsRef.current = ws;

    const sendPcm = (pcm: Int16Array) => {
      const socket = wsRef.current;
      if (!socket || socket.readyState !== WebSocket.OPEN) return;
      let energy = 0;
      for (let index = 0; index < pcm.length; index += 1) {
        const sample = pcm[index] / 32768;
        energy += sample * sample;
      }
      const rms = Math.sqrt(energy / Math.max(1, pcm.length));
      if (aiSpeakingRef.current || aiThinkingRef.current) {
        preRollRef.current = [...preRollRef.current.slice(-5), pcm];
        const now = Date.now();
        const ambient = bargeAmbientRef.current;
        const speechThreshold = Math.max(aiSpeakingRef.current ? BARGE_MIN_RMS : 0.065, ambient * BARGE_AMBIENT_MULTIPLIER);
        const isSpeechLike = rms >= speechThreshold;

        if (!isSpeechLike) {
          bargeAmbientRef.current = ambient * 0.96 + rms * 0.04;
          bargeSpeechFramesRef.current = 0;
          bargeSpeechStartRef.current = 0;
          return;
        }

        if (now < bargeInUntilRef.current) return;

        if (bargeSpeechFramesRef.current === 0) {
          bargeSpeechStartRef.current = now;
        }
        bargeSpeechFramesRef.current += 1;

        const sustainedSpeech = now - bargeSpeechStartRef.current >= BARGE_MIN_MS;
        const enoughFrames = bargeSpeechFramesRef.current >= BARGE_REQUIRED_FRAMES;
        if (!sustainedSpeech || !enoughFrames) return;

        bargeInUntilRef.current = now + BARGE_COOLDOWN_MS;
        lastBargeAudioAtRef.current = now;
        bargeSpeechFramesRef.current = 0;
        bargeSpeechStartRef.current = 0;
        audioQueueRef.current?.cancel();
        streamingAudioRef.current?.cancel();
        if (latestResponseRef.current) ignoredResponsesRef.current.add(latestResponseRef.current);
        activeStreamRef.current = null;
        aiSpeakingRef.current = false;
        aiThinkingRef.current = false;
        sendJson({ type: "interrupt" });
        for (const frame of preRollRef.current.slice(0, -1)) socket.send(frame.buffer);
        preRollRef.current = [];
        setStatus({ state: "listening", message: "Interrupted. Listening to you..." });
        if (bargeRecoveryTimerRef.current !== null) {
          window.clearTimeout(bargeRecoveryTimerRef.current);
        }
        bargeRecoveryTimerRef.current = window.setTimeout(() => {
          const quietSinceInterrupt = Date.now() - lastBargeAudioAtRef.current >= BARGE_RECOVERY_MS;
          if (quietSinceInterrupt && !aiSpeakingRef.current && !aiThinkingRef.current) {
            setStatus({ state: "listening", message: "Listening..." });
          }
        }, BARGE_RECOVERY_MS);
      }
      socket.send(pcm.buffer);
    };
    if (processor instanceof AudioWorkletNode) processor.port.onmessage = (event: MessageEvent<ArrayBuffer>) => sendPcm(new Int16Array(event.data));
    else processor.onaudioprocess = (event) => {
      const input = event.inputBuffer.getChannelData(0);
      sendPcm(Int16Array.from(input, value => Math.round(Math.max(-1, Math.min(1, value)) * (value < 0 ? 32768 : 32767))));
    };

    source.connect(processor);
    processor.connect(audioContext.destination);

    ws.onopen = () => {
      if (wsRef.current !== ws || generation !== connectionGenerationRef.current) return;
      setConnected(true);
      setStatus({ state: "connected", message: "Connected. Waiting for the interviewer." });
    };

    ws.onmessage = (event) => {
      if (wsRef.current !== ws) return;
      if (typeof event.data !== "string") return;
      let payload: any;
      try {
        payload = JSON.parse(event.data);
      } catch {
        return;
      }

      const responseId = payload.response_id ? String(payload.response_id) : undefined;
      if (responseId && ignoredResponsesRef.current.has(responseId)) return;
      if (responseId) latestResponseRef.current = responseId;
      if (payload.type === "clear") {
        if (responseId) ignoredResponsesRef.current.add(responseId);
        audioQueueRef.current?.cancel(responseId);
        streamingAudioRef.current?.cancel(responseId);
        activeStreamRef.current = null;
        aiSpeakingRef.current = false;
        aiThinkingRef.current = false;
        return;
      }

      if (payload.type === "ping") {
        sendJson({ type: "pong" });
        return;
      }
      if (payload.type === "transcript_partial") {
        setPartialTranscript(String(payload.text || ""));
        return;
      }
      if (payload.type === "transcript_committed") {
        setPartialTranscript("");
        return; // Existing user-text event remains the single accepted transcript append.
      }
      if (payload.type === "service_degraded") {
        setServiceWarning(String(payload.message || "Using a fallback speech service."));
        return;
      }
      if (payload.type === "time_budget") {
        setRemainingSeconds(Number(payload.remaining_seconds));
        if (payload.phase === "coding") setDsa(current => ({ ...current,
          startedAt: Date.now() - (900 - Number(payload.remaining_seconds)) * 1000, durationMinutes: 15 }));
        return;
      }
      if (payload.type === "session_restored") {
        const restored: TranscriptMessage[] = Array.isArray(payload.messages)
          ? payload.messages
              .map((message: Record<string, unknown>) => ({
                role: message.role === "user" ? "user" as const : "ai" as const,
                text: String(message.content || "")
              }))
              .filter((message: TranscriptMessage) => message.text.trim())
          : [];
        setMessages(restored);
        setCurrentRoundIndex(Number(payload.current_round_index || 0));
        setWasRestored(true);
        setStatus({ state: "listening", message: "Session restored. Continue from the active round." });
        return;
      }
      if (payload.type === "round_transition") {
        setCurrentRoundIndex(Number(payload.current_round_index || 0));
        return;
      }
      if (payload.type === "status") {
        aiThinkingRef.current = payload.state === "thinking" || payload.state === "processing";
        setStatus({ state: payload.state || "status", message: payload.message || "Working..." });
        return;
      }
      if (payload.type === "interviewer_redirect") {
        aiThinkingRef.current = true;
        bargeInUntilRef.current = Date.now() + 4000;
        setStatus({ state: "thinking", message: "Interviewer preparing a focused follow-up" });
        return;
      }
      if (payload.type === "text") {
        appendMessage(payload.role === "user" ? "user" : "ai", payload.text || "");
        return;
      }
      if (payload.type === "text_stream_start") {
        const role = payload.role === "user" ? "user" : "ai";
        activeStreamRef.current = { role, text: "", id: String(payload.stream_id || "") };
        setMessages((items) => [...items, { role, text: "" }]);
        return;
      }
      if (payload.type === "text_delta") {
        if (!activeStreamRef.current || activeStreamRef.current.id !== String(payload.stream_id || "")) return;
        const delta = String(payload.text || "");
        activeStreamRef.current = {
          role: activeStreamRef.current?.role || "ai",
          id: activeStreamRef.current.id,
          text: `${activeStreamRef.current?.text || ""}${delta}`
        };
        setMessages((items) => {
          if (items.length === 0) return [{ role: activeStreamRef.current?.role || "ai", text: delta }];
          const next = [...items];
          const last = next[next.length - 1];
          next[next.length - 1] = { ...last, text: `${last.text}${delta}` };
          return next;
        });
        return;
      }
      if (payload.type === "text_stream_end") {
        if (activeStreamRef.current?.id === String(payload.stream_id || "")) activeStreamRef.current = null;
        return;
      }
      if (payload.type === "audio") {
        if (responseId) audioQueueRef.current?.enqueue({ response_id: responseId, data: String(payload.data || ""), sequence: Number(payload.sequence || 0), segmented: Boolean(payload.segmented) });
        else playAudio(payload.data || "");
        return;
      }
      if (payload.type === "audio_start") {
        if (responseId) streamingAudioRef.current?.start(responseId);
        return;
      }
      if (payload.type === "audio_chunk") {
        if (responseId) streamingAudioRef.current?.append(responseId, String(payload.data || ""), Number(payload.sequence || 0));
        return;
      }
      if (payload.type === "audio_end") {
        if (responseId) {
          if (streamingAudioRef.current) streamingAudioRef.current.end(responseId);
          else audioQueueRef.current?.end(responseId);
        }
        return;
      }
      if (payload.type === "speaking_done") {
        if (!audioQueueRef.current?.busy) {
          aiSpeakingRef.current = false;
          aiThinkingRef.current = false;
          setStatus({ state: "listening", message: "Your turn" });
        }
        return;
      }
      if (payload.type === "mode_switch" && payload.target_mode === "leetcode") {
        if (payload.round_order) setCurrentRoundIndex(Math.max(0, Number(payload.round_order) - 1));
        const question = payload.question || {};
        const durationMinutes = Number(payload.duration_minutes || 15);
        setDsa({
          active: true,
          question,
          durationMinutes,
          startedAt: Date.now() - (durationMinutes * 60 - Number(payload.remaining_seconds ?? durationMinutes * 60)) * 1000,
          submitLimit: Number(payload.submit_limit || 5),
          supportedLanguages: Array.isArray(payload.supported_languages) ? payload.supported_languages : ["python", "java"]
        });
        setStatus({ state: "dsa", message: "Coding workspace active" });
        setPendingModeAck(true);
        return;
      }
      if (payload.type === "mode_switch_ack_required") {
        setPendingModeAck(true);
        return;
      }
      if (payload.type === "dsa_intro") {
        appendMessage("ai", payload.message || "Let's begin the coding segment.");
        return;
      }
      if (payload.type === "dsa_review") {
        const result = {
          ...(payload.result || {}),
          action: payload.action || (payload.kind === "submit_result" ? "submit" : "run"),
          final_submission: Boolean(payload.final_submission)
        };
        setDsa((current) => ({ ...current, lastReview: result }));
        const message = result.message || "Code execution result received.";
        appendMessage("system", String(message));
        return;
      }
      if (payload.type === "dsa_timer_update") {
        setDsa((current) => ({
          ...current,
          lastReview: current.lastReview || { status: "snapshot_saved", message: payload.message || "Progress captured." }
        }));
        return;
      }
      if (payload.type === "dsa_segment_complete") {
        setDsa((current) => ({ ...current, active: false }));
        appendMessage("system", payload.message || "DSA segment complete.");
        return;
      }
      if (payload.type === "interview_complete") {
        completedRef.current = true;
        setComplete(true);
        setStatus({ state: "complete", message: payload.message || "Interview complete" });
        wsRef.current?.close();
        wsRef.current = null;
        teardown();
        setConnected(false);
      }
    };

    ws.onerror = () => {
      if (wsRef.current !== ws || generation !== connectionGenerationRef.current) return;
      setError("Interview connection error.");
      setStatus({ state: "error", message: "Connection error" });
    };

    ws.onclose = () => {
      if (generation !== connectionGenerationRef.current || (wsRef.current && wsRef.current !== ws)) return;
      wsRef.current = null;
      setConnected(false);
      teardown();
      if (!completedRef.current) setStatus({ state: "closed", message: "Connection closed" });
    };
    } catch (exc) {
      teardown();
      setError(exc instanceof Error ? exc.message : "Could not start microphone or interview connection");
      setStatus({ state: "error", message: "Could not start interview" });
    } finally {
      startingRef.current = false;
    }
  }, [appendMessage, playAudio, sendJson, sessionId, teardown, token]);

  const sendCodeSnapshot = useCallback((snapshot: CodeSnapshot) => {
    sendJson({ type: "code_snapshot", ...snapshot });
  }, [sendJson]);

  const runCode = useCallback((snapshot: CodeSnapshot) => {
    sendJson({ type: "run_code", ...snapshot });
  }, [sendJson]);

  const submitCode = useCallback((snapshot: CodeSnapshot) => {
    sendJson({ type: "submit_code", ...snapshot });
  }, [sendJson]);

  const finishDsa = useCallback((snapshot: CodeSnapshot) => {
    sendJson({ type: "dsa_done", next_action: "continue_normal", ...snapshot });
    setDsa((current) => ({ ...current, active: false }));
  }, [sendJson]);

  return {
    status,
    messages,
    dsa,
    isConnected,
    isComplete,
    error,
    currentRoundIndex,
    wasRestored,
    partialTranscript,
    remainingSeconds,
    serviceWarning,
    start,
    stop,
    sendCodeSnapshot,
    runCode,
    submitCode,
    finishDsa
  };
}
