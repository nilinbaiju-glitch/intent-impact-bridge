using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;

namespace IntentImpactBridge.Export
{
    /// <summary>
    /// Real material quantities in m3 and m2. Revit's material layer quantities come first, because Revit
    /// already deducts openings and follows sloped geometry. If an element reports no materials, the volume
    /// of its solids is used instead, grouped by face material. One reader per export. Read-only.
    /// </summary>
    internal sealed class MaterialReader
    {
        public const string Layers = "material_layers", SolidFallback = "solid_fallback", Unmeasured = "unmeasured";
        const int MaxMaterials = 30;      // per element, keeps the payload small
        const double MinQty = 1e-6;       // internal units; smaller values are treated as zero
        const string NoMaterial = "No material (by category)";

        readonly Document _doc;
        readonly Options _opts = new Options { DetailLevel = ViewDetailLevel.Fine, ComputeReferences = false };
        readonly Dictionary<long, string> _names = new Dictionary<long, string>();

        public MaterialReader(Document doc) { _doc = doc; }

        /// <summary>Returns the quantity source and the materials found (never null).</summary>
        public string Read(Element el, out List<MaterialQuantity> materials)
        {
            materials = FromLayers(el);
            if (materials.Count > 0) return Layers;
            materials = FromSolids(el);
            return materials.Count > 0 ? SolidFallback : Unmeasured;
        }

        List<MaterialQuantity> FromLayers(Element el)
        {
            var list = new List<MaterialQuantity>();
            ICollection<ElementId> ids;
            try { ids = el.GetMaterialIds(false); }
            catch (Exception) { return list; }
            foreach (ElementId id in ids ?? new List<ElementId>())
            {
                if (list.Count >= MaxMaterials) break;
                double vol = Safe(() => el.GetMaterialVolume(id));
                double area = Safe(() => el.GetMaterialArea(id, false));
                if (vol < MinQty && area < MinQty) continue;
                list.Add(Entry(id, vol, area));
            }
            return list.OrderBy(m => m.MaterialName, StringComparer.Ordinal).ToList();
        }

        /// <summary>
        /// Solid volume by face material. Surface area would count both faces of a thin element, so the area is
        /// Revit's computed host area (where it exists) split across materials by volume.
        /// </summary>
        List<MaterialQuantity> FromSolids(Element el)
        {
            var volumes = new Dictionary<long, (ElementId Id, double Vol)>();
            try
            {
                foreach (Solid solid in MeshReader.Solids(el.get_Geometry(_opts)))
                {
                    ElementId mat = FirstFaceMaterial(solid);
                    double v = Safe(() => solid.Volume);
                    if (v < MinQty) continue;
                    volumes[mat.Value] = volumes.TryGetValue(mat.Value, out var cur) ? (mat, cur.Vol + v) : (mat, v);
                    if (volumes.Count >= MaxMaterials) break;
                }
            }
            catch (Exception) { return new List<MaterialQuantity>(); }   // invalid geometry: unmeasured

            double total = volumes.Values.Sum(x => x.Vol);
            Parameter hostArea = el.get_Parameter(BuiltInParameter.HOST_AREA_COMPUTED);
            double area = hostArea != null && hostArea.HasValue && hostArea.StorageType == StorageType.Double
                ? Safe(() => hostArea.AsDouble()) : 0;
            return volumes.Values
                .Select(x => Entry(x.Id, x.Vol, total > 0 ? area * x.Vol / total : 0))
                .OrderBy(m => m.MaterialName, StringComparer.Ordinal).ToList();
        }

        static ElementId FirstFaceMaterial(Solid solid)
        {
            foreach (Face f in solid.Faces)
            {
                if (f.MaterialElementId != null && f.MaterialElementId != ElementId.InvalidElementId) return f.MaterialElementId;
            }
            return ElementId.InvalidElementId;
        }

        MaterialQuantity Entry(ElementId id, double volFt3, double areaFt2) => new MaterialQuantity
        {
            MaterialName = NameOf(id),
            VolumeM3 = volFt3 < MinQty ? (double?)null
                : Math.Round(UnitUtils.ConvertFromInternalUnits(volFt3, UnitTypeId.CubicMeters), 4),
            AreaM2 = areaFt2 < MinQty ? (double?)null
                : Math.Round(UnitUtils.ConvertFromInternalUnits(areaFt2, UnitTypeId.SquareMeters), 3),
        };

        string NameOf(ElementId id)
        {
            if (id == null || id == ElementId.InvalidElementId) return NoMaterial;
            if (_names.TryGetValue(id.Value, out string name)) return name;
            try { name = _doc.GetElement(id)?.Name; }
            catch (Exception) { name = null; }
            name = string.IsNullOrWhiteSpace(name) ? "Unnamed material " + id.Value : name.Trim();
            _names[id.Value] = name;
            return name;
        }

        /// <summary>Revit value, or 0 if the call fails or returns a value that is not a finite number.</summary>
        static double Safe(Func<double> get)
        {
            try
            {
                double v = get();
                return double.IsNaN(v) || double.IsInfinity(v) || v < 0 ? 0 : v;
            }
            catch (Exception) { return 0; }
        }
    }
}
