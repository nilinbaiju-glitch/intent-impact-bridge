using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;

namespace IntentImpactBridge.Export
{
    /// <summary>
    /// Compact oriented box for a door, built from its location point, hand and facing directions and its
    /// width and height. The family bounding box is not used because it includes swing arcs and frames.
    /// </summary>
    internal static class DoorBox
    {
        const double FallbackWidthM = 0.9, FallbackHeightM = 2.1, FallbackDepthM = 0.2;

        public static bool TryApply(FamilyInstance door, ElementRecord rec)
        {
            XYZ pt = (door.Location as LocationPoint)?.Point;
            XYZ hand = door.HandOrientation, face = door.FacingOrientation;
            if (pt == null || hand == null || face == null) return false;

            Element[] sources = { door, door.Symbol };
            double? w = ParamReader.Feet(sources, BuiltInParameter.DOOR_WIDTH, BuiltInParameter.FAMILY_WIDTH_PARAM);
            double? h = ParamReader.Feet(sources, BuiltInParameter.DOOR_HEIGHT, BuiltInParameter.FAMILY_HEIGHT_PARAM);
            double? d = (door.Host as Wall)?.Width;
            double wm = w.HasValue ? w.Value * ParamReader.Ft : FallbackWidthM;
            double hm = h.HasValue ? h.Value * ParamReader.Ft : FallbackHeightM;
            double dm = d.HasValue && d.Value > 0 ? d.Value * ParamReader.Ft : FallbackDepthM;

            double ox = pt.X * ParamReader.Ft, oy = pt.Y * ParamReader.Ft, oz = pt.Z * ParamReader.Ft;
            var verts = new List<double[]>(8);
            foreach (double z in new[] { oz, oz + hm })
            {
                foreach (var (s, t) in new[] { (-1, -1), (1, -1), (1, 1), (-1, 1) })
                {
                    verts.Add(new[]
                    {
                        R(ox + hand.X * s * wm / 2 + face.X * t * dm / 2),
                        R(oy + hand.Y * s * wm / 2 + face.Y * t * dm / 2),
                        R(z),
                    });
                }
            }
            rec.Vertices = verts;
            rec.Faces = BoxFaces();
            rec.BoundsMin = new double[3];
            rec.BoundsMax = new double[3];
            for (int k = 0; k < 3; k++)
            {
                rec.BoundsMin[k] = double.MaxValue;
                rec.BoundsMax[k] = double.MinValue;
                foreach (double[] v in verts)
                {
                    rec.BoundsMin[k] = Math.Min(rec.BoundsMin[k], v[k]);
                    rec.BoundsMax[k] = Math.Max(rec.BoundsMax[k], v[k]);
                }
            }
            rec.AreaM2 = Math.Round(wm * hm, 3);   // opening area
            return true;
        }

        static double R(double v) => Math.Round(v, 4);

        /// <summary>Faces for 8 corners: bottom 0 to 3, top 4 to 7.</summary>
        static List<int[]> BoxFaces()
        {
            var faces = new List<int[]> { new[] { 0, 2, 1 }, new[] { 0, 3, 2 }, new[] { 4, 5, 6 }, new[] { 4, 6, 7 } };
            for (int i = 0; i < 4; i++)
            {
                int j = (i + 1) % 4;
                faces.Add(new[] { i, j, j + 4 });
                faces.Add(new[] { i, j + 4, i + 4 });
            }
            return faces;
        }
    }
}
