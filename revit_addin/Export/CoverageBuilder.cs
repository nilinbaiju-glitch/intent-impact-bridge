using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;

namespace IntentImpactBridge.Export
{
    /// <summary>
    /// States what an export covers and what it leaves out, so a capped or partial export is never
    /// mistaken for a full building check. Read-only.
    /// </summary>
    internal static class CoverageBuilder
    {
        const int MaxLinkNames = 200;

        public static Coverage Build(Document doc, string scopeBox, int cap, bool truncated, int skipped,
            List<ElementRecord> records)
        {
            return new Coverage
            {
                ScopeBoxName = scopeBox,
                ExportedCount = records.Count,
                ElementCap = cap,
                Truncated = truncated,
                ExcludedLinks = LinkNames(doc, out int linkCount),
                ExcludedLinkCount = linkCount,
                SkippedElementsCount = skipped,
                IncludedCategories = ElementCollector.Labels(),
                PhasesDetected = Phases(doc, records),
            };
        }

        /// <summary>Names of linked Revit models. Their elements are not read by this exporter.</summary>
        static List<string> LinkNames(Document doc, out int count)
        {
            var names = new List<string>();
            count = 0;
            try
            {
                foreach (Element link in new FilteredElementCollector(doc).OfClass(typeof(RevitLinkInstance)))
                {
                    count++;
                    string name = link.Name;
                    if (names.Count < MaxLinkNames && !string.IsNullOrWhiteSpace(name)) names.Add(name.Trim());
                }
            }
            catch (Exception) { names.Add("Linked models could not be listed"); }
            return names.Distinct().OrderBy(n => n, StringComparer.CurrentCultureIgnoreCase).ToList();
        }

        /// <summary>Phases used by exported elements, in the model's phase order.</summary>
        static List<string> Phases(Document doc, List<ElementRecord> records)
        {
            var used = new HashSet<string>(records.SelectMany(r => new[] { r.PhaseCreated, r.PhaseDemolished })
                .Where(p => !string.IsNullOrEmpty(p)));
            var ordered = new List<string>();
            try
            {
                foreach (Phase phase in doc.Phases)
                {
                    if (used.Remove(phase.Name)) ordered.Add(phase.Name);
                }
            }
            catch (Exception) { /* fall through to the unordered names */ }
            ordered.AddRange(used.OrderBy(p => p, StringComparer.Ordinal));
            return ordered;
        }
    }
}
