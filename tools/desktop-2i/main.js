'use strict';
// 2i as a Windows app, with the same startup switch as 2i/open_2i.py (Josie's design of
// December 10, 2026: identical code, a switch that defers to PubCast, and "of course the
// sign-in have to match"):
//
//   1. PubCast is running on this computer: the window opens 2i inside it (127.0.0.1:8000/2i),
//      with PubCast's sign-in, manuscripts and settings. Nothing else starts.
//   2. 2i on its own is already running (2i/open_2i.py): the window opens that one.
//   3. Neither: the app starts 2i on its own from the PubCast folder (2i/open_2i.py, with the
//      same sign-in code and the same data folder PubCast uses) and opens it. It closes that
//      host again when the app closes.
//   4. That can't run here (no PubCast folder, no Python, or 2i's packages missing): the
//      offline editor installed with the app, with no sign-in, as before. The window title
//      says so.
//
// Whatever is open, the window talks only to that one place: the program's own files, or
// 127.0.0.1 on the one port 2i was opened on. Anything else is refused here.
const { app, BrowserWindow, Menu, session, dialog } = require('electron');
const { spawn, spawnSync } = require('child_process');
const fs = require('fs');
const http = require('http');
const path = require('path');

app.setName('2i');
Menu.setApplicationMenu(null);                     // 2i has its own menus

if (!app.requestSingleInstanceLock()) { app.quit(); }

const PUBCAST_PORT = Number(process.env.PUBCAST_PORT) || 8000;   // run_reach.py's default
const TWOI_PORT = Number(process.env.TWOI_PORT) || 28742;         // 2i/open_2i.py's default
const HOST_START_SECONDS = 90;                                     // first start builds the account store
const OFFLINE_PAGE = path.join(__dirname, 'app', '2i', 'writers-room-v22.html');
// Headers 2i on its own and PubPartner on its own put on every answer (modules/pubcast_presence.py).
const STANDALONE_HOST_HEADERS = ['x-2i-host', 'x-pubpartner-host'];

let main = null;
let host = null;          // the 2i host this app started, if any
let opened = null;        // { mode, url, origin, title, note }
let quitting = false;

// ---------------------------------------------------------------- finding what to open

function statusOf(port) {
  // GET /api/auth/status on loopback. Never through a proxy, never anywhere but 127.0.0.1.
  return new Promise((resolve) => {
    const request = http.get({ host: '127.0.0.1', port, path: '/api/auth/status', timeout: 1500,
      headers: { Accept: 'application/json', Host: `127.0.0.1:${port}` } }, (response) => {
      let body = '';
      response.setEncoding('utf8');
      response.on('data', (chunk) => { if (body.length < 65536) body += chunk; });
      response.on('end', () => {
        let json = null;
        try { json = JSON.parse(body); } catch (_) { /* not ours */ }
        resolve({ status: response.statusCode, headers: response.headers, json });
      });
    });
    request.on('timeout', () => request.destroy());
    request.on('error', () => resolve(null));
  });
}

// The same test as modules/pubcast_presence.py, so the app and the launcher agree on what is PubCast.
async function pubcastRunning(port) {
  const answer = await statusOf(port);
  if (!answer || answer.status !== 200) return false;
  if (STANDALONE_HOST_HEADERS.some((name) => answer.headers[name])) return false;
  const s = answer.json;
  return !!(s && typeof s === 'object' && s.ok === true && 'auth_enforced' in s && 'setup_required' in s);
}

async function twoiRunning(port) {
  const answer = await statusOf(port);
  return !!(answer && answer.status === 200 && answer.headers['x-2i-host']);
}

function isPubcastFolder(folder) {
  return !!folder && fs.existsSync(path.join(folder, '2i', 'open_2i.py'))
    && fs.existsSync(path.join(folder, 'modules', 'auth.py'));
}

// Where the PubCast folder is: PUBCAST_HOME if set; the folder named in %APPDATA%\2i\pubcast-folder.txt
// (for after the folder moves); the folder this app was built from (stage.mjs writes it); and, when the
// app runs from the repository with "npm start", the repository itself.
function findPubcastFolder() {
  const candidates = [];
  if (process.env.PUBCAST_HOME) candidates.push(process.env.PUBCAST_HOME);
  try {
    const named = fs.readFileSync(path.join(app.getPath('userData'), 'pubcast-folder.txt'), 'utf8').trim();
    if (named) candidates.push(named);
  } catch (_) { /* not set */ }
  try {
    const built = JSON.parse(fs.readFileSync(path.join(__dirname, 'app', 'source.json'), 'utf8'));
    if (built && built.pubcast_folder) candidates.push(built.pubcast_folder);
  } catch (_) { /* not staged */ }
  candidates.push(path.resolve(__dirname, '..', '..'));
  return candidates.map((c) => path.resolve(c)).find(isPubcastFolder) || null;
}

