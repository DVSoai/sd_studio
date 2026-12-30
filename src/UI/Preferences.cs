using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

partial class StudioClone {
    static string Preference(string name) {
        // Match Profile.root, including when the launcher supplies an isolated profile.
        var local=Environment.GetEnvironmentVariable("LOCALAPPDATA");
        if(string.IsNullOrWhiteSpace(local)||!Path.IsPathRooted(local))
            local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string profile=Path.Combine(local,"SD Studio","Profile");
        return Path.Combine(profile,name+".txt");
    }

    internal static string DownloadStateFolder {get{return Path.GetDirectoryName(Preference(DownloadPreferences.VideoKey));}}

    internal static string ReadPreference(string name) {
        try { return LibraryPage.LoadFolder(Preference(name)); }
        catch (IOException) { return ""; }
        catch (UnauthorizedAccessException) { return ""; }
    }

    void AddPreferences(FlowLayoutPanel title,FlowLayoutPanel strip) {
        var appearance = ToolbarAction("Giao diện","configure",96);
        appearance.Click += delegate { ShowPaletteStudio(); };
        title.Controls.Add(appearance);
        title.Controls.SetChildIndex(appearance,0);
        if (ReadPreference("appearance") == "contrast") ApplyContrast(this, true);
        ApplyStudioPalette(this);
    }

    static void ApplyContrast(Control control, bool enabled) {
        var palette = control.Tag as Color[];
        if (palette == null && enabled) {
            palette = new[] { control.BackColor, control.ForeColor };
            control.Tag = palette;
        }
        if (palette != null) {
            control.BackColor = enabled ? Color.Black : palette[0];
            control.ForeColor = enabled ? Color.White : palette[1];
        }
        foreach (Control child in control.Controls) ApplyContrast(child, enabled);
    }

}
