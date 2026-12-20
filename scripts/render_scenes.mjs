#!/usr/bin/env node
/**
 * Render deterministic RGBA PNG frames for all four One Commit Behind scenes
 * from docs/index.html via headless Google Chrome + CDP (zero npm deps).
 *
 * Usage:
 *   node scripts/render_scenes.mjs          # render frames & stills into .render_tmp/
 *   node scripts/render_scenes.mjs --smoke  # run interactive browser smoke test
 */

import http from 'node:http';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DOCS_DIR = path.join(ROOT, 'docs');
const TMP_ROOT = path.join(ROOT, '.render_tmp');
const STILLS_DIR = path.join(TMP_ROOT, 'stills');
const CHROME_PATH = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const VIEWPORT = { width: 1024, height: 664 };
const SMOKE_ONLY = process.argv.includes('--smoke');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png',
  '.webp': 'image/webp',
  '.svg': 'image/svg+xml',
  '.json': 'application/json',
};

function startServer() {
  return new Promise((resolve, reject) => {
    const server = http.createServer(async (req, res) => {
      try {
        const reqUrl = new URL(req.url || '/', 'http://127.0.0.1');
        let rel = decodeURIComponent(reqUrl.pathname);
        if (rel === '/') rel = '/index.html';
        const full = path.resolve(DOCS_DIR, '.' + rel);
        if (!full.startsWith(DOCS_DIR + path.sep) && full !== path.join(DOCS_DIR, 'index.html')) {
          res.writeHead(403);
          res.end('Forbidden');
          return;
        }
        const data = await fsp.readFile(full);
        const ext = path.extname(full);
        res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
        res.end(data);
      } catch {
        res.writeHead(404);
        res.end('Not found');
      }
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

function launchChrome(profileDir) {
  return new Promise((resolve, reject) => {
    const args = [
      '--headless=new',
      '--no-sandbox',
      '--disable-gpu-sandbox',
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

async function waitForOCB(cdp, timeoutMs = 45000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const res = await cdp.send('Runtime.evaluate', {
      expression: 'Boolean(window.__OCB__)',
      returnByValue: true,
    });
    if (res.result && res.result.value === true) return;
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error('Timed out waiting for window.__OCB__ to initialize.');
}

async function captureFrame(cdp, t, q, opts, outPath) {
  const expr = `(async () => {
    window.__OCB__.renderFrame(${JSON.stringify(t)}, ${JSON.stringify(q)}, ${JSON.stringify(opts)});
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  })()`;
  const evalRes = await cdp.send('Runtime.evaluate', { expression: expr, awaitPromise: true });
  if (evalRes.exceptionDetails) {
    throw new Error(`renderFrame exception: ${JSON.stringify(evalRes.exceptionDetails)}`);
  }
  const { data } = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
  await fsp.writeFile(outPath, Buffer.from(data, 'base64'));
}

async function renderAllScenes(cdp, port) {
  await fsp.rm(TMP_ROOT, { recursive: true, force: true });
  await fsp.mkdir(STILLS_DIR, { recursive: true });

  await cdp.send('Emulation.setDeviceMetricsOverride', {
    width: VIEWPORT.width,
    height: VIEWPORT.height,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await cdp.send('Emulation.setDefaultBackgroundColorOverride', {
    color: { r: 0, g: 0, b: 0, a: 0 },
  });

  await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/index.html?export=1` });
  await waitForOCB(cdp);
  console.log('Loaded docs/index.html?export=1 and initialized procedural layers.');

  const scenes = [
    {
      name: 'missing',
      count: 63,
      renderAt: (i) => ({
        t: (i / 63) * 4.5,
        q: 0,
        opts: { granted: false, eclipse: 0, period: 4.5 },
      }),
      still: { file: 'still-missing.png', t: 0.0, q: 0, opts: { granted: false, eclipse: 0, period: 4.5 } },
    },
    {
      name: 'restored',
      count: 74,
      renderAt: (i) => {
        let q = 0;
        if (i >= 8 && i <= 61) q = (i - 8) / 53;
        else if (i >= 62) q = 1;
        return { t: i / 16, q, opts: { granted: false, eclipse: 0, period: 0 } };
      },
      still: { file: 'still-restored.png', t: 73 / 16, q: 1, opts: { granted: false, eclipse: 0, period: 0 } },
    },
    {
      name: 'stars',
      count: 67,
      renderAt: (i) => ({
        t: (i / 67) * 4.8,
        q: 0,
        opts: { granted: true, eclipse: 0, period: 4.8 },
      }),
      still: { file: 'still-stars.png', t: 1.2, q: 0, opts: { granted: true, eclipse: 0, period: 4.8 } },
    },
    {
      name: 'totality',
      count: 67,
      renderAt: (i) => ({
        t: (i / 67) * 4.8,
        q: 0,
        opts: { granted: true, eclipse: 1, period: 4.8, cta: 'Return to main', ctaIcon: 'back' },
      }),
      still: {
        file: 'still-totality.png',
        t: 1.2,
        q: 0,
        opts: { granted: true, eclipse: 1, period: 4.8, cta: 'Return to main', ctaIcon: 'back' },
      },
    },
  ];

  for (const scene of scenes) {
    const dir = path.join(TMP_ROOT, scene.name);
    await fsp.mkdir(dir, { recursive: true });
    const tStart = Date.now();
    for (let i = 0; i < scene.count; i++) {
      const { t, q, opts } = scene.renderAt(i);
      const out = path.join(dir, `frame_${String(i).padStart(4, '0')}.png`);
      await captureFrame(cdp, t, q, opts, out);
    }
    const stillOut = path.join(STILLS_DIR, scene.still.file);
    await captureFrame(cdp, scene.still.t, scene.still.q, scene.still.opts, stillOut);
    console.log(`Rendered ${scene.name}: ${scene.count} frames + ${scene.still.file} (${((Date.now() - tStart) / 1000).toFixed(1)}s)`);
  }

  // Extra mid-transition QA snapshot (q = 0.50)
  await captureFrame(
    cdp,
    2.15,
    0.5,
    { granted: false, eclipse: 0, period: 0 },
    path.join(TMP_ROOT, 'qa-restored-mid.png'),
  );
  console.log('Saved qa-restored-mid.png (q=0.50).');
}

async function runSmokeTest(cdp, port) {
  const errors = [];
  cdp.on('Runtime.consoleAPICalled', (p) => {
    if (p.type === 'error') errors.push(`console.error: ${p.args.map((a) => a.value ?? a.description).join(' ')}`);
  });
  cdp.on('Runtime.exceptionThrown', (p) => {
    errors.push(`exception: ${p.exceptionDetails?.exception?.description || p.exceptionDetails?.text}`);
  });

  await cdp.send('Emulation.setDeviceMetricsOverride', {
    width: 1280,
    height: 800,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await cdp.send('Emulation.setEmulatedMedia', {
    features: [{ name: 'prefers-reduced-motion', value: 'reduce' }],
  });

  await cdp.send('Page.navigate', { url: `http://127.0.0.1:${port}/index.html` });
  await waitForOCB(cdp);

  const checkState = async () => {
    const r = await cdp.send('Runtime.evaluate', {
      expression: '({ ...window.__OCB__.getState(), h1: document.querySelector("h1").innerText, p: document.querySelector("p").innerText, cta: document.querySelector("button span").innerText })',
      returnByValue: true,
    });
    return r.result.value;
  };

  const s0 = await checkState();
  if (s0.now !== 0) throw new Error(`Expected initial state 0, got ${JSON.stringify(s0)}`);

  // Click button: 0 -> 1
  await cdp.send('Runtime.evaluate', { expression: 'document.querySelector("button").click()' });
  await new Promise((r) => setTimeout(r, 100));
  const s1 = await checkState();
  if (s1.now !== 1 || !s1.h1.includes('You fixed')) throw new Error(`Expected state 1, got ${JSON.stringify(s1)}`);

  // Click button: 1 -> 2
  await cdp.send('Runtime.evaluate', { expression: 'document.querySelector("button").click()' });
  await new Promise((r) => setTimeout(r, 100));
  const s2 = await checkState();
  if (s2.now !== 2 || !s2.h1.includes('stars a turn')) throw new Error(`Expected state 2, got ${JSON.stringify(s2)}`);

  // Click reflection in water: 2 -> 3 (Totality)
  await cdp.send('Runtime.evaluate', {
    expression: `(() => {
      const c = document.querySelector('canvas');
      const r = c.getBoundingClientRect();
      const clientX = r.left + (708 / 1024) * r.width;
      const clientY = r.top + (500 / 664) * r.height;
      c.dispatchEvent(new MouseEvent('click', { clientX, clientY, bubbles: true }));
    })()`,
  });
  await new Promise((r) => setTimeout(r, 100));
  const s3 = await checkState();
  if (s3.now !== 3 || !s3.h1.includes("didn't have to")) throw new Error(`Expected state 3 (totality), got ${JSON.stringify(s3)}`);

  // Click button from Totality -> back to state 1
  await cdp.send('Runtime.evaluate', { expression: 'document.querySelector("button").click()' });
  await new Promise((r) => setTimeout(r, 100));
  const s4 = await checkState();
  if (s4.now !== 1) throw new Error(`Expected return to state 1 from totality, got ${JSON.stringify(s4)}`);

  if (errors.length > 0) {
    throw new Error(`Smoke test captured browser errors:\n${errors.join('\n')}`);
  }
  console.log('Smoke test passed: 0 -> 1 -> 2 -> 3 (reflection click) -> 1, 0 errors.');
}

async function main() {
  const profileDir = await fsp.mkdtemp(path.join(os.tmpdir(), 'ocb-chrome-'));
  const { server, port } = await startServer();
  let proc = null;
  let cdp = null;
  try {
    const launched = await launchChrome(profileDir);
    proc = launched.proc;
    const wsUrl = await getPageWsUrl(launched.debugPort);
    cdp = await CDPClient.connect(wsUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');

    if (SMOKE_ONLY) {
      await runSmokeTest(cdp, port);
    } else {
      await renderAllScenes(cdp, port);
      await runSmokeTest(cdp, port);
    }
  } finally {
    if (cdp) cdp.close();
    if (proc && !proc.killed) {
      proc.kill('SIGTERM');
      await new Promise((r) => setTimeout(r, 300));
      if (proc.exitCode === null) proc.kill('SIGKILL');
    }
    server.close();
    if (fs.existsSync(profileDir)) {
      await fsp.rm(profileDir, { recursive: true, force: true }).catch(() => {});
    }
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
