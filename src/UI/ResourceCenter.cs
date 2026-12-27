using System.Windows.Forms;

partial class StudioClone {
    void ShowResourceStudio(IWin32Window owner=null,bool downloads=false,int expandedGroup=-1) {
        workspace.Publish(new{openResources=expandedGroup});
    }
}
