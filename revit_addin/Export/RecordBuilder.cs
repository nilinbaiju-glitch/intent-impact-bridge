using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Architecture;

namespace IntentImpactBridge.Export
{
    /// <summary>Turns one Revit element into an ElementRecord. Reads only; never changes the model.</summary>
    internal sealed class RecordBuilder
    {
        static readonly string[] WeightParams = { "Intent_Weight", "IIB_Intent_Weight" };
        static readonly string[] CarbonParams = { "Carbon_kg", "IIB_Carbon_kg" };
        static readonly string[] ZoneParams = { "Zone", "IIB_Zone" };
        static readonly string[] PerM2Params = { "Carbon_kg_per_m2", "IIB_Carbon_kg_per_m2" };
        static readonly string[] PerM3Params = { "Carbon_kg_per_m3", "IIB_Carbon_kg_per_m3" };

        readonly Document _doc;
        readonly Dictionary<long, string> _uidOf;   // ElementId value to UniqueId, for elements in this export
        readonly MeshReader _meshes = new MeshReader();
        readonly MaterialReader _materials;

        public int Meshed { get; private set; }

        public RecordBuilder(Document doc, Dictionary<long, string> uidOf)
        {
            _doc = doc;
            _uidOf = uidOf;
            _materials = new MaterialReader(doc);
        }

        /// <summary>Returns null for elements with no geometry, such as unplaced rooms.</summary>
        public ElementRecord Build(Element el)
        {
            BoundingBoxXYZ bb = el.get_BoundingBox(null);
            if (bb == null || !ElementCollector.TryLabel(el, out string label, out double defaultWeight)) return null;
            Element level = _doc.GetElement(el.LevelId);
            Element type = _doc.GetElement(el.GetTypeId());
            double? carbon = ParamReader.Number(el, CarbonParams);   // blank lets the scorer estimate

            var rec = new ElementRecord
            {
                Id = el.UniqueId,
                Category = label,
                Name = ParamReader.Name(el, label),
                TypeName = ParamReader.Name(type, ""),
                IntentRole = ParamReader.Role(el, type, label),
                Zone = ParamReader.Text(el, ZoneParams) ?? level?.Name ?? "Unzoned",
                BoundsMin = ParamReader.Point(bb.Min),
                BoundsMax = ParamReader.Point(bb.Max),
                IntentWeight = Math.Round(Math.Min(1.0, Math.Max(0.0, ParamReader.Number(el, WeightParams) ?? defaultWeight)), 3),
                CarbonKg = carbon.HasValue ? Math.Round(carbon.Value, 1) : (double?)null,
                CarbonPerM2 = ParamReader.NumberAny(el, type, PerM2Params),
                CarbonPerM3 = ParamReader.NumberAny(el, type, PerM3Params),
                AreaM2 = ParamReader.Quantity(el, BuiltInParameter.HOST_AREA_COMPUTED, 2),
                VolumeM3 = ParamReader.Quantity(el, BuiltInParameter.HOST_VOLUME_COMPUTED, 3),
            };
            foreach (ElementId id in LinkFinder.Direct(_doc, el)) AddLink(rec, id);
            DependencyReader.Phases(_doc, el, rec);

            if (el is Room room)
            {
                rec.Room = DependencyReader.ReadRoom(room, _uidOf);
                foreach (string uid in rec.Room.BoundaryIds) rec.Links.Add(uid);
            }
            else
            {
                rec.QuantitySource = _materials.Read(el, out List<MaterialQuantity> materials);
                rec.Materials = materials;
            }

            if (el is FamilyInstance fi)
            {
                // Type names can repeat across families, so the family name tells them apart.
                try { rec.FamilyName = fi.Symbol?.FamilyName; } catch (Exception) { /* leave it out */ }
                Element host = null;
                try { host = fi.Host; } catch (Exception) { /* no host for this family */ }
                if (host != null && _uidOf.TryGetValue(host.Id.Value, out string hostUid)) rec.HostId = hostUid;
            }

            if (label == "Doors" && el is FamilyInstance door)
            {
                DoorBox.TryApply(door, rec);
                DependencyReader.Door(door, rec);
            }
            else if ((label == "Walls" || label == "Roofs") && _meshes.TryRead(el, out var verts, out var faces))
            {
                rec.Vertices = verts;
                rec.Faces = faces;
                Meshed++;
            }

            if (el is HostObject hostObj)
            {
                IList<ElementId> inserts = LinkFinder.Inserts(hostObj);
                rec.OpeningCount = inserts.Count;
                rec.OpeningIds = inserts.Where(i => _uidOf.ContainsKey(i.Value))
                    .Select(i => _uidOf[i.Value]).OrderBy(s => s, StringComparer.Ordinal).ToList();
            }
            return rec;
        }

        void AddLink(ElementRecord rec, ElementId id)
        {
            if (id != null && _uidOf.TryGetValue(id.Value, out string uid)) rec.Links.Add(uid);
        }
    }
}
