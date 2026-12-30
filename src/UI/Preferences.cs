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
}
