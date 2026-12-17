using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using Autodesk.Revit.DB;
using IntentImpactBridge.Core;
using IntentImpactBridge.Export;

namespace IntentImpactBridge.Baselines
{
    /// <summary>
    /// Saves snapshots into baseline_1.json to baseline_3.json and keeps baselines_index.json in step.
    /// There are only 3 slots, so at most 3 baselines exist. Saving touches one slot and nothing else.
    /// </summary>
    internal static class BaselineStore
    {
        public const int MaxSlots = 3;
        public const string IndexFile = "baselines_index.json";
        const int MaxLabelLength = 80;

        public static string FileName(int slot) => "baseline_" + slot + ".json";

        /// <summary>Read the index, keeping only valid slots whose files exist. Never throws.</summary>
        public static BaselineIndex Load(string root)
        {
            string data = BridgeSettings.DataDir(root);
            BaselineIndex index = JsonFile.TryRead<BaselineIndex>(Path.Combine(data, IndexFile)) ?? new BaselineIndex();
            index.MaxSlots = MaxSlots;
            index.Slots = (index.Slots ?? new List<BaselineSlot>())
                .Where(s => s != null && s.Slot >= 1 && s.Slot <= MaxSlots && File.Exists(Path.Combine(data, FileName(s.Slot))))
                .GroupBy(s => s.Slot).Select(g => g.First())
                .OrderBy(s => s.Slot).ToList();
            if (index.Find(index.ActiveSlot) == null) index.ActiveSlot = 0;
            return index;
        }

        /// <summary>First empty slot, else the slot with the oldest baseline.</summary>
        public static int SuggestSlot(BaselineIndex index)
        {
            for (int n = 1; n <= MaxSlots; n++)
            {
                if (index.Find(n) == null) return n;
            }
            return index.Slots.OrderBy(s => s.SavedUtc ?? DateTime.MinValue).First().Slot;
        }

        /// <summary>Export the model with the current scope box into one slot and make it the active baseline.</summary>
        public static BaselineSlot Save(Document doc, string root, int slot, string label)
        {
            if (slot < 1 || slot > MaxSlots)
                throw new ArgumentOutOfRangeException(nameof(slot), "Slot must be between 1 and " + MaxSlots + ".");
            label = CleanLabel(label, slot);
            string data = BridgeSettings.DataDir(root);

            StateFile state = StateExporter.Build(doc, ScopeMemory.Get(root, doc));
            state.Metadata.Label = label;
            state.Metadata.Slot = slot;
            JsonFile.Write(Path.Combine(data, FileName(slot)), state);

            BaselineIndex index = Load(root);
            index.Slots.RemoveAll(s => s.Slot == slot);
            var entry = new BaselineSlot
            {
                Slot = slot,
                FileName = FileName(slot),
                Label = label,
                Timestamp = state.Metadata.Timestamp,
                ScopeBox = state.Metadata.ScopeBox,
                ProjectName = state.Metadata.ProjectName,
                ElementCount = state.Metadata.ElementCount,
                Truncated = state.Metadata.Truncated,
            };
            index.Slots.Add(entry);
            index.Slots = index.Slots.OrderBy(s => s.Slot).Take(MaxSlots).ToList();
            index.ActiveSlot = slot;
            JsonFile.Write(Path.Combine(data, IndexFile), index);

            // Keep latest_state.json in step, so the viewer does not compare an older state with the new
            // baseline. The baseline is already saved, so a failure here is not an error.
            state.Metadata.Label = null;
            state.Metadata.Slot = null;
            try { JsonFile.Write(Path.Combine(data, BridgeSettings.LatestFile), state); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            return entry;
        }

        static string CleanLabel(string label, int slot)
        {
            var sb = new StringBuilder();
            foreach (char c in label ?? "")
            {
                if (!char.IsControl(c)) sb.Append(c);
            }
            string clean = sb.ToString().Trim();
            if (clean.Length > MaxLabelLength) clean = clean.Substring(0, MaxLabelLength);
            return clean.Length > 0 ? clean : "Baseline " + slot;
        }
    }
}