function findPython() {
  const tries = [];
  if (process.env.PUBCAST_PYTHON) tries.push([process.env.PUBCAST_PYTHON, []]);
  if (process.platform === 'win32') tries.push(['py', ['-3']], ['python', []]);
  else tries.push(['python3', []], ['python', []]);
  for (const [command, prefix] of tries) {
    const probe = spawnSync(command, [...prefix, '-c', 'import sys; print(sys.version_info >= (3, 10))'],
      { encoding: 'utf8', windowsHide: true, timeout: 20000 });
    if (probe.status === 0 && probe.stdout.trim() === 'True') return [command, prefix];
  }
  return null;
}

function waitFor(test, seconds, stopEarly) {
  return new Promise((resolve) => {
    const stop = Date.now() + seconds * 1000;
    (async function poll() {
      if (await test()) return resolve(true);
      if (stopEarly() || Date.now() > stop) return resolve(false);
      setTimeout(poll, 250);
    }());
  });
}

// Start 2i on its own from the PubCast folder and wait for it. Resolves to null, or to the reason it
// could not start.
function startHost(folder, python) {
  return new Promise((resolve) => {
    const [command, prefix] = python;
    const args = [...prefix, path.join('2i', 'open_2i.py'), '--no-browser', '--account-only',
      '--exit-with-stdin', '--port', String(TWOI_PORT), '--pubcast-port', String(PUBCAST_PORT)];
    let output = '';
    let exited = false;
    const child = spawn(command, args, { cwd: folder, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONIOENCODING: 'utf-8' } });
    const keep = (chunk) => { output = (output + chunk).slice(-8000); };
    child.stdout.on('data', keep);
    child.stderr.on('data', keep);
    child.on('error', (error) => { exited = true; keep(String(error)); });
    child.on('exit', () => {
      exited = true;
      if (host === child) host = null;
      if (!quitting && opened && opened.mode === 'standalone' && main) {
        dialog.showErrorBox('2i stopped', '2i on its own stopped while the window was open.\n\n'
          + output.trim().split('\n').slice(-6).join('\n'));
      }
    });
    host = child;
    waitFor(() => twoiRunning(TWOI_PORT), HOST_START_SECONDS, () => exited).then((ready) => {
      if (ready) return resolve(null);
      stopHost();
      const lines = output.trim().split('\n').filter(Boolean);
      resolve(lines.slice(-3).join(' ') || '2i on its own did not answer');
    });
  });
}

function stopHost() {
  // Closing standard input asks 2i to close cleanly (open_2i.py --exit-with-stdin), so its
  // writes finish and the data folder is let go. Forced only if it has not gone in ten seconds.
  const child = host;
  if (!child) return Promise.resolve();
  host = null;
  return new Promise((resolve) => {
    if (child.exitCode !== null || child.signalCode !== null) return resolve();
    const timer = setTimeout(() => {
      if (process.platform === 'win32') {
        spawnSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { windowsHide: true });
      } else {
        child.kill('SIGKILL');
      }
      resolve();
    }, 10000);
    child.once('exit', () => { clearTimeout(timer); resolve(); });
    try { child.stdin.end(); } catch (_) { child.kill(); }
  });
}

async function choose() {
  const local = (mode, port, title) => ({ mode, title, url: `http://127.0.0.1:${port}/2i`,
    origin: `http://127.0.0.1:${port}` });
  if (await pubcastRunning(PUBCAST_PORT)) return local('pubcast', PUBCAST_PORT, '2i (inside PubCast)');
  if (await twoiRunning(TWOI_PORT)) return local('standalone', TWOI_PORT, '2i');

  const offline = (note) => ({ mode: 'offline', title: '2i (offline, no sign-in)', note,
    url: null, origin: null });
  const folder = findPubcastFolder();
  if (!folder) return offline('The PubCast folder was not found. Put its full path in '
    + path.join(app.getPath('userData'), 'pubcast-folder.txt') + ' to sign in on its own.');
  const python = findPython();
  if (!python) return offline('Python 3.10 or newer was not found, so 2i could not start with sign-in.');
  const reason = await startHost(folder, python);
  if (!reason) return local('standalone', TWOI_PORT, '2i');
  // PubCast may have opened meanwhile; open_2i.py then hands over to it.
  if (await pubcastRunning(PUBCAST_PORT)) return local('pubcast', PUBCAST_PORT, '2i (inside PubCast)');
  return offline(reason);
}

