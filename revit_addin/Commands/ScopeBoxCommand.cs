using System.Collections.Generic;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using IntentImpactBridge.Core;
using IntentImpactBridge.Export;
using IntentImpactBridge.Tracking;
using IntentImpactBridge.UI;

namespace IntentImpactBridge.Commands
{
    /// <summary>Choose a scope box for exports and baselines, or the whole model. Remembered for each project.</summary>
    [Transaction(TransactionMode.ReadOnly)]
    public class ScopeBoxCommand : IExternalCommand
    {
        const string WholeModel = "(Whole model, capped at 1,500 elements)";

        public Result Execute(ExternalCommandData data, ref string message, ElementSet elements)
        {
            if (!CommandHelper.TryStart(data, out Document doc, out string root, out string problem))
                return CommandHelper.Fail(problem);

            var choices = new List<string> { WholeModel };
            choices.AddRange(ElementCollector.ScopeBoxNames(doc));
            string current = ScopeMemory.Get(root, doc);
            int selected = current == null ? 0 : System.Math.Max(0, choices.IndexOf(current));
            string note = choices.Count == 1
                ? "This model has no scope boxes."
                : "Exports and baselines use this scope. The choice is remembered for this project.";

            PromptResult pick = PromptForm.Ask(data.Application.MainWindowHandle, "Scope box", note, "Scope", choices, selected);
            if (pick == null) return Result.Cancelled;

            string chosen = pick.Index == 0 ? null : choices[pick.Index];
            if (!ScopeMemory.Set(root, doc, chosen))
                TaskDialog.Show(App.Title, "The scope box is set for this session, but it could not be saved to "
                    + "data\\addin_settings.json, so it will not be remembered next time.");
            Tracker.MarkDirty();   // re-export with the new scope if tracking is on
            return Result.Succeeded;
        }
    }
}
