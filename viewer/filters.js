// Category filter chips and the review toggles (failed rules only, changes and blast radius only).
// Hidden categories and toggle states are remembered in localStorage between visits.
const KEY = 'iib-hidden-categories', TOGGLE_KEY = 'iib-review-toggles';
const MAX_CHIPS = 30; // the exporter sends 6 categories; this only guards against odd data
let hidden = new Set();
try { hidden = new Set(JSON.parse(localStorage.getItem(KEY) || '[]').filter((c) => typeof c === 'string')); } catch { /* ignore */ }
let box = null, onChange = () => {}, shown = '';
let toggles = { failedOnly: false, impactOnly: false };
try { toggles = { ...toggles, ...JSON.parse(localStorage.getItem(TOGGLE_KEY) || '{}') }; } catch { /* ignore */ }
let failedIds = new Set(), impactIds = new Set();

/** True if an element is filtered out by its category or by an active review toggle. */
export const isHidden = (el) => hidden.has(String(el.category))
  || (toggles.failedOnly && !failedIds.has(el.id)) || (toggles.impactOnly && !impactIds.has(el.id));

/** Ids with failed rules, and ids that changed or sit in the blast radius. Called on every redraw. */
export function setReviewIds(failed, impact) { failedIds = failed; impactIds = impact; }

/** Wire the two toggle buttons. Each is on or off; both on shows elements that meet both. */
export function initToggles(failedBtn, impactBtn) {
  const wire = (btn, key, text) => {
    const show = () => { btn.textContent = `${text}: ${toggles[key] ? 'ON' : 'OFF'}`; btn.classList.toggle('on', toggles[key]); };
    show();
    btn.addEventListener('click', () => {
      toggles[key] = !toggles[key];
      try { localStorage.setItem(TOGGLE_KEY, JSON.stringify(toggles)); } catch { /* storage blocked */ }
      show();
      onChange();
    });
  };
  wire(failedBtn, 'failedOnly', 'Failed rules only');
  wire(impactBtn, 'impactOnly', 'Changes and blast radius only');
}

function save() {
  try { localStorage.setItem(KEY, JSON.stringify([...hidden])); } catch { /* storage blocked */ }
}

/** container: the element that holds the chips; changed(): runs when a chip is toggled. */
export function initFilters(container, changed) {
  box = container;
  onChange = changed;
}

/** Rebuild the chips for the categories present, with their counts. colours maps category to a hex number. */
export function setCategories(counts, colours, fallback) {
  if (!box) return;
  const entries = [...counts.entries()].sort((a, b) => a[0].localeCompare(b[0])).slice(0, MAX_CHIPS);
  const key = JSON.stringify(entries);
  if (key === shown) return; // same categories and counts: keep the buttons (and keyboard focus) as they are
  shown = key;
  box.replaceChildren(...entries.map(([cat, n]) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.setAttribute('aria-pressed', String(!hidden.has(cat)));
    b.title = `Show or hide ${cat}`;
    const sw = document.createElement('span');
    sw.className = 'swatch';
    sw.style.background = `#${(colours[cat] ?? fallback).toString(16).padStart(6, '0')}`;
    b.append(sw, `${cat} (${n})`);
    b.addEventListener('click', () => {
      if (hidden.has(cat)) hidden.delete(cat); else hidden.add(cat);
      b.setAttribute('aria-pressed', String(!hidden.has(cat)));
      save();
      onChange();
    });
    return b;
  }));
  if (!entries.length) box.textContent = 'No elements loaded.';
}