// ---------------------------------------------------------------- the window

function allowedUrl(url) {
  if (!opened) return false;
  if (opened.mode === 'offline') return url.startsWith('file:');
  try {
    const u = new URL(url);
    const origin = `${u.protocol === 'ws:' ? 'http:' : u.protocol === 'wss:' ? 'https:' : u.protocol}//${u.host}`;
    return origin === opened.origin;
  } catch (_) {
    return false;
  }
}

function lockDownSession(ses) {
  // Nothing but the one place 2i was opened on. file: (the program itself) is not matched by these.
  ses.webRequest.onBeforeRequest(
    { urls: ['http://*/*', 'https://*/*', 'ws://*/*', 'wss://*/*', 'ftp://*/*'] },
    (details, callback) => callback({ cancel: !allowedUrl(details.url) }));
  // The browser's own spell check downloads its dictionaries; 2i has its own.
  ses.setSpellCheckerEnabled(false);
  // Turning it off still lets Electron fetch a dictionary at start (seen as a connection to
  // redirector.gvt1.com); with no spell-check languages it fetches none.
  ses.setSpellCheckerLanguages([]);
  // Dictation needs the microphone; only 2i's own page on this computer may ask for it.
  const allowed = (permission, origin) => ['clipboard-sanitized-write', 'fullscreen'].includes(permission)
    || (permission === 'media' && !!opened && !!opened.origin && origin === opened.origin);
  ses.setPermissionRequestHandler((contents, permission, callback, details) =>
    callback(allowed(permission, new URL(details.requestingUrl || contents.getURL() || 'file:').origin)));
  ses.setPermissionCheckHandler((_contents, permission, requestingOrigin) =>
    allowed(permission, requestingOrigin));
}

function newWindow(width, height) {
  const win = new BrowserWindow({
    width, height, minWidth: 360, minHeight: 480,
    backgroundColor: '#1b140d', title: opened.title, show: false, autoHideMenuBar: true,
    webPreferences: {
      contextIsolation: true, sandbox: true, nodeIntegration: false,
      spellcheck: false,
      autoplayPolicy: 'no-user-gesture-required',   // the typewriter's sound
      devTools: !app.isPackaged,
    },
  });
  win.once('ready-to-show', () => win.show());
  win.on('page-title-updated', (event) => event.preventDefault());   // stays "2i"
  // 2i's own pages (2i Chat, the Chat Archive) open in a window of their own; nothing else does.
  win.webContents.setWindowOpenHandler(({ url }) => (opened.mode !== 'offline' && allowedUrl(url)
    ? { action: 'allow', overrideBrowserWindowOptions: { title: opened.title, autoHideMenuBar: true } }
    : { action: 'deny' }));
  win.webContents.on('did-create-window', (child) => {
    child.on('page-title-updated', (event) => event.preventDefault());
    child.webContents.on('will-navigate', (event, url) => { if (!allowedUrl(url)) event.preventDefault(); });
  });
  win.webContents.on('will-navigate', (event, url) => {
    // The page may reload itself or move between its own pages; nothing else.
    if (!allowedUrl(url)) event.preventDefault();
  });
  win.webContents.on('did-fail-load', (_e, code, description, url) => {
    if (code === -3) return;                        // a load that was cancelled
    dialog.showErrorBox('2i could not open', `${description}\n${url}`);
  });
  return win;
}

function createWindow() {
  main = newWindow(1360, 900);
  if (opened.mode === 'offline') main.loadFile(OFFLINE_PAGE);
  else main.loadURL(opened.url);
  main.on('closed', () => { main = null; });
}

app.on('second-instance', () => {
  if (main) { if (main.isMinimized()) main.restore(); main.focus(); }
});
app.whenReady().then(async () => {
  opened = await choose();
  lockDownSession(session.defaultSession);
  console.log(`2i: ${opened.mode}${opened.url ? ' ' + opened.url : ''}${opened.note ? ' (' + opened.note + ')' : ''}`);
  createWindow();
  if (opened.note) {
    dialog.showMessageBox(main, { type: 'info', title: '2i', buttons: ['OK'],
      message: '2i opened offline, with no sign-in.', detail: opened.note });
  }
  app.on('activate', () => { if (!BrowserWindow.getAllWindows().length) createWindow(); });
});
app.on('window-all-closed', () => app.quit());
app.on('will-quit', (event) => {
  if (!host) return;
  event.preventDefault();
  quitting = true;
  stopHost().then(() => app.quit());
});
