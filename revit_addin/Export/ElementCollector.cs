using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;

namespace IntentImpactBridge.Export
{
    /// <summary>Read-only element collection by category, with an optional scope box and a hard cap.</summary>
    internal static class ElementCollector
    {
        static readonly (BuiltInCategory Cat, string Label, double Weight)[] Categories =
        {
            (BuiltInCategory.OST_Walls, "Walls", 0.8), (BuiltInCategory.OST_Roofs, "Roofs", 0.8),
            (BuiltInCategory.OST_Floors, "Floors", 0.8), (BuiltInCategory.OST_CurtainWallPanels, "Curtain Panels", 0.7),
            (BuiltInCategory.OST_Doors, "Doors", 0.5), (BuiltInCategory.OST_Rooms, "Rooms", 0.6),
        };

        /// <summary>Viewer label and default intent weight for an element's category.</summary>
        public static bool TryLabel(Element el, out string label, out double weight)
        {
            label = null;
            weight = 0.5;
            Category cat = el.Category;
            if (cat == null) return false;
            foreach (var c in Categories)
            {
                if (c.Cat != cat.BuiltInCategory) continue;
                label = c.Label;
                weight = c.Weight;
                return true;
            }
            label = cat.Name;
            return true;
        }

        /// <summary>Viewer labels of the categories this exporter reads.</summary>
        public static List<string> Labels() => Categories.Select(c => c.Label).ToList();

        public static List<string> ScopeBoxNames(Document doc) =>
            ScopeBoxes(doc).Select(b => b.Name).OrderBy(n => n, StringComparer.CurrentCultureIgnoreCase).ToList();

        /// <summary>
        /// Up to cap elements of the tracked categories. A blank scope box name means the whole model.
        /// Throws if a named scope box is not in the model.
        /// </summary>
        public static List<Element> Collect(Document doc, string scopeBoxName, int cap, out bool truncated)
        {
            var cats = Categories.Select(c => c.Cat).ToList();
            FilteredElementCollector col = new FilteredElementCollector(doc)
                .WherePasses(new ElementMulticategoryFilter(cats))
                .WhereElementIsNotElementType();
            if (!string.IsNullOrWhiteSpace(scopeBoxName)) col = col.WherePasses(ScopeFilter(doc, scopeBoxName));

            var picked = new List<Element>();
            truncated = false;
            foreach (Element el in col)
            {
                if (picked.Count >= cap)
                {
                    truncated = true;
                    break;
                }
                picked.Add(el);
            }
            return picked;
        }

        static IEnumerable<Element> ScopeBoxes(Document doc) =>
            new FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_VolumeOfInterest).WhereElementIsNotElementType();

        static ElementFilter ScopeFilter(Document doc, string name)
        {
            Element box = ScopeBoxes(doc).FirstOrDefault(b =>
                string.Equals(b.Name.Trim(), name.Trim(), StringComparison.OrdinalIgnoreCase));
            BoundingBoxXYZ bb = box?.get_BoundingBox(null);
            if (bb == null)
            {
                string names = string.Join(", ", ScopeBoxNames(doc));
                throw new InvalidOperationException("Scope box '" + name + "' was not found. Available scope boxes: "
                    + (names.Length > 0 ? names : "none in this model") + ".");
            }
            // A rotated scope box uses its axis-aligned extents, the same as the Dynamo exporter.
            return new BoundingBoxIntersectsFilter(new Outline(bb.Min, bb.Max));
        }
    }
}
