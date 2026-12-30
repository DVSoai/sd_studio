using System;
using System.IO;
using System.Linq;

internal static class CleanupPage {
    static readonly string Cache = Path.Combine(StudioClone.DownloadStateFolder,"Cache");

    internal static FileInfo[] Preview(string folder, DateTime cutoffUtc) {
        if (!Directory.Exists(folder) || (File.GetAttributes(folder) & FileAttributes.ReparsePoint) != 0)
            return new FileInfo[0];
        return new DirectoryInfo(folder).GetFiles("*.partial", SearchOption.TopDirectoryOnly)
            .Where(file => (file.Attributes & FileAttributes.ReparsePoint) == 0 && file.LastWriteTimeUtc < cutoffUtc)
            .ToArray();
    }

    internal static string CreatePartial() {
        string isolated=Environment.GetEnvironmentVariable("SD_STUDIO_QT_VIDEO_TEST_STATE");
        string folder=!String.IsNullOrWhiteSpace(isolated)&&Path.IsPathRooted(isolated)
            ? Path.Combine(isolated,"Cache") : Cache;
        Directory.CreateDirectory(folder);
        return Path.Combine(folder, Guid.NewGuid().ToString("N") + ".partial");
    }
}
