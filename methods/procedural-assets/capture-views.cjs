const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const { join, resolve, sep } = require('node:path');
const { pathToFileURL } = require('node:url');

const [mode, input, output, playwright = 'playwright', chrome] = process.argv.slice(2);
if (!['saltline', 'atlas'].includes(mode) || !input || !output) {
  throw new Error('Usage: node capture-views.cjs <saltline|atlas> <HTML or game directory> <output dir> [Playwright module] [Chrome executable]');
}

const { chromium } = require(playwright);
const records = [];
const errors = [];

async function capture(name, page, observe) {
  const state = await page.evaluate(observe);
  const filename = `${name}.jpg`;
  await page.screenshot({ path: join(output, filename), type: 'jpeg', quality: 91 });
  records.push({ name, filename, ...state });
}

async function open(context, url) {
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(String(error)));
  await page.goto(url);
  return page;
}

function saltlineState() {
  const game = window.__G;
  const render = game.render;
  const gl = game.renderer.getContext();
  const debug = gl.getExtension('WEBGL_debug_renderer_info');
  return {
    mode: game.showcase, level: game.level.stats, weapon: game.weapon.info,
    quality: game.quality.name, stats: window.__stats(),
    camera: { position: game.camera.position.toArray(), quaternion: game.camera.quaternion.toArray(), fov: game.camera.fov },
    exposure: render.exposure, autoExposure: render.autoExposure, sun: render.sun.intensity,
    time: game.time.t, gpu: gl.getParameter(debug?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER),
  };
}

async function saltline(context) {
  await context.route(/^https?:\/\//, route => route.abort());
  async function show(parameters) {
    const page = await open(context, `${pathToFileURL(resolve(input))}?noaudio=1&dt=0&${parameters}`);
    await page.waitForFunction(() => window.__fatal || (window.__ready && document.querySelector('#boot').hidden));
    const reported = await page.evaluate(() => [window.__fatal, ...window.__errors].filter(Boolean));
    assert.deepEqual(reported, []);
    await page.addStyleTag({ content: '#boot, #ui { display: none !important }' });
    return page;
  }

  const port = await show('autostart=1&q=high');
  await port.evaluate(() => {
    window.__G.render.autoExposure = false;
    window.__G.render.exposure = 1;
  });
  await port.waitForFunction(() => window.__frames > 15);
  await capture('port-full', port, saltlineState);
  const frame = await port.evaluate(() => {
    window.__G.render.sun.intensity = 0;
    return window.__frames;
  });
  await port.waitForFunction(frame => window.__frames >= frame + 8, frame);
  await capture('port-sun-zero', port, saltlineState);
  const [before, after] = records;
  for (const field of ['camera', 'time', 'quality', 'exposure', 'autoExposure', 'level', 'weapon']) {
    assert.deepEqual(before[field], after[field], field);
  }
  assert.ok(before.sun > 0 && after.sun === 0);
  await port.close();

  const assets = [
    ['rifle', 'show=weapon&wpose=side'],
    ['container', 'show=props&names=container20&fov=50'],
    ['crane', 'show=backdrop&bshow=crane'],
    ['gull', 'show=enemies&eshow=gull&efreeze=1&fov=50'],
    ['hound', 'show=enemies&eshow=hound&efreeze=1&fov=50'],
  ];
  for (const [name, query] of assets) {
    const page = await show(`${query}&q=medium`);
    await capture(name, page, saltlineState);
    await page.close();
  }
}

async function atlas(context) {
  const root = resolve(input);
  await context.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname !== 'atlas.test') return route.abort();
    const file = resolve(root, `.${decodeURIComponent(url.pathname === '/' ? '/index.html' : url.pathname)}`);
    if (!file.startsWith(`${root}${sep}`)) return route.abort();
    try {
      await fs.access(file);
    } catch {
      return route.fulfill({ status: 404, body: '' });
    }
    return route.fulfill({ path: file });
  });

  const entry = await open(context, 'http://atlas.test/');
  await entry.locator('#start').click();
  await entry.waitForFunction(() => window.__rlenv.observe().mode === 'playing');
  await capture('atlas-entry', entry, () => window.__rlenv.observe());
  await entry.close();

  const encounter = await open(context, 'http://atlas.test/?qa=boss');
  const setup = encounter.getByRole('button', { name: '设置 Boss 遭遇（诊断）' });
  await setup.click();
  await encounter.waitForFunction(() => {
    const state = window.__rlenv.observe();
    return state.campaign?.stage === 'boss' && state.mode === 'playing';
  });
  await capture('atlas-boss', encounter, () => window.__rlenv.observe());
  await encounter.keyboard.down('f');
  await encounter.waitForFunction(() => window.__rlenv.observe().stats.shots > 0);
  await capture('atlas-fire', encounter, () => window.__rlenv.observe());
  await encounter.keyboard.up('f');
  assert.ok(records[2].stats.shots > records[1].stats.shots);
}

async function main() {
  await fs.mkdir(output, { recursive: true });
  const browser = await chromium.launch({ executablePath: chrome, headless: true, args: ['--disable-background-networking'] });
  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    await (mode === 'saltline' ? saltline : atlas)(context);
    assert.deepEqual(errors, []);
    await fs.writeFile(join(output, `${mode}-views.json`), JSON.stringify(records, null, 2) + '\n');
    console.log(records.map(({ name }) => name).join('\n'));
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
