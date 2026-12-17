using System.Collections.Generic;
using System.Runtime.Serialization;

namespace IntentImpactBridge.Export
{
    // JSON shapes read by scorer.py and the viewer. Keys match the Dynamo exporter's output.

    [DataContract]
    internal sealed class StateFile
    {
        [DataMember(Name = "metadata", Order = 1)] public StateMetadata Metadata;
        [DataMember(Name = "coverage", Order = 2)] public Coverage Coverage;
        [DataMember(Name = "elements", Order = 3)] public List<ElementRecord> Elements;
    }

    /// <summary>What the export covers and leaves out. A null scope_box_name means the whole model.</summary>
    [DataContract]
    internal sealed class Coverage
    {
        [DataMember(Name = "scope_box_name", Order = 1)] public string ScopeBoxName;
        [DataMember(Name = "exported_count", Order = 2)] public int ExportedCount;
        [DataMember(Name = "element_cap", Order = 3)] public int ElementCap;
        [DataMember(Name = "truncated", Order = 4)] public bool Truncated;
        [DataMember(Name = "excluded_links", Order = 5)] public List<string> ExcludedLinks;
        [DataMember(Name = "excluded_link_count", Order = 6)] public int ExcludedLinkCount;
        [DataMember(Name = "skipped_elements_count", Order = 7)] public int SkippedElementsCount;
        [DataMember(Name = "included_categories", Order = 8)] public List<string> IncludedCategories;
        [DataMember(Name = "phases_detected", Order = 9)] public List<string> PhasesDetected;
    }

    [DataContract]
    internal sealed class MaterialQuantity
    {
        [DataMember(Name = "material_name", Order = 1)] public string MaterialName;
        [DataMember(Name = "volume_m3", Order = 2)] public double? VolumeM3;
        [DataMember(Name = "area_m2", Order = 3)] public double? AreaM2;
    }

    [DataContract]
    internal sealed class RoomInfo
    {
        [DataMember(Name = "number", Order = 1)] public string Number;
        [DataMember(Name = "name", Order = 2)] public string Name;
        [DataMember(Name = "area_m2", Order = 3)] public double AreaM2;
        [DataMember(Name = "boundary_ids", Order = 4)] public List<string> BoundaryIds;
        [DataMember(Name = "boundary_outside_export_count", Order = 5)] public int BoundaryOutsideExportCount;
        [DataMember(Name = "boundary_read", Order = 6)] public bool BoundaryRead;
    }

    [DataContract]
    internal sealed class StateMetadata
    {
        [DataMember(Name = "project_name", Order = 1)] public string ProjectName;
        [DataMember(Name = "source", Order = 2)] public string Source;
        [DataMember(Name = "scope_box", Order = 3)] public string ScopeBox;
        [DataMember(Name = "truncated", Order = 4)] public bool Truncated;
        [DataMember(Name = "max_elements", Order = 5)] public int MaxElements;
        [DataMember(Name = "timestamp", Order = 6)] public string Timestamp;
        [DataMember(Name = "element_count", Order = 7)] public int ElementCount;
        [DataMember(Name = "skipped_count", Order = 8)] public int SkippedCount;
        [DataMember(Name = "meshed_count", Order = 9)] public int MeshedCount;
        [DataMember(Name = "exporter", Order = 10)] public string Exporter = "revit_addin";
        [DataMember(Name = "label", Order = 11, EmitDefaultValue = false)] public string Label;
        [DataMember(Name = "slot", Order = 12, EmitDefaultValue = false)] public int? Slot;
    }

    [DataContract]
    internal sealed class ElementRecord
    {
        [DataMember(Name = "id", Order = 1)] public string Id;
        [DataMember(Name = "category", Order = 2)] public string Category;
        [DataMember(Name = "name", Order = 3)] public string Name;
        [DataMember(Name = "type_name", Order = 4)] public string TypeName;
        [DataMember(Name = "intent_role", Order = 5, EmitDefaultValue = false)] public string IntentRole;
        [DataMember(Name = "zone", Order = 6)] public string Zone;
        [DataMember(Name = "bounds_min", Order = 7)] public double[] BoundsMin;
        [DataMember(Name = "bounds_max", Order = 8)] public double[] BoundsMax;
        [DataMember(Name = "intent_weight", Order = 9)] public double IntentWeight;
        [DataMember(Name = "carbon_kg", Order = 10, EmitDefaultValue = false)] public double? CarbonKg;
        [DataMember(Name = "carbon_kg_per_m2", Order = 11, EmitDefaultValue = false)] public double? CarbonPerM2;
        [DataMember(Name = "carbon_kg_per_m3", Order = 12, EmitDefaultValue = false)] public double? CarbonPerM3;
        [DataMember(Name = "area_m2", Order = 13, EmitDefaultValue = false)] public double? AreaM2;
        [DataMember(Name = "volume_m3", Order = 14, EmitDefaultValue = false)] public double? VolumeM3;
        [DataMember(Name = "vertices", Order = 15, EmitDefaultValue = false)] public List<double[]> Vertices;
        [DataMember(Name = "faces", Order = 16, EmitDefaultValue = false)] public List<int[]> Faces;
        [DataMember(Name = "host_id", Order = 17, EmitDefaultValue = false)] public string HostId;
        [DataMember(Name = "opening_count", Order = 18, EmitDefaultValue = false)] public int? OpeningCount;
        [DataMember(Name = "opening_ids", Order = 19, EmitDefaultValue = false)] public List<string> OpeningIds;
        [DataMember(Name = "connected_ids", Order = 20)] public List<string> ConnectedIds;
        [DataMember(Name = "quantity_source", Order = 21, EmitDefaultValue = false)] public string QuantitySource;
        [DataMember(Name = "materials", Order = 22, EmitDefaultValue = false)] public List<MaterialQuantity> Materials;
        [DataMember(Name = "phase_created", Order = 23, EmitDefaultValue = false)] public string PhaseCreated;
        [DataMember(Name = "phase_demolished", Order = 24, EmitDefaultValue = false)] public string PhaseDemolished;
        [DataMember(Name = "door_width_m", Order = 25, EmitDefaultValue = false)] public double? DoorWidthM;
        [DataMember(Name = "door_clear_width_m", Order = 26, EmitDefaultValue = false)] public double? DoorClearWidthM;
        [DataMember(Name = "door_height_m", Order = 27, EmitDefaultValue = false)] public double? DoorHeightM;
        [DataMember(Name = "room", Order = 28, EmitDefaultValue = false)] public RoomInfo Room;
        [DataMember(Name = "family_name", Order = 29, EmitDefaultValue = false)] public string FamilyName;

        /// <summary>Ids of linked elements, gathered before connected_ids is written.</summary>
        [IgnoreDataMember] public HashSet<string> Links = new HashSet<string>();
    }
}
