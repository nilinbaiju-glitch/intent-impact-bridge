using System;
using System.Reflection;
using Autodesk.Revit.UI;
using IntentImpactBridge.Commands;
using IntentImpactBridge.Core;
using IntentImpactBridge.Tracking;
using IntentImpactBridge.UI;

namespace IntentImpactBridge
{
    /// <summary>Entry point: adds the ribbon panel and tidies up when Revit closes.</summary>
    public class App : IExternalApplication
    {
        public const string Title = "Intent Impact Bridge";
        const string TabName = "Intent Impact";

        public Result OnStartup(UIControlledApplication app)
        {
            try
            {
                try { app.CreateRibbonTab(TabName); }
                catch (Autodesk.Revit.Exceptions.ArgumentException) { /* tab already exists */ }
                RibbonPanel panel = app.CreateRibbonPanel(TabName, "Tracking");
                PushButton launch = AddButton(panel, "IIB_Launch", "Launch\nand track", typeof(LaunchCommand), "launch",
                    "Export the model, start the local server if needed, open the viewer and track changes.");
                AddButton(panel, "IIB_Baseline", "Save\nbaseline", typeof(SaveBaselineCommand), "baseline",
                    "Save the current model into one of 3 baseline slots.");
                PushButton stop = AddButton(panel, "IIB_Stop", "Stop\ntracking", typeof(StopTrackingCommand), "stop",
                    "Pause tracking. Saved baselines are not changed.");
                panel.AddSeparator();
                AddButton(panel, "IIB_Scope", "Scope\nbox", typeof(ScopeBoxCommand), "scope",
                    "Limit exports to one scope box, or export the whole model. Remembered for each project.");
                RibbonState.Register(launch, stop);
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                TaskDialog.Show(Title, "The ribbon panel could not be created.\n" + ex.Message);
                return Result.Failed;
            }
        }

        public Result OnShutdown(UIControlledApplication app)
        {
            Tracker.Shutdown();
            ServerLauncher.StopOwnedServer();
            return Result.Succeeded;
        }

        static PushButton AddButton(RibbonPanel panel, string name, string text, Type command, string icon, string tip)
        {
            string path = Assembly.GetExecutingAssembly().Location;
            var data = new PushButtonData(name, text, path, command.FullName)
            {
                ToolTip = tip,
                Image = RibbonIcons.Load(icon, 16),
                LargeImage = RibbonIcons.Load(icon, 32),
            };
            return panel.AddItem(data) as PushButton;
        }
    }
}
