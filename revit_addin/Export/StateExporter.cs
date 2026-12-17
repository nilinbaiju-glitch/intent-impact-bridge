using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Autodesk.Revit.DB;
using IntentImpactBridge.Core;

namespace IntentImpactBridge.Export
{
    /// <summary>
    /// Builds the model state read by scorer.py. Read-only: no Transaction is opened, so it is safe
    /// from commands and from the tracker's external event.
    /// </summary>
    internal static class StateExporter
    {
        public static StateFile Build(Document doc, string scopeBoxName)
        {
            int cap = BridgeSettings.MaxElements;
            List<Element> elements = ElementCollector.Collect(doc, scopeBoxName, cap, out bool truncated);
            Dictionary<long, string> uidOf = elements.ToDictionary(e => e.Id.Value, e => e.UniqueId);
            var builder = new RecordBuilder(doc, uidOf);
            var records = new List<ElementRecord>(elements.Count);
            int skipped = 0;
            foreach (Element el in elements)
            {
                ElementRecord rec = null;
                try { rec = builder.Build(el); }
                catch (Exception) { /* one bad element must not stop the export */ }
                if (rec == null) skipped++;
                else records.Add(rec);
            }

            LinkFinder.AddTouching(records);
            LinkRoomsBothWays(records);
            foreach (ElementRecord r in records)
            {
                r.Links.Remove(r.Id);
                r.ConnectedIds = r.Links.OrderBy(s => s, StringComparer.Ordinal).ToList();
            }

            string scope = string.IsNullOrWhiteSpace(scopeBoxName) ? null : scopeBoxName.Trim();
            var meta = new StateMetadata
            {
                ProjectName = doc.Title,
                Source = scope == null ? "whole model" : "scope box " + scope,
                ScopeBox = scope ?? "",
                Truncated = truncated,
                MaxElements = cap,
                Timestamp = DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", CultureInfo.InvariantCulture),
                ElementCount = records.Count,
                SkippedCount = skipped,
                MeshedCount = builder.Meshed,
            };
            Coverage coverage = CoverageBuilder.Build(doc, scope, cap, truncated, skipped, records);
            return new StateFile { Metadata = meta, Coverage = coverage, Elements = records };
        }

        /// <summary>
        /// A room already links to its bounding elements. Add the reverse link, so moving a bounding wall
        /// reaches the room in the scorer's blast radius.
        /// </summary>
        static void LinkRoomsBothWays(List<ElementRecord> records)
        {
            Dictionary<string, ElementRecord> byId = records.ToDictionary(r => r.Id, r => r);
            foreach (ElementRecord room in records.Where(r => r.Room != null))
            {
                foreach (string uid in room.Room.BoundaryIds)
                {
                    if (byId.TryGetValue(uid, out ElementRecord wall)) wall.Links.Add(room.Id);
                }
            }
        }

        /// <summary>Export with the project's remembered scope box and write data/latest_state.json.</summary>
        public static StateFile WriteLatest(Document doc, string root)
        {
            StateFile state = Build(doc, ScopeMemory.Get(root, doc));
            JsonFile.Write(Path.Combine(BridgeSettings.DataDir(root), BridgeSettings.LatestFile), state);
            return state;
        }
    }
}
