import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { InterviewStreamingAudio } from "./interviewStreamingAudio";

class FakeBuffer extends EventTarget {
  updating = false;
  mode = "segments";
  bytes: number[] = [];
  appendBuffer(data: ArrayBuffer) {
    this.bytes.push(new Uint8Array(data)[0]);
    this.updating = true;
  }
  finishAppend() { this.updating = false; this.dispatchEvent(new Event("updateend")); }
}
class FakeSource extends EventTarget {
  static all: FakeSource[] = [];
  readyState = "closed";
  buffer = new FakeBuffer();
  constructor() { super(); FakeSource.all.push(this); }
  addSourceBuffer() { return this.buffer; }
  open() { this.readyState = "open"; this.dispatchEvent(new Event("sourceopen")); }
  endOfStream = vi.fn(() => { this.readyState = "ended"; });
}
class FakeAudio {
  static all: FakeAudio[] = [];
  src = "";
  onended: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onplaying: (() => void) | null = null;
  play = vi.fn(async () => {});
  pause = vi.fn();
  constructor() { FakeAudio.all.push(this); }
}

beforeEach(() => {
  FakeSource.all = []; FakeAudio.all = [];
  vi.stubGlobal("MediaSource", FakeSource);
  vi.stubGlobal("Audio", FakeAudio);
  vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:test");
  vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("streaming interview audio", () => {
  it("appends ordered MP3 chunks and acknowledges only after playback ends", () => {
    const done = vi.fn(); const playing = vi.fn();
    const player = new InterviewStreamingAudio(vi.fn(), done, playing);
    player.start("r1");
    player.append("r1", btoa(String.fromCharCode(2)), 1);
    const source = FakeSource.all[0]; source.open();
    expect(source.buffer.bytes).toEqual([]);
    player.append("r1", btoa(String.fromCharCode(1)), 0);
    player.end("r1");
    expect(source.buffer.bytes).toEqual([1]);
    source.buffer.finishAppend();
    expect(source.buffer.bytes).toEqual([1, 2]);
    source.buffer.finishAppend();
    expect(source.endOfStream).toHaveBeenCalledOnce();
    expect(done).not.toHaveBeenCalled();
    FakeAudio.all[0].onplaying?.();
    expect(playing).toHaveBeenCalledExactlyOnceWith("r1");
    FakeAudio.all[0].onended?.();
    player.end("r1");
    expect(done).toHaveBeenCalledExactlyOnceWith("r1");
  });

  it("cancels current playback and ignores stale chunks and callbacks", () => {
    const done = vi.fn(); const player = new InterviewStreamingAudio(vi.fn(), done);
    player.start("old");
    const staleEnded = FakeAudio.all[0].onended;
    player.cancel("old");
    player.append("old", btoa("x"), 0); player.end("old"); staleEnded?.();
    expect(FakeAudio.all[0].pause).toHaveBeenCalledOnce();
    expect(done).not.toHaveBeenCalled();
    player.start("new");
    expect(FakeSource.all).toHaveLength(2);
    expect(player.busy).toBe(true);
  });

  it("queues responses without overlap and closes empty streams once", () => {
    const done = vi.fn(); const player = new InterviewStreamingAudio(vi.fn(), done);
    player.start("r1"); player.start("r2"); player.end("r1"); player.end("r2");
    expect(FakeAudio.all).toHaveLength(1);
    FakeSource.all[0].open();
    expect(done).toHaveBeenCalledExactlyOnceWith("r1");
    expect(FakeAudio.all).toHaveLength(2);
    FakeSource.all[1].open(); player.end("r2");
    expect(done.mock.calls).toEqual([["r1"], ["r2"]]);
    expect(player.busy).toBe(false);
  });

  it("reports playback errors once and rejects later audio for the failed response", () => {
    const done = vi.fn(); const failed = vi.fn();
    const player = new InterviewStreamingAudio(vi.fn(), done, undefined, failed);
    player.start("r1");
    const error = FakeAudio.all[0].onerror;
    error?.(); error?.();
    player.append("r1", btoa("x"), 0); player.end("r1");
    expect(failed).toHaveBeenCalledExactlyOnceWith("r1");
    expect(done).toHaveBeenCalledExactlyOnceWith("r1");
    expect(player.busy).toBe(false);
  });

  it("does not report stale playback-start events after an interruption", () => {
    const playing = vi.fn();
    const player = new InterviewStreamingAudio(vi.fn(), vi.fn(), playing);
    player.start("old");
    const stalePlaying = FakeAudio.all[0].onplaying;
    player.cancel("old"); player.start("new"); stalePlaying?.();
    expect(playing).not.toHaveBeenCalled();
  });
});
