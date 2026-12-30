using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;

internal static class LibraryPage {
    static readonly string[] Media = { ".mp4", ".mkv", ".mov", ".avi", ".webm", ".wav", ".mp3", ".m4a", ".srt" };
    static readonly string[] Images = { ".png", ".jpg", ".jpeg", ".gif", ".bmp" };

    internal static string[] Items(string folder, bool manga, string query) {
        string[] entries = manga
            ? Directory.GetDirectories(folder).Where(path => !Path.GetFileName(path).StartsWith(".rinachi-download-") && Pages(path).Length > 0).ToArray()
            : Directory.GetFiles(folder).Where(path => ContainsExtension(Media, path)).ToArray();
        return entries.Where(path => Path.GetFileName(path).IndexOf(query, StringComparison.CurrentCultureIgnoreCase) >= 0)
            .OrderBy(path => Path.GetFileName(path), StringComparer.CurrentCultureIgnoreCase).ToArray();
    }

    internal static string[] Pages(string folder) {
        return Directory.GetFiles(folder).Where(path => ContainsExtension(Images, path))
            .OrderBy(path => Path.GetFileName(path), StringComparer.CurrentCultureIgnoreCase).ToArray();
    }

    static bool ContainsExtension(string[] extensions, string path) {
        return extensions.Contains(Path.GetExtension(path), StringComparer.OrdinalIgnoreCase);
    }

    internal static void SaveFolder(string config, string folder) {
        Directory.CreateDirectory(Path.GetDirectoryName(config));
        string staging = config + "." + Guid.NewGuid().ToString("N");
        try {
            File.WriteAllText(staging, folder);
            if (File.Exists(config)) File.Replace(staging, config, null);
            else File.Move(staging, config);
        } finally {
            File.Delete(staging);
        }
    }

    internal static string LoadFolder(string config) {
        return File.Exists(config) ? File.ReadAllText(config) : "";
    }

    internal static string Config(bool manga) {
        return Path.Combine(StudioClone.DownloadStateFolder, manga ? "manga-library.txt" : "media-library.txt");
    }

    internal static int Test(string root) {
        string chapter = Path.Combine(root, "Chương 01");
        Directory.CreateDirectory(chapter);
        string media = Path.Combine(root, "Mẫu.srt");
        File.WriteAllText(media, "1\n00:00:00,000 --> 00:00:01,000\nMẫu");
        using(var frame = new Bitmap(2, 2)) frame.Save(Path.Combine(chapter, "001.png"), System.Drawing.Imaging.ImageFormat.Png);
        string preferences = Path.Combine(root, "settings", "folder.txt");
        SaveFolder(preferences, chapter);
        SaveFolder(preferences, root);
        string stale = Path.Combine(root, "stale.partial");
        File.WriteAllText(stale, "temporary");
        File.SetLastWriteTimeUtc(stale, DateTime.UtcNow.AddDays(-2));
        File.WriteAllText(Path.Combine(root, "fresh.partial"), "active");
        return CleanupPage.Preview(root, DateTime.UtcNow.AddDays(-1)).Single().FullName == stale
            && LoadFolder(preferences) == root && Items(root, false, "mẫu").Single() == media
            && Items(root, true, "01").Single() == chapter && Pages(chapter).Length == 1 ? 0 : 1;
    }
}



