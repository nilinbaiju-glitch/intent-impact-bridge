# Dynamo Python node (PythonNet3 / CPython3): export Revit element state for the intent-impact-bridge viewer.
# Revit 2024-2027, no Dynamo packages. Read-only: no transaction is opened.
# Inputs:  IN[0] save_as_baseline (bool)   IN[1] project folder (the one holding data/)
#          IN[2] scope box name (case-insensitive; blank or unknown = nothing exported, names listed)
#          IN[3] view name (optional, blank = whole model)   IN[4] workset name (optional)
# Output:  one-line status string for a Watch node.
import clr, os, json, time, datetime
clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")
from Autodesk.Revit.DB import (FilteredElementCollector, FilteredWorksetCollector, WorksetKind, View,
    ElementMulticategoryFilter, ElementWorksetFilter, BuiltInCategory, BuiltInParameter, ElementId,
    UnitUtils, UnitTypeId, JoinGeometryUtils, FamilyInstance, Wall, StorageType, Options, ViewDetailLevel,
    Outline, BoundingBoxIntersectsFilter)
from System.Collections.Generic import List
from RevitServices.Persistence import DocumentManager

MAX_ELEMENTS = 1500          # hard cap so Revit and the browser stay responsive
TOUCH_TOL_M = 0.05           # bounding boxes closer than this count as adjacent
MESH_LABELS = ("Walls", "Roofs")  # categories exported as triangulated solids
MAX_MESH_VERTS = 4000        # per element; a larger mesh falls back to the bounding box
MESH_BUDGET = 150000         # per export; stays under the viewer's 200,000 vertex cap
DOOR_FALLBACK_M = (0.9, 2.1, 0.2)  # width, height, depth when parameters are missing
FT = UnitUtils.ConvertFromInternalUnits(1.0, UnitTypeId.Meters)  # metres per internal foot
CATS = [(BuiltInCategory.OST_Walls, "Walls", 0.8), (BuiltInCategory.OST_Roofs, "Roofs", 0.8),
        (BuiltInCategory.OST_Floors, "Floors", 0.8), (BuiltInCategory.OST_CurtainWallPanels, "Curtain Panels", 0.7),
        (BuiltInCategory.OST_Doors, "Doors", 0.5), (BuiltInCategory.OST_Rooms, "Rooms", 0.6)]
WEIGHT_PARAMS, CARBON_PARAMS, ZONE_PARAMS = ("Intent_Weight", "IIB_Intent_Weight"), ("Carbon_kg", "IIB_Carbon_kg"), ("Zone", "IIB_Zone")
M2_PARAMS, M3_PARAMS = ("Carbon_kg_per_m2", "IIB_Carbon_kg_per_m2"), ("Carbon_kg_per_m3", "IIB_Carbon_kg_per_m3")
ROLE_PARAMS, ROLES = ("Intent_Role", "IIB_Intent_Role"), ("primary", "secondary", "opening", "space")

def _id(eid):  # ElementId.Value from 2024; IntegerValue kept for safety
    return eid.Value if hasattr(eid, "Value") else eid.IntegerValue

def _m(feet):
    return round(feet * FT, 4)

def _number(el, names, default):
    for n in names:
        p = el.LookupParameter(n)
        if p is None or not p.HasValue:
            continue
        if p.StorageType == StorageType.Double:
            return p.AsDouble()
        if p.StorageType == StorageType.Integer:
            return float(p.AsInteger())
        try:
            return float(p.AsString() or p.AsValueString())
        except (TypeError, ValueError):
            continue
    return default

def _text(el, names):
    for n in names:
        p = el.LookupParameter(n)
        if p is not None and p.HasValue and (p.AsString() or p.AsValueString()):
            return p.AsString() or p.AsValueString()
    return None

def _num_any(sources, names):  # instance first, then type
    for src in sources:
        v = _number(src, names, None) if src is not None else None
        if v is not None:
            return v
    return None

def _qty(el, bip, power):  # computed area (power 2) or volume (power 3) in metric units
    p = el.get_Parameter(bip)
    if p is None or not p.HasValue or p.StorageType != StorageType.Double or p.AsDouble() <= 0:
        return None
    return round(p.AsDouble() * FT ** power, 3)

