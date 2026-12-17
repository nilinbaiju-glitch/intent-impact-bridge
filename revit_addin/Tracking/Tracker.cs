using System;
using System.Threading;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Events;
using Autodesk.Revit.UI;
using IntentImpactBridge.Export;
using IntentImpactBridge.UI;
using RevitApp = Autodesk.Revit.ApplicationServices.Application;

namespace IntentImpactBridge.Tracking
{
    /// <summary>
    /// Keeps data/latest_state.json up to date while tracking is on. A background timer only decides when
    /// work is due; all Revit API calls run in the external event handler, on Revit's own thread.
    /// Stopping never touches baseline files.
    /// </summary>
    internal static class Tracker
    {
        const int TickMs = 1000, QuietMs = 1500, PollEveryTicks = 3, MaxFailures = 3;

        static RevitApp _app;
        static Document _doc;
        static string _root;
        static ExternalEvent _event;
        static Timer _timer;
        static volatile SessionWatcher _watcher;
        static volatile bool _dirty;
        static volatile string _pendingStop;
        static long _lastChangeTicks;
        static int _ticks, _failures;

        public static bool IsTracking => _doc != null;

        /// <summary>Start tracking a document. Call from a command (Revit API context).</summary>
        public static void Start(UIApplication uiapp, Document doc, string root)
        {
            Stop(null);
            if (_event == null) _event = ExternalEvent.Create(new TrackerHandler());
            _app = uiapp.Application;
            _doc = doc;
            _root = root;
            _failures = 0;
            _app.DocumentChanged += OnChanged;
            _app.DocumentClosing += OnClosing;
            _watcher = new SessionWatcher();
            _timer = new Timer(OnTick, null, TickMs, TickMs);
            RibbonState.Update(true);
        }

        /// <summary>Stop tracking. Call on Revit's thread. Safe to call when not tracking.</summary>
        public static void Stop(string reason)
        {
            _timer?.Dispose();
            _timer = null;
            _watcher = null;
            if (_app != null)
            {
                try
                {
                    _app.DocumentChanged -= OnChanged;
                    _app.DocumentClosing -= OnClosing;
                }
                catch (Exception) { /* Revit is closing */ }
            }
            bool wasTracking = _doc != null;
            _app = null;
            _doc = null;
            _dirty = false;
            _pendingStop = null;
            if (wasTracking) LastStopReason = reason;
            RibbonState.Update(false, LastStopReason);
        }

        /// <summary>Why tracking last stopped, shown in the Launch tooltip instead of a popup.</summary>
        public static string LastStopReason { get; private set; }

        public static void Shutdown()
        {
            Stop("Revit is closing");
        }

        /// <summary>Ask for a fresh export once the model has been quiet for a moment.</summary>
        public static void MarkDirty()
        {
            if (!IsTracking) return;
            Interlocked.Exchange(ref _lastChangeTicks, DateTime.UtcNow.Ticks);
            _dirty = true;
        }

        static void OnChanged(object sender, DocumentChangedEventArgs e)
        {
            if (_doc != null && e.GetDocument().Equals(_doc)) MarkDirty();
        }

        static void OnClosing(object sender, DocumentClosingEventArgs e)
        {
            if (_doc != null && e.Document.Equals(_doc)) Stop("the model was closed");
        }

        /// <summary>Timer thread. No Revit API calls here.</summary>
        static void OnTick(object state)
        {
            SessionWatcher watcher = _watcher;
            ExternalEvent ev = _event;
            if (watcher == null || ev == null) return;
            if (Interlocked.Increment(ref _ticks) % PollEveryTicks == 0) watcher.Poll();

            string reason = watcher.StopReason();
            if (reason != null)
            {
                _pendingStop = reason;
                ev.Raise();
                return;
            }
            long quietMs = (DateTime.UtcNow.Ticks - Interlocked.Read(ref _lastChangeTicks)) / TimeSpan.TicksPerMillisecond;
            if (_dirty && quietMs >= QuietMs) ev.Raise();
        }

        /// <summary>Revit API context, called through the external event.</summary>
        internal static void RunPending()
        {
            if (!IsTracking) return;
            string reason = _pendingStop;
            if (reason != null)
            {
                Stop(reason);   // routine (viewer closed or idle): no popup; the ribbon and viewer badge show it
                return;
            }
            if (!_dirty) return;
            _dirty = false;
            try
            {
                StateExporter.WriteLatest(_doc, _root);
                _failures = 0;
            }
            catch (Exception ex)
            {
                if (++_failures < MaxFailures) return;   // try again after the next change
                Stop("export failed");
                TaskDialog.Show(App.Title, "Tracking has stopped because the export failed " + MaxFailures
                    + " times in a row.\n" + ex.Message);
            }
        }

        sealed class TrackerHandler : IExternalEventHandler
        {
            public void Execute(UIApplication app) => RunPending();
            public string GetName() => "Intent Impact Bridge tracker";
        }
    }
}
