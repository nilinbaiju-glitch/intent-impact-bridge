using System;
using System.IO;
using System.Reflection;

namespace IntentImpactBridge.Core
{
    /// <summary>Shared limits and paths. The scope box for each project is kept by ScopeMemory.</summary>
    internal static class BridgeSettings
    {
        public const int MaxElements = 1500;   // export cap; the scorer and viewer accept up to 2,000
        public const int Port = 8000;
        public const string ViewerUrl = "http://127.0.0.1:8000";
        public const string LatestFile = "latest_state.json";

        public static string ScopeLabel(string scopeBox) =>
            string.IsNullOrWhiteSpace(scopeBox) ? "whole model" : "scope box " + scopeBox;

        public static string DataDir(string root) => Path.Combine(root, "data");

        /// <summary>
        /// Find the folder holding server.py and scorer.py: the IIB_ROOT environment variable first,
        /// then the folders above the add-in DLL. Returns null and an error message if neither works.
        /// </summary>
        public static string FindRoot(out string error)
        {
            error = null;
            string env = Environment.GetEnvironmentVariable("IIB_ROOT");
            if (!string.IsNullOrWhiteSpace(env))
            {
                if (IsRoot(env)) return Path.GetFullPath(env);
                error = "IIB_ROOT is set to '" + env + "', but server.py and scorer.py are not in that folder.";
                return null;
            }
            DirectoryInfo dir = new FileInfo(Assembly.GetExecutingAssembly().Location).Directory;
            for (int i = 0; i < 8 && dir != null; i++, dir = dir.Parent)
            {
                if (IsRoot(dir.FullName)) return dir.FullName;
            }
            error = "Could not find server.py in any folder above the add-in. Set the IIB_ROOT environment "
                + "variable to the intent-impact-bridge folder, then restart Revit.";
            return null;
        }

        static bool IsRoot(string dir) =>
            File.Exists(Path.Combine(dir, "server.py")) && File.Exists(Path.Combine(dir, "scorer.py"));
    }
}
