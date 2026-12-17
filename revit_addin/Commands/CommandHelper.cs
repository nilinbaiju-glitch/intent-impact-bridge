using Autodesk.Revit.DB;
using Autodesk.Revit.UI;
using IntentImpactBridge.Core;

namespace IntentImpactBridge.Commands
{
    /// <summary>Checks shared by the ribbon commands.</summary>
    internal static class CommandHelper
    {
        /// <summary>Needs an open project model and the folder holding server.py.</summary>
        public static bool TryStart(ExternalCommandData data, out Document doc, out string root, out string problem)
        {
            root = null;
            problem = null;
            doc = data.Application.ActiveUIDocument?.Document;
            if (doc == null || doc.IsFamilyDocument)
            {
                problem = "Open a project model first.";
                return false;
            }
            root = BridgeSettings.FindRoot(out problem);
            return root != null;
        }

        /// <summary>Tell the user what went wrong and end the command without changes.</summary>
        public static Result Fail(string text)
        {
            TaskDialog.Show(App.Title, text);
            return Result.Cancelled;
        }
    }
}
