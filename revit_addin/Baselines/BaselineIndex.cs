using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Runtime.Serialization;

namespace IntentImpactBridge.Baselines
{
    /// <summary>One entry in data/baselines_index.json.</summary>
    [DataContract]
    internal sealed class BaselineSlot
    {
        [DataMember(Name = "slot", Order = 1)] public int Slot;
        [DataMember(Name = "file", Order = 2)] public string FileName;
        [DataMember(Name = "label", Order = 3)] public string Label;
        [DataMember(Name = "timestamp", Order = 4)] public string Timestamp;
        [DataMember(Name = "scope_box", Order = 5)] public string ScopeBox;
        [DataMember(Name = "project_name", Order = 6)] public string ProjectName;
        [DataMember(Name = "element_count", Order = 7)] public int ElementCount;
        [DataMember(Name = "truncated", Order = 8)] public bool Truncated;

        public DateTime? SavedUtc =>
            DateTime.TryParse(Timestamp, CultureInfo.InvariantCulture, DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal,
                out DateTime t) ? t : (DateTime?)null;

        public string Describe()
        {
            string when = SavedUtc.HasValue
                ? SavedUtc.Value.ToLocalTime().ToString("d MMM yyyy HH:mm", CultureInfo.GetCultureInfo("en-GB")) : "unknown date";
            string scope = string.IsNullOrEmpty(ScopeBox) ? "whole model" : ScopeBox;
            return (Label ?? "Slot " + Slot) + " (" + when + ", " + scope + ")";
        }
    }

    /// <summary>data/baselines_index.json: up to 3 slots and the one the viewer uses by default.</summary>
    [DataContract]
    internal sealed class BaselineIndex
    {
        [DataMember(Name = "max_slots", Order = 1)] public int MaxSlots = BaselineStore.MaxSlots;
        [DataMember(Name = "active_slot", Order = 2)] public int ActiveSlot;   // 0 = none
        [DataMember(Name = "slots", Order = 3)] public List<BaselineSlot> Slots = new List<BaselineSlot>();

        public BaselineSlot Find(int slot) => Slots.FirstOrDefault(s => s.Slot == slot);
    }
}
