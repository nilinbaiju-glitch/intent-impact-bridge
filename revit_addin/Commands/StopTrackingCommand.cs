using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using IntentImpactBridge.Tracking;

namespace IntentImpactBridge.Commands
{
    /// <summary>
    /// Pause tracking without a popup: the button greys out and the viewer badge shows Paused.
    /// Baseline files and latest_state.json are left as they are.
    /// </summary>
    [Transaction(TransactionMode.ReadOnly)]
    public class StopTrackingCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData data, ref string message, ElementSet elements)
        {
            if (!Tracker.IsTracking) return Result.Cancelled;
            Tracker.Stop("stopped from the ribbon");
            return Result.Succeeded;
        }
    }
}
