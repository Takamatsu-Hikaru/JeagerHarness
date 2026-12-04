import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [gameDir, output] = process.argv.slice(2);
if (!gameDir || !output) throw new Error('Usage: node sample-atlas.mjs <game directory> <trace.json>');
const simPath = resolve(gameDir, 'src/sim.js');
const audioPath = resolve(gameDir, 'src/audio.js');
const { Game } = await import(pathToFileURL(simPath).href);
const { AudioEngine } = await import(pathToFileURL(audioPath).href);

// Reuse the existing Atlas test setup, then let the real interaction produce the events.
const game = new Game();
game.start();
game.enemies = [];
game.queue = [];
game.campaign.cleared = true;
game.campaign.relays = { west: true, east: true };
Object.assign(game.player, { x: 0, y: 1.7, z: -24 });
const step = 1 / 60;
game.step(step, { interact: true });
for (let i = 0; i < 260; i++) {
  game.events = [];
  game.step(step, {});
}
assert.equal(game.campaign.stage, 'board');

// Tap the calls immediately before Web Audio scheduling. AudioEngine still owns cue selection.
const audio = new AudioEngine();
audio.ctx = { currentTime: 0 };
const cues = [];
const expected = ['board', 'canopySeal', 'atlasControl'];
const observed = [];
for (let tick = 0; tick < 240; tick++) {
  game.events = [];
  game.step(step, { interact: tick === 0 });
  const at = 0.25 + tick * step;
  audio.ctx.currentTime = at;
  for (const { type, ...fields } of game.events) {
    if (!expected.includes(type)) continue;
    observed.push(type);
    audio._play = (name, { gain, pan, rate } = {}) => cues.push({ event: type, at, name, gain, pan, rate });
    audio.event({ type, ...fields });
  }
}
assert.deepEqual(observed, expected);
assert.deepEqual(cues.map(cue => cue.event), expected);
assert.equal(game.campaign.stage, 'boss');

async function sourceFile(path) {
  return { path, sha256: createHash('sha256').update(await readFile(path)).digest('hex') };
}
const source = {
  kind: 'game-simulation', fixture: 'Atlas with relays restored and threats cleared, then interact',
  step, leadIn: 0.25, files: await Promise.all([simPath, audioPath].map(sourceFile)),
};
await writeFile(output, JSON.stringify({ source, duration: 4.4, cues }, null, 2) + '\n');
