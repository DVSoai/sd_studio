using System.Drawing;
using System.Windows.Forms;

partial class StudioClone : Form {
    static Rectangle MaxArea(Screen screen) {
        // Windows applies maximized bounds relative to the monitor origin.
        var area=screen.WorkingArea;
        area.Offset(-screen.Bounds.Left,-screen.Bounds.Top);
        return area;
    }
    internal StudioClone() {
        Text="SD Studio"; Width=1390; Height=800; FormBorderStyle=FormBorderStyle.None;
        var monitor=Screen.FromPoint(Cursor.Position);
        var area=monitor.WorkingArea;
        StartPosition=FormStartPosition.Manual;
        Width=System.Math.Min(Width,area.Width);
        Height=System.Math.Min(Height,area.Height);
        Location=new Point(area.Left+(area.Width-Width)/2,area.Top+(area.Height-Height)/2);
        MaximizedBounds=MaxArea(monitor);
        MaximizeBox=true; WindowState=FormWindowState.Maximized;
        MinimumSize=new Size(1060,690); Font=new Font("Segoe UI",10);
        BuildWorkspace();
        FormClosing+=delegate(object sender,FormClosingEventArgs e) {
            if(ttsQueue.Busy || sttQueue.Busy) {
                ttsQueue.Stop();sttQueue.Stop();e.Cancel=true;
                MessageBox.Show(this,"Đang dừng tác vụ TTS hoặc STT. Bạn có thể đóng khi tác vụ đã dừng.");
            }
        };
        FormClosing+=CloseWithVideoEditor;
    }
}
