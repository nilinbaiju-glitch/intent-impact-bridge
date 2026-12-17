using System;
using System.Globalization;
using System.Linq;
using Autodesk.Revit.DB;

namespace IntentImpactBridge.Export
{
    /// <summary>Read-only parameter helpers. Revit stores lengths in feet; these return metres.</summary>
    internal static class ParamReader
    {
        public const double Ft = 0.3048;   // metres per internal foot
        static readonly string[] Roles = { "primary", "secondary", "opening", "space" };
        static readonly string[] RoleParams = { "Intent_Role", "IIB_Intent_Role" };

        public static double M(double feet) => Math.Round(feet * Ft, 4);

        public static double[] Point(XYZ p) => new[] { M(p.X), M(p.Y), M(p.Z) };

        /// <summary>First finite number found in the named parameters, or null.</summary>
        public static double? Number(Element el, string[] names)
        {
            if (el == null) return null;
            foreach (string name in names)
            {
                Parameter p = el.LookupParameter(name);
                if (p == null || !p.HasValue) continue;
                double v;
                if (p.StorageType == StorageType.Double) v = p.AsDouble();
                else if (p.StorageType == StorageType.Integer) v = p.AsInteger();
                else if (!double.TryParse(p.AsString() ?? p.AsValueString(), NumberStyles.Float,
                    CultureInfo.InvariantCulture, out v)) continue;
                if (!double.IsNaN(v) && !double.IsInfinity(v)) return v;
            }
            return null;
        }

        /// <summary>Instance value first, then type value.</summary>
        public static double? NumberAny(Element el, Element type, string[] names) => Number(el, names) ?? Number(type, names);

        public static string Text(Element el, string[] names)
        {
            if (el == null) return null;
            foreach (string name in names)
            {
                Parameter p = el.LookupParameter(name);
                string v = p != null && p.HasValue ? p.AsString() ?? p.AsValueString() : null;
                if (!string.IsNullOrWhiteSpace(v)) return v;
            }
            return null;
        }

        /// <summary>Computed area (power 2) or volume (power 3) in metric units, or null.</summary>
        public static double? Quantity(Element el, BuiltInParameter bip, int power)
        {
            Parameter p = el.get_Parameter(bip);
            if (p == null || !p.HasValue || p.StorageType != StorageType.Double || p.AsDouble() <= 0) return null;
            return Math.Round(p.AsDouble() * Math.Pow(Ft, power), 3);
        }

        /// <summary>First positive length in feet from the given built-in parameters.</summary>
        public static double? Feet(Element[] sources, params BuiltInParameter[] bips)
        {
            foreach (Element src in sources)
            {
                if (src == null) continue;
                foreach (BuiltInParameter bip in bips)
                {
                    Parameter p = src.get_Parameter(bip);
                    if (p != null && p.HasValue && p.StorageType == StorageType.Double && p.AsDouble() > 0) return p.AsDouble();
                }
            }
            return null;
        }

        public static string Name(Element el, string label)
        {
            if (el == null) return null;
            if (label == "Rooms")
            {
                string num = el.get_Parameter(BuiltInParameter.ROOM_NUMBER)?.AsString();
                string name = el.get_Parameter(BuiltInParameter.ROOM_NAME)?.AsString();
                string joined = string.Join(" - ", new[] { num, name }.Where(s => !string.IsNullOrEmpty(s)));
                return joined.Length > 0 ? joined : "Room";
            }
            try { return el.Name; }
            catch (Exception) { return label; }
        }

        /// <summary>Intent role from an Intent_Role parameter, else wall function and structural flag.</summary>
        public static string Role(Element el, Element type, string label)
        {
            foreach (Element src in new[] { el, type })
            {
                string r = (Text(src, RoleParams) ?? "").Trim().ToLowerInvariant();
                if (Array.IndexOf(Roles, r) >= 0) return r;
            }
            if (label != "Walls") return null;   // the scorer falls back on the category
            Parameter fn = type?.get_Parameter(BuiltInParameter.FUNCTION_PARAM);
            Parameter st = el.get_Parameter(BuiltInParameter.WALL_STRUCTURAL_SIGNIFICANT);
            bool exterior = fn != null && fn.HasValue && fn.AsInteger() != 0;   // 0 = Interior
            bool structural = st != null && st.HasValue && st.AsInteger() == 1;
            return exterior || structural ? "primary" : "secondary";
        }
    }
}
