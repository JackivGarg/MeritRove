/** Development-only browser fixture. Synthetic tone, no microphone/network/account. */
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { useInterviewSocket } from "../src/hooks/useInterviewSocket";

const stats = { packets: 0, packetSamples: 0, acks: 0, tracks: [] as MediaStreamTrack[] };
let fixtureSocket: FixtureSocket;
let sourceContext: AudioContext | null = null;
class FixtureSocket {
  static OPEN = 1; static CONNECTING = 0;
  readyState = 0;
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror = null;
  constructor() {
    fixtureSocket = this;
    window.setTimeout(() => { this.readyState = 1; this.onopen?.(); this.emit({ type: "status", state: "listening", message: "Synthetic protocol connection" }); }, 10);
  }
  send(data: string | ArrayBuffer) {
    if (typeof data === "string") { if (JSON.parse(data).type === "audio_done") stats.acks++; }
    else { stats.packets++; stats.packetSamples = data.byteLength / 2; }
  }
  emit(data: object) { this.onmessage?.({ data: JSON.stringify(data) }); }
  close() { this.readyState = 3; this.onclose?.(); }
}
window.WebSocket = FixtureSocket as unknown as typeof WebSocket;
Object.defineProperty(navigator.mediaDevices, "getUserMedia", { value: async () => {
  sourceContext = new AudioContext({ sampleRate: 48000 });
  await sourceContext.resume();
  const tone = sourceContext.createOscillator();
  const gain = sourceContext.createGain(); gain.gain.value = 0.12;
  const destination = sourceContext.createMediaStreamDestination();
  tone.connect(gain); gain.connect(destination); tone.start();
  stats.tracks = destination.stream.getTracks();
  return destination.stream;
} });

function Harness() {
  const socket = useInterviewSocket(900001, "synthetic-local-token");
  const [, update] = useState(0);
  useEffect(() => { const timer = setInterval(() => update(n => n + 1), 100); return () => clearInterval(timer); }, []);
  return <main style={{ fontFamily: "system-ui", padding: 30, maxWidth: 900 }}>
    <h1>Interview V2 protocol QA</h1>
    <p>Synthetic audio only. No real microphone, backend, credentials, or external providers.</p>
    <button onClick={() => socket.start()}>Start synthetic interview</button>{" "}
    <button disabled={!socket.isConnected} onClick={() => {
      fixtureSocket.emit({ type: "time_budget", phase: "verbal", remaining_seconds: 895 });
      fixtureSocket.emit({ type: "transcript_partial", turn_id: "t1", text: "I chose Redis" });
    }}>Show partial transcript</button>{" "}
    <button disabled={!socket.isConnected} onClick={() => {
      fixtureSocket.emit({ type: "transcript_committed", turn_id: "t1", answer_id: "A1", text: "I chose Redis for idempotency." });
      fixtureSocket.emit({ type: "text", role: "user", text: "I chose Redis for idempotency." });
      fixtureSocket.emit({ type: "text_stream_start", role: "ai", stream_id: "r1", response_id: "r1" });
      fixtureSocket.emit({ type: "text_delta", role: "ai", stream_id: "r1", response_id: "r1", text: "What happened if two requests arrived together?" });
      fixtureSocket.emit({ type: "text_stream_end", role: "ai", stream_id: "r1", response_id: "r1" });
      fixtureSocket.emit({ type: "clear", response_id: "r1" });
      fixtureSocket.emit({ type: "text_delta", stream_id: "r1", response_id: "r1", text: "STALE OUTPUT MUST NOT APPEAR" });
      fixtureSocket.emit({ type: "audio_end", response_id: "r2", segments: 0 });
      fixtureSocket.emit({ type: "service_degraded", message: "Synthetic unavailable-provider fallback" });
    }}>Commit and test stale rejection</button>{" "}
    <button onClick={() => { socket.stop(); sourceContext?.close(); }}>Stop and release audio</button>
    <p>Status: {socket.status.message}</p>
    <p>Packets: {stats.packets}; samples per packet: {stats.packetSamples}; playback ACKs: {stats.acks}</p>
    <p>Capture tracks: {stats.tracks.map(t => t.readyState).join(", ") || "not started"}</p>
    <p>Remaining: {socket.remainingSeconds ?? "unknown"}</p>
    <p>Partial: {socket.partialTranscript || "none"}</p>
    <p>Warning: {socket.serviceWarning || "none"}</p>
    <p>Error: {socket.error || "none"}</p>
    <h2>Accepted transcript</h2>
    {socket.messages.map((m, i) => <p key={i}>{m.role}: {m.text}</p>)}
  </main>;
}
createRoot(document.getElementById("root")!).render(<Harness />);
