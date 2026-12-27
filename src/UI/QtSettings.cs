using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;

partial class StudioClone {
    void QtPreferencesCommand(string command) {
        try {
            if(command.StartsWith("settings-applied ")) {
                var changed=new HashSet<string>(command.Substring(17).Split(','));
                if(changed.Contains(DownloadPreferences.CacheKey))CatalogDiskCache.Prune();

                workspace.Publish(new{settingsSaved=true,settingsManga=DownloadPreferences.MangaFolder,settingsAssistant=AssistantSource.Enabled});
                return;
            }
            workspace.Publish(new{engineDefaults=new Dictionary<string,string>(),videoFolder=DownloadPreferences.VideoDefault,mangaFolder=DownloadPreferences.MangaDefault});
        } catch(Exception e){workspace.Publish(new{settingsError=e.Message});}
    }
}
