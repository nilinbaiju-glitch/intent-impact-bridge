using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace IntentImpactBridge.UI
{
    /// <summary>The user's answer from PromptForm.</summary>
    internal sealed class PromptResult
    {
        public int Index;
        public string Text;
    }

    /// <summary>Small modal dialog: one drop-down list and an optional text box.</summary>
    internal sealed class PromptForm : Form
    {
        const int FieldWidth = 420;
        readonly ComboBox _choice = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = FieldWidth };
        readonly TextBox _text = new TextBox { Width = FieldWidth, MaxLength = 80 };

        PromptForm(string title, string note, string choiceLabel, IList<string> choices, int selected,
            string textLabel, string text)
        {
            Text = title;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = MinimizeBox = ShowInTaskbar = false;
            StartPosition = FormStartPosition.CenterParent;
            AutoScaleMode = AutoScaleMode.Font;
            AutoSize = true;
            AutoSizeMode = AutoSizeMode.GrowAndShrink;
            var layout = new FlowLayoutPanel
            { FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true, Padding = new Padding(12) };
            if (!string.IsNullOrEmpty(note)) layout.Controls.Add(Caption(note));
            layout.Controls.Add(Caption(choiceLabel));
            _choice.Items.AddRange(choices.Cast<object>().ToArray());
            _choice.SelectedIndex = Math.Max(0, Math.Min(selected, choices.Count - 1));
            layout.Controls.Add(_choice);
            if (textLabel != null)
            {
                layout.Controls.Add(Caption(textLabel));
                _text.Text = text ?? "";
                layout.Controls.Add(_text);
            }
            var ok = new Button { Text = "OK", DialogResult = DialogResult.OK, AutoSize = true };
            var cancel = new Button { Text = "Cancel", DialogResult = DialogResult.Cancel, AutoSize = true };
            var buttons = new FlowLayoutPanel { FlowDirection = FlowDirection.RightToLeft, Width = FieldWidth, AutoSize = true };
            buttons.Controls.Add(cancel);
            buttons.Controls.Add(ok);
            layout.Controls.Add(buttons);
            Controls.Add(layout);
            AcceptButton = ok;
            CancelButton = cancel;
        }

        /// <summary>Show the dialog over Revit. Returns null if the user cancels.</summary>
        public static PromptResult Ask(IntPtr owner, string title, string note, string choiceLabel,
            IList<string> choices, int selected, string textLabel = null, string text = null)
        {
            if (choices == null || choices.Count == 0) return null;
            using (var form = new PromptForm(title, note, choiceLabel, choices, selected, textLabel, text))
            {
                if (form.ShowDialog(new RevitWindow(owner)) != DialogResult.OK) return null;
                return new PromptResult { Index = form._choice.SelectedIndex, Text = form._text.Text.Trim() };
            }
        }

        static Label Caption(string text) =>
            new Label { Text = text, AutoSize = true, MaximumSize = new Size(FieldWidth, 0), Margin = new Padding(0, 6, 0, 2) };

        sealed class RevitWindow : IWin32Window
        {
            public RevitWindow(IntPtr handle) { Handle = handle; }
            public IntPtr Handle { get; }
        }
    }
}
