// Geometry builders. Revit Z-up coordinates (metres) are mapped to Three.js Y-up.
import * as THREE from 'three';

export const num3 = (p) => Array.isArray(p) && p.length === 3 && p.every(Number.isFinite);
const toV = (p) => new THREE.Vector3(p[0], p[2], -p[1]);

function triples(arr) { // accepts [[x,y,z], ...] or a flat [x,y,z, ...] list
  if (!Array.isArray(arr) || !arr.length) return null;
  let out = arr;
  if (!Array.isArray(arr[0])) {
    if (arr.length % 3) return null;
    out = [];
    for (let i = 0; i < arr.length; i += 3) out.push(arr.slice(i, i + 3));
  }
  return out.every(num3) ? out : null;
}

/** Mesh from exported vertices and faces, or null if missing, invalid or over the vertex budget. */
export function meshGeometry(el, budget) {
  const verts = triples(el.vertices), faces = triples(el.faces);
  if (!verts || !faces || verts.length > budget.left) return null;
  if (!faces.every((f) => f.every((i) => Number.isInteger(i) && i >= 0 && i < verts.length))) return null;
  budget.left -= verts.length;
  const pos = new Float32Array(verts.length * 3);
  verts.forEach((p, i) => pos.set([p[0], p[2], -p[1]], i * 3));
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(faces.flat());
  g.computeVertexNormals();
  return g;
}

/** Axis-aligned box from bounds_min and bounds_max. */
export function boxGeometry(el) {
  const a = toV(el.bounds_min), b = toV(el.bounds_max);
  const min = a.clone().min(b), max = a.clone().max(b);
  const size = max.clone().sub(min).max(new THREE.Vector3(0.01, 0.01, 0.01));
  const g = new THREE.BoxGeometry(size.x, size.y, size.z);
  g.translate((min.x + max.x) / 2, (min.y + max.y) / 2, (min.z + max.z) / 2);
  return g;
}

/** Ground grid under the model with 1 m cells (coarser on large sites), in the theme's colours. */
export function groundGrid(box, t) {
  if (box.isEmpty()) return null;
  const size = box.getSize(new THREE.Vector3());
  const span = Math.max(size.x, size.z) * 1.4 + 2;
  const cell = span > 400 ? 10 : span > 120 ? 5 : 1;
  const divisions = Math.min(400, Math.ceil(span / cell));
  const grid = new THREE.GridHelper(divisions * cell, divisions, t.gridMajor, t.gridMinor);
  const c = box.getCenter(new THREE.Vector3());
  grid.position.set(c.x, box.min.y - 0.02, c.z);
  grid.material.transparent = true;
  grid.material.opacity = 0.8;
  grid.raycast = () => {}; // never picked by clicks
  return grid;
}
