partial class StudioClone {
    void ShowSettingsStudio(int initialPage=0) {
        workspace.Publish(new{openSettings=initialPage});
    }
}
