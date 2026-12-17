using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using Autodesk.Revit.DB;
using IntentImpactBridge.Export;

namespace IntentImpactBridge.Core
{
    /// <summary>
    /// Remembers the last scope box used for each project in data/addin_settings.json.
    /// If the file cannot be written, the choice still lasts for this Revit session.
    /// </summary>
    internal static class ScopeMemory
    {
        const string FileName = "addin_settings.json";
        const int MaxProjects = 50;
        static readonly Dictionary<string, string> Session = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        /// <summary>The remembered scope box if it still exists in the model, else null (whole model).</summary>
        public static string Get(string root, Document doc)
        {
            string key = Key(doc);
            if (!Session.TryGetValue(key, out string saved))
            {
                saved = Load(root).Entries.FirstOrDefault(e => string.Equals(e.Project, key, StringComparison.OrdinalIgnoreCase))?.ScopeBox;
                Session[key] = saved;
            }
            if (string.IsNullOrWhiteSpace(saved)) return null;
            return ElementCollector.ScopeBoxNames(doc)
                .FirstOrDefault(n => string.Equals(n.Trim(), saved.Trim(), StringComparison.OrdinalIgnoreCase));
        }

        /// <summary>Remember a scope box (null for the whole model). Returns false if the file could not be saved.</summary>
        public static bool Set(string root, Document doc, string scopeBox)
        {
            string key = Key(doc);
            Session[key] = scopeBox;
            AddinSettings settings = Load(root);
            settings.Entries.RemoveAll(e => string.Equals(e.Project, key, StringComparison.OrdinalIgnoreCase));
            settings.Entries.Insert(0, new ScopeEntry { Project = key, ScopeBox = scopeBox ?? "", Used = DateTime.UtcNow.ToString("o") });
            settings.Entries = settings.Entries.Take(MaxProjects).ToList();
            try
            {
                JsonFile.Write(Path.Combine(BridgeSettings.DataDir(root), FileName), settings);
                return true;
            }
            catch (Exception) { return false; }
        }

        static string Key(Document doc) => string.IsNullOrEmpty(doc.PathName) ? doc.Title : doc.PathName;

        static AddinSettings Load(string root)
        {
            AddinSettings s = JsonFile.TryRead<AddinSettings>(Path.Combine(BridgeSettings.DataDir(root), FileName)) ?? new AddinSettings();
            s.Entries = (s.Entries ?? new List<ScopeEntry>()).Where(e => e != null && !string.IsNullOrEmpty(e.Project)).ToList();
            return s;
        }

        [DataContract]
        sealed class AddinSettings
        {
            [DataMember(Name = "scope_boxes")] public List<ScopeEntry> Entries = new List<ScopeEntry>();
        }

        [DataContract]
        sealed class ScopeEntry
        {
            [DataMember(Name = "project", Order = 1)] public string Project;
            [DataMember(Name = "scope_box", Order = 2)] public string ScopeBox;
            [DataMember(Name = "used", Order = 3)] public string Used;
        }
    }
}
