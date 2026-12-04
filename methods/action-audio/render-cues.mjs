import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [providerPath, tracePath, wavPath] = process.argv.slice(2);
if (!providerPath || !tracePath || !wavPath) {
  throw new Error('Usage: node render-cues.mjs <pcm-provider.js> <trace.json> <output.wav>');
}

const trace = JSON.parse(await readFile(tracePath, 'utf8'));
const { duration, cues, source } = trace;
if (!source || !Number.isFinite(duration) || duration <= 0 || !Array.isArray(cues) || !cues.length) {
  throw new Error('Trace requires source, positive duration and at least one cue.');
}
for (const cue of cues) {
  const { event, at, name, gain = 0.7, rate = 1, pan = 0 } = cue;
  if (!event || !name || ![at, gain, rate, pan].every(Number.isFinite) ||
      at < 0 || at >= duration || gain <= 0 || rate <= 0 || Math.abs(pan) > 1) {
    throw new Error(`Invalid cue: ${JSON.stringify(cue)}`);
  }
}

const { renderPreview, encodeWav } = await import(pathToFileURL(resolve(providerPath)).href);
const sampleRate = 48000;
const channels = renderPreview(cues, duration, sampleRate);
let peak = 0;
for (const channel of channels) {
  for (const sample of channel) {
    if (!Number.isFinite(sample)) throw new Error('Non-finite PCM sample.');
    peak = Math.max(peak, Math.abs(sample));
  }
}
if (peak === 0 || peak >= 1) throw new Error(`Silent or clipped mix (peak ${peak}).`);

const wav = encodeWav(channels, sampleRate);
await writeFile(wavPath, wav);
const hash = data => createHash('sha256').update(data).digest('hex');
const evidence = {
  source, duration, sampleRate, peak, cues,
  provider: { path: resolve(providerPath), sha256: hash(await readFile(providerPath)) },
  wav: { path: resolve(wavPath), sha256: hash(wav) },
  mix: 'dry PCM audition; excludes the game runtime effects and ambient mix',
};
await writeFile(`${wavPath}.json`, JSON.stringify(evidence, null, 2) + '\n');
