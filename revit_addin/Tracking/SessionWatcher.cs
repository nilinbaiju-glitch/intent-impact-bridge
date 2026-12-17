using System;
using System.Net.Http;
using System.Runtime.Serialization;
using System.Threading;
using System.Threading.Tasks;
using IntentImpactBridge.Core;

namespace IntentImpactBridge.Tracking
{
    /// <summary>
    /// Polls GET /api/session on a background thread to learn whether the viewer is still open.
    /// Never touches the Revit API.
    /// </summary>
    internal sealed class SessionWatcher
    {
        const int StartGraceSeconds = 90;   // stop if no viewer connects within this time
        const int OfflineLimit = 2;         // failed polls in a row before the server counts as gone
        static readonly HttpClient Http = new HttpClient { Timeout = TimeSpan.FromSeconds(2) };

        // client=revit tells the server tracking is running, which drives the viewer's tracking badge.
        readonly string _url = BridgeSettings.ViewerUrl + "/api/session?client=revit";
        readonly DateTime _startedUtc = DateTime.UtcNow;
        volatile string _state = "waiting";
        volatile string _reason;
        volatile bool _seenActive;
        int _offline;
        int _busy;

        /// <summary>Start one request unless the previous one is still running.</summary>
        public void Poll()
        {
            if (Interlocked.Exchange(ref _busy, 1) == 1) return;
            Task.Run(async () =>
            {
                try
                {
                    SessionStatus s = JsonFile.TryParse<SessionStatus>(await Http.GetStringAsync(_url).ConfigureAwait(false));
                    _offline = 0;
                    _reason = s?.Reason;
                    _state = s?.State ?? "unknown";
                    if (_state == "active") _seenActive = true;
                }
                catch (Exception)
                {
                    if (++_offline >= OfflineLimit) _state = "offline";
                }
                finally
                {
                    Interlocked.Exchange(ref _busy, 0);
                }
            });
        }

        /// <summary>Why tracking should stop, or null to carry on.</summary>
        public string StopReason()
        {
            if (_seenActive)
            {
                if (_state == "stopped") return string.IsNullOrWhiteSpace(_reason) ? "the viewer was closed" : _reason;
                if (_state == "offline") return "the local server stopped responding";
                return null;
            }
            if ((DateTime.UtcNow - _startedUtc).TotalSeconds > StartGraceSeconds)
                return "the viewer did not connect within " + StartGraceSeconds + " seconds";
            return null;
        }

        [DataContract]
        sealed class SessionStatus
        {
            [DataMember(Name = "state")] public string State = null;     // set by the serialiser
            [DataMember(Name = "reason")] public string Reason = null;
        }
    }
}
