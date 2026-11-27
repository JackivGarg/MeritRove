import { describe, expect, it, vi } from "vitest";
import { InterviewAudioQueue } from "./interviewAudioQueue";

function harness() {
  const audios: Array<{ play: ReturnType<typeof vi.fn>; pause: ReturnType<typeof vi.fn>; onended: (() => void) | null; onerror: (() => void) | null }> = [];
  const done = vi.fn();
  const start = vi.fn();
  const queue = new InterviewAudioQueue(() => {
    const audio = { play: vi.fn(async () => {}), pause: vi.fn(), onended: null, onerror: null };
    audios.push(audio);
    return audio;
  }, start, done);
  return { queue, audios, done, start };
}

describe("interview audio queue", () => {
  it("plays sentences in order without overlap and ACKs only the final segment", () => {
    const { queue, audios, done } = harness();
    queue.enqueue({ response_id: "r1", data: "second", sequence: 1, segmented: true });
    expect(audios).toHaveLength(0);
    queue.enqueue({ response_id: "r1", data: "first", sequence: 0, segmented: true });
    expect(audios).toHaveLength(1);
    queue.end("r1");
    audios[0].onended?.();
    expect(audios).toHaveLength(2);
    expect(done).not.toHaveBeenCalled();
    audios[1].onended?.();
    expect(done).toHaveBeenCalledExactlyOnceWith("r1");
  });

  it("cancels speech and rejects stale segments after interruption", () => {
    const { queue, audios, done } = harness();
    queue.enqueue({ response_id: "old", data: "first", sequence: 0, segmented: true });
    queue.cancel("old");
    queue.enqueue({ response_id: "old", data: "stale", sequence: 1, segmented: true });
    queue.end("old");
    expect(audios[0].pause).toHaveBeenCalledOnce();
    expect(audios).toHaveLength(1);
    expect(done).not.toHaveBeenCalled();
    queue.enqueue({ response_id: "new", data: "fresh", sequence: 0, segmented: false });
    audios[1].onended?.();
    expect(done).toHaveBeenCalledExactlyOnceWith("new");
  });

  it("handles no-audio and duplicate end markers exactly once", () => {
    const { queue, done } = harness();
    queue.end("empty");
    queue.end("empty");
    expect(done).toHaveBeenCalledExactlyOnceWith("empty");
  });

  it("surfaces autoplay rejection and still acknowledges completed fallback audio", async () => {
    const failed = vi.fn(); const done = vi.fn();
    const queue = new InterviewAudioQueue(() => ({ play: vi.fn(async () => { throw new Error("autoplay denied"); }),
      pause: vi.fn(), onended: null, onerror: null }), vi.fn(), done, failed);
    queue.enqueue({ response_id: "r1", data: "question", sequence: 0, segmented: false });
    await Promise.resolve();
    expect(failed).toHaveBeenCalledExactlyOnceWith("r1");
    expect(done).toHaveBeenCalledExactlyOnceWith("r1");
    expect(queue.busy).toBe(false);
  });
});
