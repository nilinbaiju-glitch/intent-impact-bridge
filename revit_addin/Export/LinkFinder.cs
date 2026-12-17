using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;

namespace IntentImpactBridge.Export
{
    /// <summary>Connections used by the scorer's blast radius: joins, hosts, rooms, wall inserts and touching boxes.</summary>
    internal static class LinkFinder
    {
        const double TouchTolM = 0.05;   // bounding boxes closer than this count as adjacent

        public static List<ElementId> Direct(Document doc, Element el)
        {
            var ids = new List<ElementId>();
            try { ids.AddRange(JoinGeometryUtils.GetJoinedElements(doc, el)); }
            catch (Exception) { /* rooms and some elements cannot join geometry */ }
            if (el is FamilyInstance fi)
            {
                TryAdd(ids, () => fi.Host);
                TryAdd(ids, () => fi.FromRoom);
                TryAdd(ids, () => fi.ToRoom);
            }
            if (el is HostObject host) ids.AddRange(Inserts(host));
            return ids;
        }

        /// <summary>Openings, doors, windows and embedded walls hosted by a wall, roof or floor.</summary>
        public static IList<ElementId> Inserts(HostObject host)
        {
            try { return host.FindInserts(true, false, true, true) ?? new List<ElementId>(); }
            catch (Exception) { return new List<ElementId>(); }
        }

        /// <summary>Link records whose bounding boxes touch, sweeping along X so it stays fast.</summary>
        public static void AddTouching(List<ElementRecord> records)
        {
            List<ElementRecord> rows = records.OrderBy(r => r.BoundsMin[0]).ToList();
            for (int i = 0; i < rows.Count; i++)
            {
                ElementRecord a = rows[i];
                for (int j = i + 1; j < rows.Count; j++)
                {
                    ElementRecord b = rows[j];
                    if (b.BoundsMin[0] > a.BoundsMax[0] + TouchTolM) break;
                    if (Overlaps(a, b, 1) && Overlaps(a, b, 2))
                    {
                        a.Links.Add(b.Id);
                        b.Links.Add(a.Id);
                    }
                }
            }
        }

        static bool Overlaps(ElementRecord a, ElementRecord b, int k) =>
            b.BoundsMin[k] <= a.BoundsMax[k] + TouchTolM && a.BoundsMin[k] <= b.BoundsMax[k] + TouchTolM;

        static void TryAdd(List<ElementId> ids, Func<Element> get)
        {
            try
            {
                Element other = get();
                if (other != null) ids.Add(other.Id);
            }
            catch (Exception) { /* not available for this family or phase */ }
        }
    }
}
