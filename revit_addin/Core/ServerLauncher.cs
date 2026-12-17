using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Net.Sockets;
using System.Threading;

namespace IntentImpactBridge.Core
{
    /// <summary>Starts server.py when port 8000 is free and opens the viewer in the default browser.</summary>
    internal static class ServerLauncher
    {
        const int StartWaitMs = 5000;
        static Process _owned;   // only a server this add-in started is stopped on shutdown

        public static bool IsListening(int timeoutMs = 300)
        {
            try
            {
                using (var client = new TcpClient())
                {
                    var connect = client.ConnectAsync("127.0.0.1", BridgeSettings.Port);
                    return connect.Wait(timeoutMs) && client.Connected;
                }
            }
            catch (Exception) { return false; }  // refused or timed out
        }

        /// <summary>Make sure something is listening on port 8000. Blocks for at most about 5 seconds per attempt.</summary>
        public static bool EnsureRunning(string root, out string message)
        {
            message = null;
            if (IsListening()) return true;
            foreach (string[] cmd in Candidates())
            {
                try
                {
                    var info = new ProcessStartInfo(cmd[0], cmd[1] + "server.py")
                    { WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true };
                    _owned = Process.Start(info);
                }
                catch (Win32Exception) { continue; }  // not on PATH
                for (int waited = 0; waited < StartWaitMs; waited += 200)
                {
                    if (IsListening()) return true;
                    if (_owned == null || _owned.HasExited) break;
                    Thread.Sleep(200);
                }
                if (_owned != null && !_owned.HasExited)
                {
                    message = "server.py started but port 8000 did not open within 5 seconds.";
                    return false;
                }
                _owned = null;   // exited at once, for example the Microsoft Store python alias
            }
            message = "Could not start server.py. Install Python 3.9 or later, or set the IIB_PYTHON "
                + "environment variable to the full path of python.exe, then try again.";
            return false;
        }

        public static bool OpenViewer(out string message)
        {
            message = null;
            try
            {
                Process.Start(new ProcessStartInfo(BridgeSettings.ViewerUrl) { UseShellExecute = true });
                return true;
            }
            catch (Exception ex)
            {
                message = "The browser could not be opened (" + ex.Message + "). Open " + BridgeSettings.ViewerUrl + " by hand.";
                return false;
            }
        }

        public static void StopOwnedServer()
        {
            try
            {
                if (_owned != null && !_owned.HasExited) _owned.Kill();
            }
            catch (Exception) { /* already gone */ }
            _owned = null;
        }

        static string[][] Candidates()
        {
            string custom = Environment.GetEnvironmentVariable("IIB_PYTHON");
            return string.IsNullOrWhiteSpace(custom)
                ? new[] { new[] { "python", "" }, new[] { "py", "-3 " } }
                : new[] { new[] { custom.Trim('"'), "" } };
        }
    }
}
