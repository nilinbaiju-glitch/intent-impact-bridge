// Viewer session: a heartbeat while the page is open, a stop notice when it closes, and the tracking badge.
// The server treats a missing heartbeat as closed, so a crashed tab still stops tracking in Revit.
const HEARTBEAT_MS = 15000, STATUS_MS = 4000;
const clientId = (crypto.randomUUID?.() ?? `v-${Date.now()}-${Math.random().toString(16).slice(2)}`).slice(0, 64);
let timer = null, badge = null;

const BADGES = {
  active: ['active', 'Tracking: Active', 'Revit is tracking changes and exporting them here.'],
  paused: ['paused', 'Tracking: Paused', 'Revit is not tracking. Use Launch and track in Revit to resume.'],
  offline: ['offline', 'Server offline', 'Cannot reach server.py. Use Launch and track in Revit to start it.'],
};

function showBadge(kind) {
  if (!badge) return;
  const [cls, text, tip] = BADGES[kind];
  badge.className = `pill ${cls}`;
  badge.textContent = text;
  badge.title = tip;
}

async function beat() {
  try {
    const res = await fetch('/api/session/heartbeat', {
      method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ client: clientId }),
    });
    if (res.ok) showBadge((await res.json()).revit_tracking ? 'active' : 'paused');
  } catch { showBadge('offline'); }
}

async function checkStatus() {
  if (document.hidden) return;
  try {
    const res = await fetch('/api/session', { cache: 'no-store' });
    showBadge(res.ok && (await res.json()).revit_tracking ? 'active' : res.ok ? 'paused' : 'offline');
  } catch { showBadge('offline'); }
}

function start() {
  if (timer !== null) return;
  beat();
  timer = setInterval(beat, HEARTBEAT_MS);
}

function stop() {
  if (timer === null) return;
  clearInterval(timer);
  timer = null;
  const body = JSON.stringify({ client: clientId });
  if (!navigator.sendBeacon?.('/api/session/stop', body)) {
    fetch('/api/session/stop', { method: 'POST', body, keepalive: true }).catch(() => {});
  }
}

/** Start the heartbeat. badgeEl (optional) shows Active, Paused or Server offline. */
export function startSession(badgeEl) {
  badge = badgeEl || null;
  start();
  setInterval(checkStatus, STATUS_MS);
  window.addEventListener('pagehide', stop);
  window.addEventListener('pageshow', (e) => { if (e.persisted) start(); }); // restored from the back/forward cache
}
