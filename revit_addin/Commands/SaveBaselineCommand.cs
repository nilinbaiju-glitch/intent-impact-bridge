using System;
using System.Collections.Generic;
using System.Globalization;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using IntentImpactBridge.Baselines;
using IntentImpactBridge.Core;
using IntentImpactBridge.UI;

namespace IntentImpactBridge.Commands
{
    /// <summary>Save the current model into one of 3 baseline slots. Other slots are never touched.</summary>
    [Transaction(TransactionMode.ReadOnly)]
    public class SaveBaselineCommand : IExternalCommand
    {
        public Result Execute(ExternalCommandData data, ref string message, ElementSet elements)
        {
            if (!CommandHelper.TryStart(data, out Document doc, out string root, out string problem))
                return CommandHelper.Fail(problem);

            BaselineIndex index = BaselineStore.Load(root);
            var choices = new List<string>();
            for (int n = 1; n <= BaselineStore.MaxSlots; n++)
            {
                BaselineSlot s = index.Find(n);
                choices.Add(s == null ? "Slot " + n + ": empty" : "Slot " + n + ": " + s.Describe());
            }
            string scope = BridgeSettings.ScopeLabel(ScopeMemory.Get(root, doc));
            string note = "Scope: " + scope + ". Up to " + BaselineStore.MaxSlots
                + " baselines are kept. Saving into a used slot replaces only that slot.";
            string label = "Baseline " + DateTime.Now.ToString("d MMM yyyy HH:mm", CultureInfo.GetCultureInfo("en-GB"));

            PromptResult pick = PromptForm.Ask(data.Application.MainWindowHandle, "Save baseline", note, "Slot",
                choices, BaselineStore.SuggestSlot(index) - 1, "Label", label);
            if (pick == null) return Result.Cancelled;

            int slot = pick.Index + 1;
            BaselineSlot existing = index.Find(slot);
            if (existing != null && !ConfirmReplace(slot, existing)) return Result.Cancelled;

            try
            {
                BaselineSlot saved = BaselineStore.Save(doc, root, slot, pick.Text);
                string capped = saved.Truncated ? "\nThe export hit the 1,500 element cap; use Scope box to narrow it." : "";
                TaskDialog.Show(App.Title, "Saved slot " + slot + ": " + saved.Label + " (" + saved.ElementCount
                    + " elements, " + scope + ").\nThe viewer now compares against this slot." + capped);
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                return CommandHelper.Fail("Saving the baseline failed. Other slots were not touched.\n" + ex.Message);
            }
        }

        static bool ConfirmReplace(int slot, BaselineSlot existing)
        {
            var dialog = new TaskDialog(App.Title)
            {
                MainInstruction = "Replace baseline slot " + slot + "?",
                MainContent = "Slot " + slot + " holds " + existing.Describe() + ". The other slots are kept.",
                CommonButtons = TaskDialogCommonButtons.Yes | TaskDialogCommonButtons.No,
                DefaultButton = TaskDialogResult.No,
            };
            return dialog.Show() == TaskDialogResult.Yes;
        }
    }
}
