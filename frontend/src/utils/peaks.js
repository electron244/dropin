/** Reads the loudness shape of an audio file in the browser, for its waveform and cover. */
export async function readPeaks(file, buckets = 96) {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return [];
  const ctx = new Ctx();
  try {
    const audio = await ctx.decodeAudioData(await file.arrayBuffer());
    const data = audio.getChannelData(0);
    const size = Math.floor(data.length / buckets);
    const rms = Array.from({ length: buckets }, (_, b) => {
      let sum = 0;
      for (let i = b * size; i < (b + 1) * size; i += 8) sum += data[i] * data[i];
      return Math.sqrt(sum / (size / 8));
    });
    const max = Math.max(...rms) || 1;
    return rms.map((v) => Math.round((v / max) * 100));
  } catch {
    return []; // the track still uploads, with a plain bar in place of a waveform
  } finally {
    void ctx.close();
  }
}
