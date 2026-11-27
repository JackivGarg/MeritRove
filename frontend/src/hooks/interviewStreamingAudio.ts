/** Incremental MP3 playback using MSE; unsupported browsers use complete segments. */
export function supportsStreamingInterviewAudio() {
  return typeof MediaSource !== "undefined" && MediaSource.isTypeSupported("audio/mpeg");
}

interface ResponseStream {
  id: string;
  chunks: Map<number, Uint8Array<ArrayBuffer>>;
  next: number;
  received: number;
  ended: boolean;
}

export class InterviewStreamingAudio {
  private waiting: ResponseStream[] = [];
  private ignored = new Set<string>();
  private current: ResponseStream | null = null;
  private audio: HTMLAudioElement | null = null;
  private source: MediaSource | null = null;
  private buffer: SourceBuffer | null = null;
  private url: string | null = null;

  constructor(private onStart: (id: string) => void, private onDone: (id: string) => void,
    private onPlaying?: (id: string) => void, private onError?: (id: string) => void) {}

  get busy() { return Boolean(this.current || this.waiting.length); }

  start(id: string) {
    if (this.ignored.has(id) || this.find(id)) return;
    this.waiting.push({ id, chunks: new Map(), next: 0, received: 0, ended: false });
    this.activate();
  }

  append(id: string, data: string, sequence: number) {
    if (this.ignored.has(id)) return;
    this.start(id);
    const stream = this.find(id);
    if (!stream || sequence < stream.next || stream.chunks.has(sequence)) return;
    const decoded = atob(data);
    const bytes = new Uint8Array(decoded.length);
    for (let i = 0; i < decoded.length; i++) bytes[i] = decoded.charCodeAt(i);
    stream.chunks.set(sequence, bytes);
    stream.received++;
    this.flush();
  }

  end(id: string) {
    if (this.ignored.has(id)) return;
    const stream = this.find(id);
    if (!stream) { this.ignored.add(id); this.onDone(id); return; }
    stream.ended = true;
    this.flush();
  }

  cancel(id?: string) {
    for (const stream of this.waiting) if (!id || stream.id === id) this.ignored.add(stream.id);
    this.waiting = id ? this.waiting.filter(s => s.id !== id) : [];
    if (id) this.ignored.add(id);
    if (this.current && (!id || this.current.id === id)) {
      this.ignored.add(this.current.id);
      this.release();
    }
    this.activate();
  }

  private find(id: string) { return this.current?.id === id ? this.current : this.waiting.find(s => s.id === id); }

  private activate() {
    if (this.current || !this.waiting.length) return;
    const stream = this.waiting.shift()!;
    this.current = stream;
    const source = new MediaSource();
    const audio = new Audio();
    this.source = source;
    this.audio = audio;
    this.url = URL.createObjectURL(source);
    audio.src = this.url;
    audio.onended = () => this.finish(stream.id);
    audio.onerror = () => this.fail(stream.id);
    audio.onplaying = () => { if (this.current === stream) this.onPlaying?.(stream.id); };
    source.addEventListener("sourceopen", () => {
      if (this.current !== stream) return;
      try {
        this.buffer = source.addSourceBuffer("audio/mpeg");
        this.buffer.mode = "sequence";
        this.buffer.addEventListener("updateend", () => this.flush());
        this.buffer.addEventListener("error", () => this.fail(stream.id));
        this.flush();
      } catch { this.fail(stream.id); }
    }, { once: true });
    this.onStart(stream.id);
    audio.play().catch(() => this.fail(stream.id));
  }

  private flush() {
    const stream = this.current;
    const buffer = this.buffer;
    if (!stream || !buffer || buffer.updating || this.source?.readyState !== "open") return;
    const chunk = stream.chunks.get(stream.next);
    try {
      if (chunk) {
        stream.chunks.delete(stream.next++);
        buffer.appendBuffer(chunk.buffer);
      } else if (stream.ended && stream.chunks.size === 0) {
        if (stream.received === 0) this.finish(stream.id);
        else this.source.endOfStream();
      }
    } catch { this.fail(stream.id); }
  }

  private fail(id: string) {
    if (this.current?.id !== id) return;
    this.onError?.(id);
    this.finish(id);
  }

  private finish(id: string) {
    if (this.current?.id !== id) return;
    this.ignored.add(id);
    this.release();
    this.onDone(id);
    this.activate();
  }

  private release() {
    if (this.audio) {
      this.audio.onended = null;
      this.audio.onerror = null;
      this.audio.onplaying = null;
      this.audio.pause();
    }
    if (this.url) URL.revokeObjectURL(this.url);
    this.current = null;
    this.audio = null;
    this.source = null;
    this.buffer = null;
    this.url = null;
  }
}
