// Baseline picker: lists the up-to-3 slots saved from Revit and chooses which one /api/state compares against.
const REFRESH_MS = 10000;
let chosen = ''; // '' = the active baseline chosen by the server
let select = null, info = null;

export const baselineQuery = () => (chosen ? `?baseline=${encodeURIComponent(chosen)}` : '');

const when = (iso) => {
  const d = iso ? new Date(iso) : null;
  return d && !Number.isNaN(d.getTime()) ? d.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : '';
};

function label(s) {
  const parts = [when(s.timestamp), s.scope_box || 'whole model',
    Number.isFinite(s.element_count) ? `${s.element_count.toLocaleString('en-GB')} elements` : ''].filter(Boolean);
  return `Slot ${s.slot}: ${s.label} (${parts.join(', ')})`;
}

function option(value, text) {
  const o = document.createElement('option');
  o.value = value;
  o.textContent = text;
  return o;
}

async function refresh() {
  try {
    const res = await fetch('/api/baselines', { cache: 'no-store' });
    if (!res.ok) return;
    const index = await res.json();
    const slots = Array.isArray(index.slots) ? index.slots : [];
    const active = slots.find((s) => s.slot === index.active_slot);
    const first = active ? `Latest saved: slot ${active.slot}, ${active.label}` : index.legacy ? 'baseline_state.json' : 'No baseline saved';
    select.replaceChildren(option('', first), ...slots.map((s) => option(String(s.slot), label(s))));
    if (chosen && !slots.some((s) => String(s.slot) === chosen)) chosen = ''; // that slot no longer exists
    select.value = chosen;
  } catch { /* server offline: keep the current list */ }
}

/** Show which baseline the last /api/state response used, with its saved time and scope. */
export function showBaselineInfo(state) {
  if (!info) return;
  const slot = state.baseline_slot ? `Slot ${state.baseline_slot}: ` : '';
  const extra = [when(state.baseline_timestamp), state.baseline_scope].filter(Boolean).join(', ');
  info.textContent = `Comparing with ${slot}${state.baseline_label || 'unknown'}${extra ? ` (${extra})` : ''}`;
}

/** Add the picker to `container`; `onChange` runs when the user picks another baseline. */
export function initBaselines(container, infoEl, onChange) {
  info = infoEl;
  select = document.createElement('select');
  select.title = 'Baseline to compare against';
  select.setAttribute('aria-label', 'Baseline to compare against');
  select.addEventListener('change', () => { chosen = select.value; onChange(); });
  container.append(select);
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, REFRESH_MS);
}
