// Export Review Summary (.md): downloads GET /api/report for the baseline being viewed.
const TIMEOUT_MS = 15000;

function fileName(project) {
  const safe = String(project || 'model').replace(/[^A-Za-z0-9_-]+/g, '_').slice(0, 40);
  const d = new Date(), pad = (v) => String(v).padStart(2, '0');
  return `design-review_${safe}_${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}.md`;
}

/** button: the export button; query(): the baseline query string; project(): the project name; say(text, isError). */
export function initReportExport(button, query, project, say) {
  button.addEventListener('click', async () => {
    button.disabled = true;
    const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
    try {
      const res = await fetch(`/api/report${query() ? `${query()}&` : '?'}format=md`, { cache: 'no-store', signal: ctrl.signal });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.error || `Server returned ${res.status}.`);
      }
      const url = URL.createObjectURL(new Blob([await res.text()], { type: 'text/markdown' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = fileName(project());
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      say('Review summary exported.', false);
    } catch (err) {
      say(`Export failed: ${err.name === 'AbortError' ? 'the server did not respond in time.' : err.message}`, true);
    } finally {
      clearTimeout(timer);
      button.disabled = false;
    }
  });
}
