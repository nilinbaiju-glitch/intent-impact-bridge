// Light and dark themes. The HUD follows the body.dark class in index.html; the 3D scene takes its colours from here.
const KEY = 'iib-theme';

export const THEMES = {
  light: {
    background: 0xf7f7f5, edge: 0x33363b, fadedEdge: 0x33363b, fadedEdgeOpacity: 0.15,
    gridMajor: 0xbfc3c9, gridMinor: 0xe2e4e7,
    fill: { changed: 0x2f6fde, blast: 0xf0a020, unchanged: 0xd0d3d8 },
    statusEdge: { changed: 0x1f4fbf, blast: 0xd98200 },
    selected: 0xff1f8f, connected: 0x0fa596, ghostOpacity: 0.12,
  },
  dark: {
    background: 0x16191d, edge: 0xb9c0ca, fadedEdge: 0xb9c0ca, fadedEdgeOpacity: 0.14,
    gridMajor: 0x454b54, gridMinor: 0x2a2f36,
    fill: { changed: 0x3d7ef0, blast: 0xf5a623, unchanged: 0x7c838d },
    statusEdge: { changed: 0x8fb4ff, blast: 0xffc266 },
    selected: 0xff4fa8, connected: 0x34d1bf, ghostOpacity: 0.18,
  },
};

// Fixed icon markup (no user data), drawn with currentColor so it follows the HUD text colour.
const MOON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
const SUN = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2'
  + 'M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';

let name = document.body.classList.contains('dark') ? 'dark' : 'light';

export const theme = () => THEMES[name];

/** Wire the toggle button; onChange(theme) runs after every switch so the scene can recolour. */
export function initTheme(button, onChange) {
  const label = () => { // the icon shows the mode a click switches to
    const text = name === 'dark' ? 'Switch to light mode' : 'Switch to dark mode';
    button.innerHTML = name === 'dark' ? SUN : MOON;
    button.title = text;
    button.setAttribute('aria-label', text);
  };
  label();
  button.addEventListener('click', () => {
    name = name === 'dark' ? 'light' : 'dark';
    document.body.classList.toggle('dark', name === 'dark');
    try { localStorage.setItem(KEY, name); } catch { /* storage blocked: the choice lasts for this page only */ }
    label();
    onChange(theme());
  });
}
