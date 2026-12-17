// Inspect panel: what the selected element is, its materials and carbon, failed rules and affected rooms.
const $ = (id) => document.getElementById(id);
const STATUS_TEXT = { changed: 'Changed since baseline', blast: 'Blast radius', unchanged: 'Unchanged' };
const MAX_LINKS = 10;
let ctx = { imp: {}, fails: new Map() };

const node = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = String(text);
  return n;
};
const fmt = (v, dp = 3) => (Number.isFinite(v) ? Number(v.toFixed(dp)).toLocaleString('en-GB') : '');

/** Called on every redraw with the impact report and the failures by element id. */
export function setInspectContext(imp, fails) { ctx = { imp: imp || {}, fails }; }

function rows(el, rec, info) {
  const links = Array.isArray(el.connected_ids) ? el.connected_ids : [];
  return [['Name', el.name], ['Category', el.category], ['Family', el.family_name], ['Type', el.type_name],
    ['ID', el.id], ['Zone', el.zone], ['Status', STATUS_TEXT[rec.status] + (rec.ghost ? ' (removed)' : '')],
    ['Phase', [el.phase_created, el.phase_demolished && `demolished ${el.phase_demolished}`].filter(Boolean).join(', ')],
    ['Door width (m)', fmt(el.door_width_m)], ['Clear width (m)', fmt(el.door_clear_width_m)],
    ['Door height (m)', fmt(el.door_height_m)], ['Role', info?.role ?? el.intent_role],
    ['Geometry alignment (%)', info?.retained_pct], ['Why', info?.reasons?.join('; ')], ['Shift (m)', info?.shift_m],
    ['Size change (%)', info?.size_change_pct || ''], ['Note', info?.note],
    ['Openings', el.opening_count], ['Host', el.host_id],
    ['Connected', links.length ? `${links.length}: ${links.slice(0, MAX_LINKS).join(', ')}${links.length > MAX_LINKS ? ' and more' : ''}` : ''],
    ['Geometry', rec.isMesh ? 'Mesh' : 'Bounding box']];
}

function materialTable(el) {
  const out = [node('h3', '', 'Materials and carbon')];
  const src = { material_layers: 'Revit material layers', solid_fallback: 'solid volume (no material layers)',
    unmeasured: 'not measured' }[el.quantity_source] || el.quantity_source || 'not exported';
  out.push(node('p', 'note', `Quantities from ${src}. Carbon: ${Number.isFinite(el.carbon_kg_calc)
    ? `${fmt(el.carbon_kg_calc, 1)} kg CO2e` : 'no figure'} (${el.carbon_source || 'unknown'}).`));
  const mats = Array.isArray(el.carbon_materials) && el.carbon_materials.length ? el.carbon_materials : null;
  if (!mats && !(el.materials || []).length) return out;
  const t = node('table', 'mini');
  const head = node('tr');
  ['Material', 'Quantity', 'Factor', 'kg'].forEach((h) => head.append(node('th', '', h)));
  t.append(head);
  const raw = (m) => { // exported quantities, shown when no factor matched
    const x = (el.materials || []).find((y) => y.material_name === m.material_name) || m;
    return [x.volume_m3 && `${fmt(x.volume_m3)} m3`, x.area_m2 && `${fmt(x.area_m2)} m2`].filter(Boolean).join(', ');
  };
  for (const m of mats || el.materials) {
    const tr = node('tr');
    const qty = mats && m.unit ? `${fmt(m.quantity)} ${m.unit}` : raw(m);
    const factor = !mats ? '' : m.factor_id ? `${m.factor_id}: ${m.factor ?? '?'}/${m.unit || '?'}` : 'no factor';
    [m.material_name, qty, factor, mats ? fmt(m.kg, 1) : ''].forEach((c) => tr.append(node('td', '', c)));
    t.append(tr);
  }
  out.push(t);
  return out;
}

function ruleList(id) {
  const fails = ctx.fails.get(id) || [];
  const out = [node('h3', '', `Failed rules (${fails.length})`)];
  if (!fails.length) out.push(node('p', 'note', 'None for this element.'));
  for (const f of fails) {
    out.push(node('div', 'badge fail', `${f.rule_id}: ${f.message}. Baseline ${f.baseline_value ?? 'none'}, `
      + `current ${f.current_value ?? 'none'}. Why the rule exists: ${f.reason}`));
  }
  return out;
}

function roomList(el) {
  const rows = (ctx.imp.room_area_deltas || []).filter((r) => r.id === el.id || (r.changed_boundary_ids || []).includes(el.id));
  const out = [];
  if (el.room) {
    out.push(node('h3', '', 'Room'), node('p', 'note', `${el.room.number || ''} ${el.room.name || ''}: ${fmt(el.room.area_m2, 2)} m2, `
      + `${(el.room.boundary_ids || []).length} bounding elements in this export`
      + `${el.room.boundary_outside_export_count ? `, ${el.room.boundary_outside_export_count} outside it` : ''}.`));
  }
  if (rows.length) {
    out.push(node('h3', '', 'Affected rooms'));
    for (const r of rows) {
      out.push(node('div', 'badge drop', `${r.number || ''} ${r.name || ''}: ${fmt(r.baseline_area_m2, 2)} to `
        + `${fmt(r.current_area_m2, 2)} m2 (${r.delta_m2 > 0 ? '+' : ''}${fmt(r.delta_m2, 2)} m2)`));
    }
  }
  return out;
}

/** Fill the inspect panel for a record, or show the hint when nothing is selected. */
export function showInspect(rec) {
  const box = $('inspect');
  box.replaceChildren();
  box.classList.toggle('empty', !rec);
  if (!rec) { box.textContent = 'Click an element to inspect it.'; return; }
  const dl = node('dl');
  for (const [k, v] of rows(rec.el, rec, rec.info)) {
    if (v === undefined || v === null || v === '') continue;
    dl.append(node('dt', '', k), node('dd', '', v));
  }
  box.append(...ruleList(rec.el.id), dl, ...materialTable(rec.el), ...roomList(rec.el));
}
