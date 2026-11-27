export interface AudioPacket {
  response_id: string;
  data: string;
  sequence: number;
  segmented: boolean;
}

type Playable = Pick<HTMLAudioElement, "play" | "pause" | "onended" | "onerror">;

/** Whole MP3 sentences, ordered playback, one ACK per response, stale-output rejection. */
export class InterviewAudioQueue {
  private packets: AudioPacket[] = [];
  private active: { packet: AudioPacket; audio: Playable } | null = null;
  private ended = new Set<string>();
  private cancelled = new Set<string>();
  private acknowledged = new Set<string>();
  private nextSequence = new Map<string, number>();

  constructor(
    private createAudio: (data: string) => Playable,
    private onStart: (id: string) => void,
    private onDone: (id: string) => void,
    private onError?: (id: string) => void,
  ) {}

  get busy() { return Boolean(this.active || this.packets.length); }

  enqueue(packet: AudioPacket) {
    if (this.cancelled.has(packet.response_id) || this.acknowledged.has(packet.response_id)) return;
    const next = this.nextSequence.get(packet.response_id) || 0;
    if (packet.sequence < next || this.packets.some(p => p.response_id === packet.response_id && p.sequence === packet.sequence)) return;
    this.packets.push(packet);
    if (!packet.segmented) this.ended.add(packet.response_id);
    this.playNext();
  }

  end(id: string) {
    if (this.cancelled.has(id)) return;
    this.ended.add(id);
    this.maybeDone(id);
  }

  cancel(id?: string) {
    if (id) this.cancelled.add(id);
    for (const packet of this.packets) {
      if (!id || packet.response_id === id) this.cancelled.add(packet.response_id);
    }
    this.packets = id ? this.packets.filter(p => p.response_id !== id) : [];
    if (this.active && (!id || this.active.packet.response_id === id)) {
      this.cancelled.add(this.active.packet.response_id);
      this.active.audio.onended = null;
      this.active.audio.onerror = null;
      this.active.audio.pause();
      this.active = null;
    }
    this.playNext();
  }

  private maybeDone(id: string) {
    if (!this.ended.has(id) || this.cancelled.has(id) || this.acknowledged.has(id)) return;
    if (this.active?.packet.response_id === id || this.packets.some(p => p.response_id === id)) return;
    this.acknowledged.add(id);
    this.onDone(id);
  }

  private playNext() {
    if (this.active || !this.packets.length) return;
    const id = this.packets[0].response_id;
    const next = this.nextSequence.get(id) || 0;
    const index = this.packets.findIndex(p => p.response_id === id && p.sequence === next);
    if (index < 0) return;
    const packet = this.packets.splice(index, 1)[0];
    this.nextSequence.set(id, next + 1);
    const audio = this.createAudio(packet.data);
    this.active = { packet, audio };
    this.onStart(id);
    const finish = () => {
      if (this.active?.audio !== audio) return;
      this.active = null;
      this.maybeDone(id);
      this.playNext();
    };
    audio.onended = finish;
    const fail = () => {
      if (this.active?.audio !== audio) return;
      this.onError?.(id);
      finish();
    };
    audio.onerror = fail;
    audio.play().catch(fail);
  }
}