def _role(el, typ, label):
    """Intent role from an Intent_Role parameter, else wall function and structural flag."""
    for src in (el, typ):
        r = (_text(src, ROLE_PARAMS) or "").strip().lower() if src is not None else ""
        if r in ROLES:
            return r
    if label != "Walls":
        return None  # the scorer falls back on the category
    fn = typ.get_Parameter(BuiltInParameter.FUNCTION_PARAM) if typ is not None else None
    st = el.get_Parameter(BuiltInParameter.WALL_STRUCTURAL_SIGNIFICANT)
    exterior = fn is not None and fn.HasValue and fn.AsInteger() != 0  # 0 = Interior
    structural = st is not None and st.HasValue and st.AsInteger() == 1
    return "primary" if exterior or structural else "secondary"

def _name(el, label):
    if label == "Rooms":
        num, nm = el.get_Parameter(BuiltInParameter.ROOM_NUMBER), el.get_Parameter(BuiltInParameter.ROOM_NAME)
        parts = [p.AsString() for p in (num, nm) if p is not None and p.AsString()]
        return " - ".join(parts) or "Room"
    try:
        return el.Name
    except Exception:
        return label

def _param_ft(sources, bips):
    for src in sources:
        for bip in bips:
            p = src.get_Parameter(bip) if src is not None else None
            if p is not None and p.HasValue and p.StorageType == StorageType.Double and p.AsDouble() > 0:
                return p.AsDouble()
    return None

def _box(verts):  # 8 corners (bottom 0-3, top 4-7) -> bounds, vertices, faces
    lo = [min(v[k] for v in verts) for k in range(3)]
    hi = [max(v[k] for v in verts) for k in range(3)]
    faces = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7]]
    for i in range(4):
        j = (i + 1) % 4
        faces += [[i, j, j + 4], [i, j + 4, i + 4]]
    return lo, hi, verts, faces

def _door_box(el):
    """Oriented box from location point, hand/facing and width/height; ignores swing arcs."""
    pt = getattr(getattr(el, "Location", None), "Point", None)
    hand, face = getattr(el, "HandOrientation", None), getattr(el, "FacingOrientation", None)
    if pt is None or hand is None or face is None:
        return None
    sources = (el, getattr(el, "Symbol", None))
    fw, fh, fd = DOOR_FALLBACK_M
    w = _param_ft(sources, (BuiltInParameter.DOOR_WIDTH, BuiltInParameter.FAMILY_WIDTH_PARAM))
    h = _param_ft(sources, (BuiltInParameter.DOOR_HEIGHT, BuiltInParameter.FAMILY_HEIGHT_PARAM))
    d = getattr(getattr(el, "Host", None), "Width", None)
    w, h, d = (w * FT if w else fw), (h * FT if h else fh), (d * FT if d else fd)
    o = [pt.X * FT, pt.Y * FT, pt.Z * FT]
    verts = []
    for z in (o[2], o[2] + h):
        for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append([round(o[0] + hand.X * s * w / 2 + face.X * t * d / 2, 4),
                          round(o[1] + hand.Y * s * w / 2 + face.Y * t * d / 2, 4), round(z, 4)])
    return _box(verts), round(w * h, 3)  # box, opening area in m2

def _solids(geom):
    for g in geom or []:
        inst = getattr(g, "GetInstanceGeometry", None)
        if inst is not None:
            for s in _solids(inst()):
                yield s
            continue
        try:
            if g.Faces.Size > 0 and g.Volume > 1e-9:  # only Solids have both; skip empty ones
                yield g
        except Exception:
            pass

def _mesh(el, opts, budget):
    """Triangulated solids in metres, or None (falls back to the bounding box)."""
    verts, index, faces = [], {}, []
    try:
        for solid in _solids(el.get_Geometry(opts)):
            for face in solid.Faces:
                tri_mesh = face.Triangulate()
                for t in range(tri_mesh.NumTriangles if tri_mesh is not None else 0):
                    tri, ids = tri_mesh.get_Triangle(t), []
                    for k in range(3):
                        p = tri.get_Vertex(k)
                        key = (_m(p.X), _m(p.Y), _m(p.Z))
                        if key not in index:
                            index[key] = len(verts)
                            verts.append(list(key))
                        ids.append(index[key])
                    if len(set(ids)) == 3:
                        faces.append(ids)
                    if len(verts) > MAX_MESH_VERTS:
                        return None
    except Exception:
        return None  # invalid geometry
    if not faces or len(verts) > budget[0]:
        return None
    budget[0] -= len(verts)
    return verts, faces

