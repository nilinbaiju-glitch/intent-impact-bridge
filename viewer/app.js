// Three.js viewer for GET /api/state: scene, painting, selection and polling.
// Geometry, panels, rules, coverage, inspector, theme, filters, baselines, export and session each live in their own module.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { startSession } from './session.js';
import { initBaselines, baselineQuery, showBaselineInfo } from './baselines.js';
import { theme, initTheme } from './theme.js';
import { initFilters, initToggles, setCategories, setReviewIds, isHidden } from './filters.js';
import { num3, meshGeometry, boxGeometry, groundGrid } from './geometry.js';
import { setMetrics } from './hud.js';
import { setInspectContext, showInspect } from './inspect.js';
import { failuresById, renderRules } from './rules.js';
import { renderCoverage } from './coverage.js';
import { initReportExport } from './report.js';

const POLL_MS = 2000, FETCH_TIMEOUT_MS = 5000, MAX_ELEMENTS = 2000, MAX_VERTICES = 200000;
const CATEGORY_COLORS = { Walls: 0xd8c8a8, Floors: 0x9aa5b1, Roofs: 0xb8664a, 'Curtain Panels': 0x8cc3e0,
  Doors: 0x8a5a3b, Rooms: 0x7cc49a };
const FALLBACK_COLOR = 0xb0b4ba;
const GLOW = { changed: 0.55, blast: 0.35, unchanged: 0 }; // Category View tint strength
const SHELL = new Set(['Walls', 'Roofs', 'Floors']); // ghosted hardest in focus mode, clicks pass through
const FOCUS_FADE = { shell: 0.1, other: 0.2 };
const $ = (id) => document.getElementById(id);

const line = (opts) => new THREE.LineBasicMaterial(opts);
const EDGE = { normal: line({}), selected: line({}), connected: line({}), changed: line({}), blast: line({}),
  faded: line({ transparent: true, depthWrite: false }) };

const host = $('viewport');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
host.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 5000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f99, 1.6));
const sun = new THREE.DirectionalLight(0xffffff, 1.2);
sun.position.set(30, 50, 40);
scene.add(sun);
const group = new THREE.Group();
scene.add(group);
let grid = null;

let records = new Map(); // id -> { el, status, info, mesh, edges, ghost, isMesh }
let links = new Map(); // id -> Set of directly connected ids, in both directions
let linked = new Set(); // ids connected to the current selection
let lastKey = null, autoSync = true, busy = false, fitted = false, selectedId = null, project = '';
let viewMode = 'impact'; // 'impact' = status fills; 'category' = category fills, impact shown by tint and edges
try { if (localStorage.getItem('iib-view') === 'category') viewMode = 'category'; } catch { /* storage blocked */ }

function applyTheme(t) { // scene colours for the current theme; the HUD follows the CSS class
  scene.background = new THREE.Color(t.background);
  EDGE.normal.color.setHex(t.edge);
  EDGE.selected.color.setHex(t.selected);
  EDGE.connected.color.setHex(t.connected);
  EDGE.changed.color.setHex(t.statusEdge.changed);
  EDGE.blast.color.setHex(t.statusEdge.blast);
  EDGE.faded.color.setHex(t.fadedEdge);
  EDGE.faded.opacity = t.fadedEdgeOpacity;
  rebuildGrid();
  records.forEach(paint);
}

function rebuildGrid() {
  if (grid) { scene.remove(grid); grid.geometry.dispose(); grid.material.dispose(); grid = null; }
  grid = groundGrid(new THREE.Box3().setFromObject(group), theme());
  if (grid) scene.add(grid);
}

function addElement(el, status, info, budget, ghost) {
  if (!el || records.has(el.id) || !num3(el.bounds_min) || !num3(el.bounds_max)) return;
  const meshGeom = meshGeometry(el, budget);
  const geom = meshGeom || boxGeometry(el);
  const mat = new THREE.MeshStandardMaterial({ // colour and opacity are set in paint()
    roughness: 0.85, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
  });
  const mesh = new THREE.Mesh(geom, mat);
  const edges = new THREE.LineSegments(new THREE.EdgesGeometry(geom, 20), EDGE.normal);
  mesh.userData.id = el.id;
  group.add(mesh, edges);
  const rec = { el, status, info, mesh, edges, ghost, isMesh: !!meshGeom };
  records.set(el.id, rec);
  paint(rec);
}

