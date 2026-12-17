using System;
using System.Collections.Generic;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using IntentImpactBridge.Core;
using IntentImpactBridge.Export;
using IntentImpactBridge.Tracking;

namespace IntentImpactBridge.Commands
{
    /// <summary>Export the current state, make sure this project's server.py is on port 8000, open the viewer, track.</summary>
    [Transaction(TransactionMode.ReadOnly)]
    public class LaunchCommand : IExternalCommand
    {
        static readonly HashSet<string> CapNoticeShown = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        public Result Execute(ExternalCommandData data, ref string message, ElementSet elements)
        {
            if (!CommandHelper.TryStart(data, out Document doc, out string root, out string problem))
                return CommandHelper.Fail(problem);

            StateFile state;
            try
            {
                state = StateExporter.WriteLatest(doc, root);
            }
            catch (Exception ex)
            {
                return CommandHelper.Fail("Export failed, so nothing was written.\n" + ex.Message);
            }

            if (!PrepareServer(root, out problem))
                return CommandHelper.Fail(problem + "\nThe model state was still written to data\\latest_state.json.");

            if (!ServerLauncher.OpenViewer(out string browserProblem))
                TaskDialog.Show(App.Title, browserProblem);

            Tracker.Start(data.Application, doc, root);

            // Mention the element cap once per project per session, not on every launch.
            if (state.Metadata.Truncated && CapNoticeShown.Add(doc.PathName + "|" + doc.Title))
            {
                TaskDialog.Show(App.Title, "Tracking is on, but only the first " + BridgeSettings.MaxElements.ToString("N0")
                    + " elements were exported. Use Scope box to limit the export to the area you need.");
            }
            return Result.Succeeded;
        }

        /// <summary>Reuse this project's server, replace a stale one if the user agrees, or start a new one.</summary>
        static bool PrepareServer(string root, out string problem)
        {
            problem = null;
            PortReport port = ServerProbe.Check(root);
            switch (port.State)
            {
                case PortState.Ours:
                    return true;
                case PortState.OtherProgram:
                    problem = "Port 8000 is in use by " + port.Describe() + ", which is not this project's server.py. "
                        + "Close that program, then use Launch and track again.";
                    return false;
                case PortState.StaleServer:
                    if (!ConfirmCloseStale(port))
                    {
                        problem = "Launch cancelled. Port 8000 is still held by " + port.Describe() + ".";
                        return false;
                    }
                    if (!ServerProbe.CloseStale(port, out problem)) return false;
                    break;
            }
            return ServerLauncher.EnsureRunning(root, out problem);
        }

        static bool ConfirmCloseStale(PortReport port)
        {
            var dialog = new TaskDialog(App.Title)
            {
                MainInstruction = "An older server is using port 8000",
                MainContent = port.Describe() + " is listening on port 8000 but is not this project's current server.py. "
                    + "It is probably left over from an earlier session or another copy of the project.\n\n"
                    + "Close it and start a fresh server?",
                CommonButtons = TaskDialogCommonButtons.Yes | TaskDialogCommonButtons.No,
                DefaultButton = TaskDialogResult.Yes,
            };
            return port.Pid > 0 && dialog.Show() == TaskDialogResult.Yes;
        }
    }
}