def _inserts(el):
    try:
        return list(el.FindInserts(True, False, True, True))  # openings, doors, windows, embedded walls
    except Exception:
        return []

def _scope_box(doc, name):
    """Return (filter, scope box name) or (None, message listing the scope boxes in the model)."""
    boxes = list(FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_VolumeOfInterest)
                 .WhereElementIsNotElementType())
    match = [b for b in boxes if name and b.Name.strip().lower() == name.lower()]
    bb = match[0].get_BoundingBox(None) if match else None
    if bb is None:
        why = "no scope box name given" if not name else "scope box not found: '%s'" % name
        names = ", ".join(sorted(b.Name for b in boxes)) or "none in this model"
        return None, "%s. Available scope boxes: %s" % (why, names)
    # Rotated scope boxes use their axis-aligned extents.
    return BoundingBoxIntersectsFilter(Outline(bb.Min, bb.Max)), match[0].Name

def _collect(doc, sb_filter, sb_name, view_name, workset_name):
    cats = List[BuiltInCategory]([c[0] for c in CATS])
    col, source = FilteredElementCollector(doc), "scope box " + sb_name
    if view_name:
        found = [v for v in FilteredElementCollector(doc).OfClass(View) if not v.IsTemplate and v.Name == view_name]
        if not found:
            raise ValueError("view not found: " + view_name)
        col, source = FilteredElementCollector(doc, found[0].Id), source + " in view " + view_name
    if workset_name:
        if not doc.IsWorkshared:
            raise ValueError("model is not workshared; clear the workset input")
        ws = [w for w in FilteredWorksetCollector(doc).OfKind(WorksetKind.UserWorkset) if w.Name == workset_name]
        if not ws:
            raise ValueError("workset not found: " + workset_name)
        col, source = col.WherePasses(ElementWorksetFilter(ws[0].Id)), source + ", workset " + workset_name
    col = col.WherePasses(sb_filter)
    picked, truncated = [], False
    for el in col.WherePasses(ElementMulticategoryFilter(cats)).WhereElementIsNotElementType():
        if len(picked) >= MAX_ELEMENTS:
            truncated = True
            break
        picked.append(el)
    return picked, source, truncated

def _direct_links(doc, el):
    ids = []
    try:
        ids.extend(JoinGeometryUtils.GetJoinedElements(doc, el))
    except Exception:
        pass  # rooms and some elements cannot join geometry
    if isinstance(el, FamilyInstance):
        for rel in ("Host", "FromRoom", "ToRoom"):
            try:
                other = getattr(el, rel)
                if other is not None:
                    ids.append(other.Id)
            except Exception:
                pass
    if isinstance(el, Wall):
        ids.extend(_inserts(el))
    return ids

def _add_touching(records):
    rows = sorted(records, key=lambda r: r["bounds_min"][0])
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if b["bounds_min"][0] > a["bounds_max"][0] + TOUCH_TOL_M:
                break
            if all(b["bounds_min"][k] <= a["bounds_max"][k] + TOUCH_TOL_M and
                   a["bounds_min"][k] <= b["bounds_max"][k] + TOUCH_TOL_M for k in (1, 2)):
                a["_links"].add(b["id"]); b["_links"].add(a["id"])

