// Always-visible coverage line over the 3D view, so a capped or partial export is never read as a full check.
const node = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = String(text);
  return n;
};

/** Fill the banner from a /api/state payload. */
export function renderCoverage(box, state) {
  const cov = state.coverage, audit = state.impact?.carbon_audit;
  if (!cov) {
    box.replaceChildren(node('span', 'cov-warn', 'No coverage record in this export. Update the Revit add-in.'));
    return;
  }
  const n = (v) => (Number.isFinite(v) ? v.toLocaleString('en-GB') : '?');
  const links = cov.excluded_link_count || 0;
  const carbon = audit ? `Carbon: ${audit.lifecycle_stage} ${audit.factor_source === 'sample_ice_v3_estimate'
    ? 'sample estimates' : `(${audit.factor_source})`}` : 'Carbon: no factor table';
  const parts = [`Scope Box: ${cov.scope_box_name || 'whole model'}`,
    `${n(cov.exported_count)}/${n(cov.element_cap)} elements`,
    `${links} linked model${links === 1 ? '' : 's'} excluded`, carbon];
  if (cov.skipped_elements_count) parts.push(`${n(cov.skipped_elements_count)} skipped`);
  const line = node('span', 'cov-line', parts.join(' | '));
  if (links) line.title = `Not analysed: ${(cov.excluded_links || []).join(', ')}`;
  const items = [line];
  if (cov.truncated) {
    items.unshift(node('span', 'cov-cap', `CAPPED EXPORT: only the first ${n(cov.element_cap)} elements. Not a full check.`));
  }
  box.replaceChildren(...items);
  box.classList.toggle('capped', !!cov.truncated);
}
