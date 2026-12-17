using System;
using Autodesk.Revit.UI;

namespace IntentImpactBridge.UI
{
    /// <summary>
    /// Shows whether tracking is on without a popup: Stop tracking is only enabled while tracking runs.
    /// Call on Revit's thread.
    /// </summary>
    internal static class RibbonState
    {
        static PushButton _launch, _stop;

        public static void Register(PushButton launch, PushButton stop)
        {
            _launch = launch;
            _stop = stop;
            Update(false);
        }

        public static void Update(bool tracking, string lastStopReason = null)
        {
            try
            {
                if (_stop != null) _stop.Enabled = tracking;
                if (_launch != null)
                {
                    string idle = "Export the model, start the local server if needed, open the viewer and track changes.";
                    if (!string.IsNullOrEmpty(lastStopReason)) idle = "Tracking paused: " + lastStopReason + ".\n" + idle;
                    _launch.ToolTip = tracking ? "Tracking is on. Click to open the viewer again and export now." : idle;
                }
            }
            catch (Exception) { /* the ribbon is gone while Revit closes */ }
        }
    }
}