def _write(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    for attempt in range(3):  # the viewer server may be reading the old file
        try:
            return os.replace(tmp, path)
        except PermissionError:
            time.sleep(0.2)
    raise IOError("could not replace " + path + " (file locked)")

def main(inputs):
    flag = inputs[0] if len(inputs) > 0 else False
    baseline = flag if isinstance(flag, bool) else str(flag).strip().lower() in ("true", "1", "yes")
    root = str(inputs[1] or "").strip() if len(inputs) > 1 else ""
    sb_input, view_name, workset_name = [str(inputs[i] or "").strip() if len(inputs) > i else "" for i in (2, 3, 4)]
    if not root or not os.path.isdir(root):
        raise ValueError("project folder not found: '%s'" % root)
    doc = DocumentManager.Instance.CurrentDBDocument
    sb_filter, sb_name = _scope_box(doc, sb_input)
    if sb_filter is None:
        return "NOT EXPORTED: " + sb_name  # nothing written, so the viewer keeps the last good state
    labels = {_id(ElementId(c[0])): (c[1], c[2]) for c in CATS}
    elements, source, truncated = _collect(doc, sb_filter, sb_name, view_name, workset_name)
    uid_of = {_id(el.Id): el.UniqueId for el in elements}
    records, skipped, meshed = [], 0, 0
    opts, budget = Options(), [MESH_BUDGET]
    opts.DetailLevel, opts.ComputeReferences = ViewDetailLevel.Fine, False
    for el in elements:
        bb = el.get_BoundingBox(None)
        if bb is None or el.Category is None:
            skipped += 1  # unplaced rooms, elements without geometry
            continue
        label, default_w = labels.get(_id(el.Category.Id), (el.Category.Name, 0.5))
        lvl, typ = doc.GetElement(el.LevelId), doc.GetElement(el.GetTypeId())
        carbon = _number(el, CARBON_PARAMS, None)  # explicit total; blank lets the scorer estimate
        rec = {"id": el.UniqueId, "category": label, "name": _name(el, label),
            "type_name": _name(typ, "") if typ is not None else None, "intent_role": _role(el, typ, label),
            "zone": _text(el, ZONE_PARAMS) or (lvl.Name if lvl is not None else "Unzoned"),
            "bounds_min": [_m(bb.Min.X), _m(bb.Min.Y), _m(bb.Min.Z)],
            "bounds_max": [_m(bb.Max.X), _m(bb.Max.Y), _m(bb.Max.Z)],
            "intent_weight": round(min(1.0, max(0.0, _number(el, WEIGHT_PARAMS, default_w))), 3),
            "carbon_kg": round(carbon, 1) if carbon is not None else None,
            "carbon_kg_per_m2": _num_any((el, typ), M2_PARAMS), "carbon_kg_per_m3": _num_any((el, typ), M3_PARAMS),
            "area_m2": _qty(el, BuiltInParameter.HOST_AREA_COMPUTED, 2),
            "volume_m3": _qty(el, BuiltInParameter.HOST_VOLUME_COMPUTED, 3),
            "_links": {uid_of[_id(i)] for i in _direct_links(doc, el) if _id(i) in uid_of}}
        if label == "Doors":
            door = _door_box(el)
            if door is not None:
                (rec["bounds_min"], rec["bounds_max"], rec["vertices"], rec["faces"]), rec["area_m2"] = door
            host = getattr(el, "Host", None)
            if host is not None and _id(host.Id) in uid_of:
                rec["host_id"] = uid_of[_id(host.Id)]
        elif label in MESH_LABELS:
            mesh = _mesh(el, opts, budget)
            if mesh is not None:
                rec["vertices"], rec["faces"] = mesh
                meshed += 1
        if label == "Walls":
            ins = _inserts(el)
            rec["opening_count"] = len(ins)
            rec["opening_ids"] = sorted(uid_of[_id(i)] for i in ins if _id(i) in uid_of)
        records.append(rec)
    _add_touching(records)
    for r in records:
        r["connected_ids"] = sorted(r.pop("_links") - {r["id"]})
    payload = {"metadata": {"project_name": doc.Title, "source": source, "truncated": truncated,
                            "timestamp": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "element_count": len(records)}, "elements": records}
    name = "baseline_state.json" if baseline else "latest_state.json"
    _write(os.path.join(root, "data", name), payload)
    note = " (capped at %d)" % MAX_ELEMENTS if truncated else ""
    return "OK: %d elements (%d meshed) from %s written to data/%s%s; %d skipped." % (
        len(records), meshed, source, name, note, skipped)

try:
    OUT = main(IN)
except Exception as exc:
    OUT = "ERROR: %s" % exc
