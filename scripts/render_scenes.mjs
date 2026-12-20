#!/usr/bin/env node
// Node 22+ and Chrome. Run this before scripts/build_assets.py.
// No HTTP server or network assets are needed.
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const OUT = path.join(ROOT, '.render_tmp', 'blind-spot');
const CHROME_PATH = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const VIEWPORT = { width: 1024, height: 664 };

function launchChrome(profileDir) {
  return new Promise((resolve, reject) => {
    const args = [
      '--headless=new',
      '--remote-debugging-port=0',
      `--window-size=${VIEWPORT.width},${VIEWPORT.height}`,
      '--force-device-scale-factor=1',
      '--hide-scrollbars',
      '--disable-extensions',
      '--disable-background-networking',
      '--mute-audio',
      `--user-data-dir=${profileDir}`,
      'about:blank',
    ];
    const proc = spawn(CHROME_PATH, args, { stdio: ['ignore', 'ignore', 'pipe'] });
    let stderr = '';
    const timer = setTimeout(() => {
      proc.kill('SIGKILL');
      reject(new Error(`Timed out waiting for Chrome DevTools endpoint.\n${stderr}`));
    }, 20000);

    proc.once('error', (err) => {
      clearTimeout(timer);
      reject(err);
    });
    proc.once('exit', (code) => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited prematurely with code ${code}.\n${stderr}`));
    });

    proc.stderr.on('data', (chunk) => {
      stderr += chunk.toString();
      const match = stderr.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//);
      if (match) {
        clearTimeout(timer);
        proc.removeAllListeners('exit');
        resolve({ proc, debugPort: Number(match[1]) });
      }
    });
  });
}

async function getPageWsUrl(debugPort) {
  for (let attempt = 0; attempt < 40; attempt++) {
    try {
      const res = await fetch(`http://127.0.0.1:${debugPort}/json/list`);
      const targets = await res.json();
      const page = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
      if (page) return page.webSocketDebuggerUrl;
    } catch {
      // retry until DevTools HTTP endpoint responds
    }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('Could not find Chrome page target WebSocket URL.');
}

class CDPClient {
  constructor(ws) {
    this.ws = ws;
    this.nextId = 1;
    this.pending = new Map();
    this.listeners = new Map();

    ws.addEventListener('message', (event) => {
      const msg = JSON.parse(String(event.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(`${msg.error.message} (${msg.error.code})`));
        else resolve(msg.result);
      } else if (msg.method && this.listeners.has(msg.method)) {
        for (const fn of this.listeners.get(msg.method)) fn(msg.params);
      }
    });
    ws.addEventListener('close', () => {
      for (const { reject } of this.pending.values()) {
        reject(new Error('CDP WebSocket closed'));
      }
      this.pending.clear();
    });
  }

  static async connect(wsUrl) {
    const ws = new WebSocket(wsUrl);
    await new Promise((resolve, reject) => {
      ws.addEventListener('open', resolve, { once: true });
      ws.addEventListener('error', (e) => reject(e.error || new Error('WebSocket error')), { once: true });
    });
    return new CDPClient(ws);
  }

  on(method, fn) {
    if (!this.listeners.has(method)) this.listeners.set(method, []);
    this.listeners.get(method).push(fn);
  }

  send(method, params = {}) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  close() {
    this.ws.close();
  }
}

async function render(cdp) {
  await cdp.send('Page.enable');
  await cdp.send('Emulation.setDeviceMetricsOverride', { ...VIEWPORT, deviceScaleFactor: 1, mobile: false });
  await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  const url = pathToFileURL(path.join(ROOT, 'docs', 'index.html'));
  url.search = 'export';
  const loaded = new Promise((resolve) => cdp.on('Page.loadEventFired', resolve));
  await cdp.send('Page.navigate', { url: url.href });
  await loaded;
  const evaluate = async (expression) => {
    const result = await cdp.send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (result.exceptionDetails)
      throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
    return result.result.value;
  };
  await evaluate('document.fonts.ready.then(() => window.renderFrame(0))');
  await fsp.mkdir(OUT, { recursive: true });
  // Hold the reading beats longer. Sample the turn, glance and blink at 20 fps.
  const frames = [];
  for (let ms = 0; ms < 8000;) {
    const holdingEye = (ms >= 4000 && ms < 4600) || (ms >= 5100 && ms < 6400);
    const duration = ms < 2000 ? 250 : holdingEye ? 100 : 50;
    await evaluate(`window.renderFrame(${ms / 1000})`);
    const { data } = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true });
    const file = `frame-${ms}.png`;
    await fsp.writeFile(path.join(OUT, file), Buffer.from(data, 'base64'));
    frames.push({ file, duration });
    ms += duration;
  }
  await fsp.writeFile(path.join(OUT, 'frames.json'), JSON.stringify(frames));
  console.log(`Rendered ${frames.length} frames to ${OUT}`);
}

const profile = await fsp.mkdtemp(path.join(os.tmpdir(), 'blind-spot-'));
let proc, cdp;
try {
  const launched = await launchChrome(profile);
  proc = launched.proc;
  cdp = await CDPClient.connect(await getPageWsUrl(launched.debugPort));
  await render(cdp);
} finally {
  cdp?.close();
  if (proc && proc.exitCode === null) {
    const exited = new Promise((resolve) => proc.once('exit', resolve));
    proc.kill('SIGTERM');
    await exited;
  }
  await fsp.rm(profile, { recursive: true, force: true, maxRetries: 3 });
}
