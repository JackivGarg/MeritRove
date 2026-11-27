/* No microphone data leaves this processor except via the owning page's port. */
class InterviewPcmProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.packet = new Int16Array(1280);
    this.position = 0;
    this.phase = 0;
    this.sum = 0;
    this.count = 0;
  }
  process(inputs) {
    const input = inputs[0]?.[0];
    if (!input) return true;
    for (const raw of input) {
      this.sum += Math.max(-1, Math.min(1, raw)); this.count++;
      this.phase += 16000 / sampleRate;
      if (this.phase < 1) continue;
      this.phase -= 1;
      const value = this.sum / this.count;
      this.sum = 0; this.count = 0;
      this.packet[this.position++] = Math.round(value * (value < 0 ? 32768 : 32767));
      if (this.position === this.packet.length) {
        this.port.postMessage(this.packet.buffer, [this.packet.buffer]);
        this.packet = new Int16Array(1280); this.position = 0;
      }
    }
    return true;
  }
}
registerProcessor("interview-pcm", InterviewPcmProcessor);
