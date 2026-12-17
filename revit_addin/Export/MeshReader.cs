using System;
using System.Collections.Generic;
using Autodesk.Revit.DB;

namespace IntentImpactBridge.Export
{
    /// <summary>
    /// Triangulates the real solids of walls and roofs, so sloped roofs and wall openings keep their shape.
    /// One reader per export: it keeps a vertex budget under the viewer's 200,000 vertex cap.
    /// </summary>
    internal sealed class MeshReader
    {
        const int MaxVertsPerElement = 4000;   // a larger mesh falls back to the bounding box
        readonly Options _opts = new Options { DetailLevel = ViewDetailLevel.Fine, ComputeReferences = false };
        int _budget = 150000;

        public bool TryRead(Element el, out List<double[]> verts, out List<int[]> faces)
        {
            verts = new List<double[]>();
            faces = new List<int[]>();
            var index = new Dictionary<(double, double, double), int>();
            try
            {
                foreach (Solid solid in Solids(el.get_Geometry(_opts)))
                {
                    foreach (Face face in solid.Faces)
                    {
                        Mesh mesh = face.Triangulate();
                        for (int t = 0; mesh != null && t < mesh.NumTriangles; t++)
                        {
                            MeshTriangle tri = mesh.get_Triangle(t);
                            int a = Vertex(tri.get_Vertex(0), index, verts);
                            int b = Vertex(tri.get_Vertex(1), index, verts);
                            int c = Vertex(tri.get_Vertex(2), index, verts);
                            if (a != b && b != c && a != c) faces.Add(new[] { a, b, c });
                            if (verts.Count > MaxVertsPerElement) return false;
                        }
                    }
                }
            }
            catch (Exception) { return false; }   // invalid geometry: use the bounding box
            if (faces.Count == 0 || verts.Count > _budget) return false;
            _budget -= verts.Count;
            return true;
        }

        static int Vertex(XYZ p, Dictionary<(double, double, double), int> index, List<double[]> verts)
        {
            var key = (ParamReader.M(p.X), ParamReader.M(p.Y), ParamReader.M(p.Z));
            if (index.TryGetValue(key, out int i)) return i;
            index[key] = verts.Count;
            verts.Add(new[] { key.Item1, key.Item2, key.Item3 });
            return verts.Count - 1;
        }

        /// <summary>Non-empty solids, including those inside family instances. Also used by MaterialReader.</summary>
        internal static IEnumerable<Solid> Solids(GeometryElement geom)
        {
            if (geom == null) yield break;
            foreach (GeometryObject g in geom)
            {
                if (g is GeometryInstance inst)
                {
                    foreach (Solid inner in Solids(inst.GetInstanceGeometry())) yield return inner;
                }
                else if (g is Solid solid && solid.Faces.Size > 0 && solid.Volume > 1e-9)
                {
                    yield return solid;   // skip empty solids
                }
            }
        }
    }
}
