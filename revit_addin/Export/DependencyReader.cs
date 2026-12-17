using System;
using System.Collections.Generic;
using System.Linq;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Architecture;

namespace IntentImpactBridge.Export
{
    /// <summary>
    /// Model dependencies used by the rule checks: phases, door sizes and room boundaries. Read-only.
    /// Any value Revit cannot give is left out rather than guessed.
    /// </summary>
    internal static class DependencyReader
    {
        // Revit has no built-in clear width, so these common shared parameter names are tried in order.
        static readonly string[] ClearWidthParams =
            { "Clear Width", "Clear Opening Width", "Clear_Width", "ClearWidth", "IIB_Clear_Width" };
        const int MaxBoundarySegments = 1000;   // per room

        public static void Phases(Document doc, Element el, ElementRecord rec)
        {
            try
            {
                if (el is Room)
                {
                    // Rooms belong to one phase, held in a parameter rather than CreatedPhaseId.
                    rec.PhaseCreated = PhaseName(doc, el.get_Parameter(BuiltInParameter.ROOM_PHASE)?.AsElementId());
                    return;
                }
                if (!el.HasPhases()) return;
                rec.PhaseCreated = PhaseName(doc, el.CreatedPhaseId);
                rec.PhaseDemolished = PhaseName(doc, el.DemolishedPhaseId);
            }
            catch (Exception) { /* phases not available for this element */ }
        }

        /// <summary>Door leaf width and height from the built-in parameters, plus clear width if the family has one.</summary>
        public static void Door(FamilyInstance door, ElementRecord rec)
        {
            Element type = door.Symbol;
            Element[] sources = { door, type };
            rec.DoorWidthM = Metres(ParamReader.Feet(sources, BuiltInParameter.DOOR_WIDTH, BuiltInParameter.FAMILY_WIDTH_PARAM));
            rec.DoorHeightM = Metres(ParamReader.Feet(sources, BuiltInParameter.DOOR_HEIGHT, BuiltInParameter.FAMILY_HEIGHT_PARAM));
            rec.DoorClearWidthM = Metres(NamedLength(door) ?? NamedLength(type));
        }

        /// <summary>Room number, name, area and the exported elements that bound it.</summary>
        public static RoomInfo ReadRoom(Room room, Dictionary<long, string> uidOf)
        {
            var info = new RoomInfo
            {
                Number = room.Number,
                Name = room.get_Parameter(BuiltInParameter.ROOM_NAME)?.AsString(),
                AreaM2 = room.Area > 0 ? Math.Round(UnitUtils.ConvertFromInternalUnits(room.Area, UnitTypeId.SquareMeters), 3) : 0,
                BoundaryIds = new List<string>(),
            };
            var seen = new HashSet<long>();
            int outside = 0, segments = 0;
            try
            {
                var opts = new SpatialElementBoundaryOptions
                {
                    SpatialElementBoundaryLocation = SpatialElementBoundaryLocation.Finish,
                };
                IList<IList<BoundarySegment>> loops = room.GetBoundarySegments(opts);
                foreach (BoundarySegment seg in (loops ?? new List<IList<BoundarySegment>>()).SelectMany(l => l))
                {
                    if (++segments > MaxBoundarySegments) break;
                    ElementId id = seg.ElementId;
                    if (id == null || id == ElementId.InvalidElementId || !seen.Add(id.Value)) continue;
                    if (uidOf.TryGetValue(id.Value, out string uid)) info.BoundaryIds.Add(uid);
                    else outside++;   // room separation lines, linked walls or elements outside the scope box
                }
                info.BoundaryRead = true;
            }
            catch (Exception) { info.BoundaryRead = false; }
            info.BoundaryIds.Sort(StringComparer.Ordinal);
            info.BoundaryOutsideExportCount = outside;
            return info;
        }

        static string PhaseName(Document doc, ElementId id)
        {
            if (id == null || id == ElementId.InvalidElementId) return null;
            return doc.GetElement(id)?.Name;
        }

        static double? Metres(double? feet) =>
            feet.HasValue ? Math.Round(UnitUtils.ConvertFromInternalUnits(feet.Value, UnitTypeId.Meters), 3) : (double?)null;

        /// <summary>First positive length parameter with one of the clear width names, in feet.</summary>
        static double? NamedLength(Element el)
        {
            if (el == null) return null;
            foreach (string name in ClearWidthParams)
            {
                try
                {
                    Parameter p = el.LookupParameter(name);
                    if (p == null || !p.HasValue || p.StorageType != StorageType.Double) continue;
                    if (p.Definition.GetDataType() != SpecTypeId.Length) continue;
                    double v = p.AsDouble();
                    if (v > 0 && !double.IsInfinity(v)) return v;
                }
                catch (Exception) { /* try the next name */ }
            }
            return null;
        }
    }
}
