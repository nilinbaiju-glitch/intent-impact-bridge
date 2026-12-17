using System;
using System.Diagnostics;
using System.IO;
using System.Net.Http;
using System.Runtime.Serialization;
using System.Threading.Tasks;

namespace IntentImpactBridge.Core
{
    internal enum PortState { Free, Ours, StaleServer, OtherProgram }

    /// <summary>What is on port 8000, and the process behind it.</summary>
    internal sealed class PortReport
    {
        public PortState State;
        public int Pid;
        public string ProcessName;

        public string Describe() =>
            (string.IsNullOrEmpty(ProcessName) ? "an unknown program" : ProcessName + ".exe") + (Pid > 0 ? " (PID " + Pid + ")" : "");
    }

    /// <summary>
    /// Tells this project's current server.py apart from an older copy, a copy from another folder,
    /// or an unrelated program. Uses GET /api/info, which only the current server.py answers.
    /// </summary>
    internal static class ServerProbe
    {
        public static PortReport Check(string root)
        {
            if (!ServerLauncher.IsListening()) return new PortReport { State = PortState.Free };
            ServerInfo info = GetInfo();
            if (info != null && info.App == "intent-impact-bridge" && SamePath(info.Root, root))
                return new PortReport { State = PortState.Ours, Pid = info.Pid, ProcessName = "python" };

            int pid = info != null && info.Pid > 0 ? info.Pid : PortOwner.Find(BridgeSettings.Port);
            string name = ProcessName(pid);
            bool python = name != null && (name.StartsWith("python", StringComparison.OrdinalIgnoreCase)
                || name.Equals("py", StringComparison.OrdinalIgnoreCase));
            return new PortReport { State = python ? PortState.StaleServer : PortState.OtherProgram, Pid = pid, ProcessName = name };
        }

        /// <summary>Close a stale server the user agreed to close, then wait up to 3 seconds for the port.</summary>
        public static bool CloseStale(PortReport report, out string problem)
        {
            problem = null;
            try
            {
                using (Process p = Process.GetProcessById(report.Pid))
                {
                    p.Kill();
                    p.WaitForExit(3000);
                }
            }
            catch (Exception ex)
            {
                problem = "Could not close " + report.Describe() + ": " + ex.Message;
                return false;
            }
            for (int waited = 0; waited < 3000; waited += 200)
            {
                if (!ServerLauncher.IsListening()) return true;
                System.Threading.Thread.Sleep(200);
            }
            problem = "Port 8000 is still in use after closing " + report.Describe() + ".";
            return false;
        }

        static ServerInfo GetInfo()
        {
            try
            {
                using (var http = new HttpClient { Timeout = TimeSpan.FromSeconds(2) })
                {
                    Task<string> call = Task.Run(() => http.GetStringAsync(BridgeSettings.ViewerUrl + "/api/info"));
                    return call.Wait(2500) ? JsonFile.TryParse<ServerInfo>(call.Result) : null;
                }
            }
            catch (Exception) { return null; }   // 404 from an older server.py, or not HTTP at all
        }

        static string ProcessName(int pid)
        {
            if (pid <= 0) return null;
            try { using (Process p = Process.GetProcessById(pid)) return p.ProcessName; }
            catch (Exception) { return null; }
        }

        static bool SamePath(string a, string b)
        {
            try
            {
                return !string.IsNullOrEmpty(a) && string.Equals(Path.GetFullPath(a).TrimEnd('\\', '/'),
                    Path.GetFullPath(b).TrimEnd('\\', '/'), StringComparison.OrdinalIgnoreCase);
            }
            catch (Exception) { return false; }
        }

        [DataContract]
        sealed class ServerInfo
        {
            [DataMember(Name = "app")] public string App = null;
            [DataMember(Name = "root")] public string Root = null;
            [DataMember(Name = "pid")] public int Pid = 0;
        }
    }
}