function paint(rec) { // colour, opacity, edges and visibility for the theme, view mode, focus and filters
  const t = theme(), m = rec.mesh.material, byCat = viewMode === 'category';
  const isSel = rec.el.id === selectedId, focused = selectedId !== null;
  const isLinked = !isSel && linked.has(rec.el.id), shell = SHELL.has(rec.el.category);
  const visible = !isHidden(rec.el);
  rec.mesh.visible = rec.edges.visible = visible;
  const fill = byCat ? CATEGORY_COLORS[rec.el.category] ?? FALLBACK_COLOR : t.fill[rec.status];
  m.color.setHex(isSel ? t.selected : isLinked ? t.connected : fill); // selection filled so it reads through ghosts
  m.emissive.setHex(isSel ? t.selected : isLinked ? t.connected : byCat ? t.fill[rec.status] : 0x000000);
  m.emissiveIntensity = isSel ? 0.25 : isLinked ? 0.2 : byCat ? GLOW[rec.status] : 0;
  // Rooms and removed elements are see-through. In focus mode the shell ghosts hardest so the selection shows;
  // connected elements stay clear, but a connected wall or roof is still part see-through so it cannot hide the selection.
  const base = rec.ghost ? t.ghostOpacity : rec.el.category === 'Rooms' ? 0.22 : 1;
  const fade = shell ? FOCUS_FADE.shell : FOCUS_FADE.other;
  const opacity = isSel ? 1 : isLinked ? Math.min(base, shell ? 0.3 : 0.85) : focused ? Math.min(base, fade) : base;
  if (m.transparent !== opacity < 1) m.needsUpdate = true;
  m.opacity = opacity;
  m.transparent = opacity < 1;
  m.depthWrite = opacity >= 1;
  const statusEdge = rec.status === 'unchanged' ? EDGE.normal : EDGE[rec.status];
  rec.edges.material = isSel ? EDGE.selected : isLinked ? EDGE.connected : focused ? EDGE.faded
    : byCat ? statusEdge : EDGE.normal;
}

function buildLinks() { // connected_ids may list a link on one side only, so record it both ways
  const map = new Map();
  const add = (a, b) => {
    if (a === b || !records.has(a) || !records.has(b)) return;
    if (!map.has(a)) map.set(a, new Set());
    map.get(a).add(b);
  };
  records.forEach((r, id) => {
    for (const c of Array.isArray(r.el.connected_ids) ? r.el.connected_ids : []) { add(id, c); add(c, id); }
  });
  return map;
}

function clearScene() {
  for (const o of group.children.slice()) {
    group.remove(o);
    o.geometry.dispose();
    if (o.isMesh) o.material.dispose();
  }
  records = new Map();
}

function render(state) {
  const els = Array.isArray(state.elements) ? state.elements : [];
  if (els.length > MAX_ELEMENTS) throw new Error(`${els.length} elements exceeds the viewer cap of ${MAX_ELEMENTS}.`);
  const imp = state.impact || {};
  const changed = new Map((imp.changed || []).map((c) => [c.id, c]));
  (imp.added_ids || []).forEach((id) => changed.set(id, { note: 'Added since baseline' }));
  (imp.removed_ids || []).forEach((id) => changed.set(id, { note: 'Removed since baseline' }));
  const blast = new Set(imp.blast_radius_ids || []);
  const removed = new Set(imp.removed_ids || []);
  const fails = failuresById(imp.rule_results);
  setReviewIds(new Set(fails.keys()), new Set([...changed.keys(), ...blast]));
  setInspectContext(imp, fails);
  project = state.metadata?.project_name || '';
  clearScene();
  const budget = { left: MAX_VERTICES };
  for (const el of els) {
    const status = changed.has(el.id) ? 'changed' : blast.has(el.id) ? 'blast' : 'unchanged';
    addElement(el, status, changed.get(el.id), budget, false);
  }
  for (const el of state.baseline_elements || []) {
    if (removed.has(el.id)) addElement(el, 'changed', changed.get(el.id), budget, true);
  }
  links = buildLinks();
  const counts = new Map();
  records.forEach((r) => counts.set(String(r.el.category), (counts.get(String(r.el.category)) || 0) + 1));
  setCategories(counts, CATEGORY_COLORS, FALLBACK_COLOR);
  setMetrics(state, imp, changed.size, focusOn);
  renderRules($('rules'), imp.rule_results, focusOn);
  renderCoverage($('coverage'), state);
  showBaselineInfo(state);
  rebuildGrid();
  if (!fitted) { fitView(); fitted = true; }
  select(selectedId);
}

function select(id) { // a selection puts the viewer in focus (X-ray) mode; null restores everything
  const rec = records.get(id);
  selectedId = rec && !isHidden(rec.el) ? id : null;
  linked = links.get(selectedId) || new Set();
  records.forEach(paint);
  showInspect(records.get(selectedId));
  updatePickBtn();
}

function fitView() {
  const box = new THREE.Box3();
  records.forEach((r) => { if (r.mesh.visible) box.expandByObject(r.mesh); });
  if (box.isEmpty()) return;
  const c = box.getCenter(new THREE.Vector3()), r = box.getSize(new THREE.Vector3()).length() || 10;
  camera.position.copy(c).add(new THREE.Vector3(0.7, 0.6, 0.9).multiplyScalar(r * 0.9));
  camera.near = r / 1000; camera.far = r * 50;
  camera.updateProjectionMatrix();
  controls.target.copy(c);
  controls.update();
}

const resetView = () => { select(null); fitView(); };

