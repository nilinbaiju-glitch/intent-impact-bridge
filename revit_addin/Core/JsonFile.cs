using System;
using System.IO;
using System.Runtime.Serialization.Json;
using System.Text;
using System.Threading;

namespace IntentImpactBridge.Core
{
    /// <summary>JSON read and write with no extra packages. Writes are atomic so the server never reads half a file.</summary>
    internal static class JsonFile
    {
        const long MaxReadBytes = 1024 * 1024;   // only small files (index, session status) are read back
        const int Attempts = 5;

        public static void Write<T>(string path, T value)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            // A unique temp name, so another writer (such as the Dynamo exporter) cannot collide with this one.
            string tmp = path + "." + Guid.NewGuid().ToString("N").Substring(0, 8) + ".tmp";
            try
            {
                using (FileStream stream = File.Create(tmp))
                {
                    new DataContractJsonSerializer(typeof(T)).WriteObject(stream, value);  // UTF-8, no BOM
                }
                for (int attempt = 1; ; attempt++)
                {
                    try
                    {
                        if (File.Exists(path)) File.Replace(tmp, path, null);
                        else File.Move(tmp, path);
                        return;
                    }
                    catch (IOException) when (attempt < Attempts) { Thread.Sleep(200); }          // server is reading it
                    catch (UnauthorizedAccessException) when (attempt < Attempts) { Thread.Sleep(200); }
                }
            }
            finally
            {
                try { if (File.Exists(tmp)) File.Delete(tmp); } catch (Exception) { /* leave it */ }
            }
        }

        /// <summary>Read a small JSON file. Returns null if it is missing, too large or not valid.</summary>
        public static T TryRead<T>(string path) where T : class
        {
            try
            {
                var info = new FileInfo(path);
                if (!info.Exists || info.Length > MaxReadBytes) return null;
                using (FileStream stream = info.OpenRead())
                {
                    return new DataContractJsonSerializer(typeof(T)).ReadObject(stream) as T;
                }
            }
            catch (Exception) { return null; }
        }

        /// <summary>Parse a small JSON string. Returns null if it is not valid.</summary>
        public static T TryParse<T>(string text) where T : class
        {
            if (string.IsNullOrEmpty(text) || text.Length > MaxReadBytes) return null;
            try
            {
                using (var stream = new MemoryStream(Encoding.UTF8.GetBytes(text)))
                {
                    return new DataContractJsonSerializer(typeof(T)).ReadObject(stream) as T;
                }
            }
            catch (Exception) { return null; }
        }
    }
}
