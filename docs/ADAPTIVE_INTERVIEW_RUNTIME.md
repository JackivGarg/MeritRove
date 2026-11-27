# Adaptive interview runtime

Implemented in the existing runtime; no database migration, execution-engine replacement, or deployment is included.

## Live flow

Preparation creates the topic/round outline, prepares the existing DSA question/helper analysis when needed, and caches the personalized verbal opening plus synthesized AI audio where available.

Normal voice turns use one adaptive LangGraph decision for grounded answer evidence, the next question, and topic routing. The decision header is validated before candidate-facing text reaches speech. Private evaluation JSON is never spoken. The separate DSA subgraph keeps the existing planner/private-helper behavior. Hybrid chooses its coding boundary adaptively and returns to uncovered verbal topics afterward. Company follows configured round order with round-local recent conversation and supported summaries.

The verbal interview aims for 6–10 minutes using soft pacing, not a forced turn limit. All selected topics remain in the coverage ledger. This means an unusually broad selection can take longer; a topic cap was deliberately not introduced. Opening difficulty ramps from easy toward the selected ceiling. Stretch evidence cannot become a selected-level penalty.

LeetCode silence decisions, approach questions, run/submit debugging, private 2B analysis, approximately 30-second snapshots, approximately 90-second unsolicited-intervention cooldown, and at most one successful-submit closing question are preserved. Coding time is 10 minutes for every difficulty. A workspace acknowledgment gates coding introductions; a missing acknowledgment produces a reconnect error instead of proceeding invisibly.

## Responsiveness and interruptions

- Prepared opening audio avoids a model/TTS call after joining, when preparation succeeded.
- The verbal path uses provider streaming and starts sentence-level speech generation as text arrives. Supported browsers consume incremental MP3 through MediaSource; others receive ordered complete audio segments.
- A continuous WebSocket receiver consumes interrupts and playback acknowledgments while the model is busy. It retains subsequent candidate audio and other controls.
- Response generations reject stale text/audio. An interrupted answer is amended under its original answer ID in a fresh graph thread; serialized checkpoints prevent an older snapshot overwriting the correction.
- Closing speech finishes playback before `interview_complete`. Microphone resources are released on navigation/disconnect.
- Playback failures are surfaced with transcript fallback. An early playback acknowledgment cannot leave the microphone re-gated after model completion. Stale connection/playback callbacks cannot affect a replacement connection.
- Transient graph errors release the turn lock, cancel and clear partial output, and recover from accepted pre-turn history in a fresh graph thread. Receiver failures also cancel in-flight speech.
- Longer-answer review runs off the normal turn path: review opportunities around 90 and 180 seconds; early redirection only for clear repetition/off-topic drift, not pauses, accent, or slow speech.

`GROQ_INTERVIEW_STREAM_PRIMARY` selects the verbal streaming model (default `openai/gpt-oss-20b`). Existing DSA and cold-report model routes are unchanged. `VOICE_SILENCE_FRAMES` defaults to 5 (about 1.28 seconds with current PCM frame size); tune against real microphones to avoid cutting off pauses. Provider transport timeout is 12 seconds with no SDK retries on this path; failover is permitted only before any content was received.

### Measured limitation

A warm synthetic live-provider turn measured approximately **1.4 seconds to model/text completion and 5.5 seconds to first generated audio**. This excludes endpointing, STT, network/client buffering, and actual speaker playback. The provider emitted one coalesced content chunk in that sample despite streaming being requested. Edge TTS remains the main measured delay. The 2–3-second spoken-response goal is **not yet achieved or guaranteed**. No paid voice provider was enabled.

The benchmark can be rerun with `venv\Scripts\python.exe -m scripts.benchmark_interview_turn --live`; it calls configured providers and may consume quota. Runtime diagnostics distinguish model time, first text/audio, STT, utterance-end-to-first-audio, and browser playback-start acknowledgment. Production quality needs repeated p50/p95 measurements, not a single sample.

## Reports, privacy, and learning

Full accepted answers and stable `[A#]` references survive report generation and amended-turn replay. Scores are nullable: malformed, unsupported, uncertain, or missing evidence cannot become a default score. Answer coaching uses exact supported excerpts; practice actions include observable success criteria. Progress comparisons require comparable topic/difficulty/assistance/rubric evidence and explicitly disclose small samples or missing comparisons. Recent supported report evidence informs later personalization.

Delivery coaching and before/after confidence self-ratings are opt-in. Raw candidate audio is transient and not persisted. Only consented approximate VAD/STT-derived measurements are retained; endpoint silence is excluded. Delivery coaching runs after technical evaluation in a separate optional call and cannot alter scores. Self-ratings are labeled as self-reports, not psychological inference. No assessment is made from accent, pauses, or speaking speed.

Existing session/event JSON, reports, candidate memory, and temporary live-state storage are reused. Owned-session authorization precedes confidence retrieval/save; prior report lookups are candidate-scoped and bounded. No production database mutation or deployment was performed by the implementation checks.

## Verification and release checklist

Verification completed: **83 focused backend tests passed; 29 frontend tests passed; frontend production build and Python compilation passed.** The frontend build retains its large-bundle warning. This is not a claim that the entire repository test suite or a production deployment was verified.

Focused regression tests cover adaptive routing, coverage, company order, Hybrid return routing, exact evidence, cached openings, malformed private tails, streaming provider flags, audio ordering, stale suppression, interruptions, final playback acknowledgment, opt-in boundaries, and isolated SQLite ownership/history queries. Existing LeetCode/company/report reliability suites are included.

Backend check: `venv\Scripts\python.exe -m unittest backend.tests.test_adaptive_interviewer backend.tests.test_interview_transport backend.tests.test_voice_runtime backend.tests.test_interview_coaching backend.tests.test_interview_stream_provider backend.tests.test_dsa_planner_flow backend.tests.test_company_mode_flow backend.tests.test_report_reliability backend.tests.test_runtime_reliability backend.tests.test_platform_transition backend.tests.test_platform_foundation`. Frontend checks, from `frontend`: `npm test` and `npm run build`.

Manual verification still required: the in-app browser bridge was unavailable in this environment, including a retry during the follow-up integration pass. The latency measurement above was not rerun during that pass and remains a single synthetic sample.

1. Join Normal with a real microphone; confirm cached opening, one focused follow-up, supported personalization, and every selected topic covered.
2. Pause naturally, interrupt during thinking and speech, and add an answer; check echo rejection and no lost first words or stale playback.
3. Check Chrome/Edge incremental MP3 playback and a browser without MP3 MediaSource support; test permission denial, navigation, and reconnect.
4. Exercise LeetCode easy/medium/hard: immediate workspace, 10-minute timer, approach clarification, silent coding, Python/Java run/submit errors, passing submission, and final-question limit.
5. Exercise Hybrid and Company workspace acknowledgments, round order, remaining verbal coverage, and final closing playback. Simulate missing acknowledgment and provider failure.
6. Verify opt-out reports have no delivery measurements; opt-in reports keep delivery/self-ratings separate from technical scoring. Inspect amended-answer citations and insufficient-evidence labels.
7. Measure utterance-end-to-browser-playback p50/p95 with real speech. Decide whether to authorize a faster voice provider if the free provider remains too slow.

The old multi-node verbal graph builder remains only for offline compatibility/comparison; the live entry point uses the new adaptive verbal and existing-behavior DSA subgraphs.