function focusOn(id) { // from the rules panel or alignment list: select the element, then frame it
  const rec = records.get(id);
  if (!rec) return setStatus('That element is not in this export or the baseline.', true);
  if (isHidden(rec.el)) return setStatus(`${rec.el.category} element hidden by a filter. Turn the filter off to see it.`, true);
  select(id);
  const box = new THREE.Box3().setFromObject(rec.mesh), c = box.getCenter(new THREE.Vector3());
  const r = Math.max(box.getSize(new THREE.Vector3()).length(), 6); // small elements still get some context
  camera.position.copy(c).add(new THREE.Vector3(0.7, 0.6, 0.9).normalize().multiplyScalar(r * 3)); // as Fit View
  controls.target.copy(c);
  controls.update();
}

function setStatus(text, isError) {
  const s = $('status');
  s.textContent = text;
  s.className = isError ? 'error' : '';
}

async function poll(force) {
  if (busy) return;
  busy = true;
  const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), FETCH_TIMEOUT_MS);
  try {
    const res = await fetch(`/api/state${baselineQuery()}`, { cache: 'no-store', signal: ctrl.signal });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.error || `Server returned ${res.status}.`);
    const key = `${body.latest_mtime}|${body.baseline_slot}|${body.baseline_mtime}`; // a new baseline also redraws
    if (force || key !== lastKey) { render(body); lastKey = key; }
    setStatus(`Last checked ${new Date().toLocaleTimeString('en-GB')}`, false);
  } catch (err) {
    const msg = err.name === 'AbortError' ? 'Server did not respond in time.'
      : err instanceof TypeError ? 'Cannot reach the server. Is server.py running?' : err.message;
    setStatus(msg, true);
  } finally {
    clearTimeout(timer);
    busy = false;
  }
}

// Click to inspect (ignore drags used for orbiting). Hidden categories cannot be picked.
// A plain click passes through faded meshes; Shift+Click or "Next behind" steps back along the same ray.
const GHOST_PICK = 0.3; // meshes fainter than this are clicked through
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
let down = null, stack = []; // stack: element ids under the last click, nearest first

function idsUnder(e) {
  const r = renderer.domElement.getBoundingClientRect();
  ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  const hits = ray.intersectObjects([...records.values()].filter((x) => x.mesh.visible).map((x) => x.mesh), false);
  return [...new Set(hits.map((h) => h.object.userData.id))]; // a double-sided mesh can be hit twice
}

function firstPick(ids) { // nearest solid element, else nearest non-shell, else nearest of any kind
  const solid = (id) => records.get(id).mesh.material.opacity >= GHOST_PICK;
  const shell = (id) => SHELL.has(records.get(id).el.category);
  return ids.find(solid) ?? ids.find((id) => !shell(id)) ?? ids[0] ?? null;
}

const nextIn = (ids) => ids[(ids.indexOf(selectedId) + 1) % ids.length]; // wraps back to the front

const pickBtn = document.createElement('button');
pickBtn.className = $('fit').className;
pickBtn.title = 'Select the next element behind along the last click (same as Shift+Click)';
$('fit').after(pickBtn);
function updatePickBtn() {
  const at = stack.indexOf(selectedId);
  pickBtn.textContent = stack.length > 1 && at >= 0 ? `Next behind (${at + 1}/${stack.length})` : 'Next behind';
  pickBtn.disabled = stack.length < 2;
}
pickBtn.addEventListener('click', () => {
  stack = stack.filter((id) => records.has(id)); // a redraw may have dropped some
  if (stack.length > 1) select(nextIn(stack));
});

renderer.domElement.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;
  stack = idsUnder(e);
  const cycling = e.shiftKey && stack.includes(selectedId);
  select(cycling ? nextIn(stack) : firstPick(stack)); // empty space clears focus
});
window.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target?.tagName)) return;
  if (e.key === 'Escape') select(null);
  else if (e.key === 'r' || e.key === 'R') resetView();
});

const modeBtn = $('mode');
const modeLabel = () => { modeBtn.textContent = viewMode === 'category' ? 'Category View' : 'Impact View'; };
modeLabel();
modeBtn.addEventListener('click', () => {
  viewMode = viewMode === 'category' ? 'impact' : 'category';
  try { localStorage.setItem('iib-view', viewMode); } catch { /* storage blocked */ }
  modeLabel();
  records.forEach(paint);
});
$('reload').addEventListener('click', () => poll(true));
$('fit').addEventListener('click', fitView);
$('sync').addEventListener('click', (e) => {
  autoSync = !autoSync;
  e.currentTarget.textContent = `Auto-Sync: ${autoSync ? 'ON' : 'OFF'}`;
  e.currentTarget.classList.toggle('on', autoSync);
  if (autoSync) poll(false);
});

new ResizeObserver(() => {
  const w = host.clientWidth || 1, h = host.clientHeight || 1;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}).observe(host);

initTheme($('theme'), applyTheme);
applyTheme(theme());
initFilters($('filters'), () => select(selectedId)); // re-paints, and drops a selection that is now hidden
initToggles($('only-failed'), $('only-impact'));
initReportExport($('export-md'), baselineQuery, () => project, setStatus);
initBaselines($('baseline-picker'), $('baseline-info'), () => poll(true));
startSession($('tracking')); // heartbeat while open; closing the page stops tracking in Revit
renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });
setInterval(() => { if (autoSync && !document.hidden) poll(false); }, POLL_MS);
window.__viewerReady = true;
poll(true);
