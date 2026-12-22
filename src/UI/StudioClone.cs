using System.Drawing;
using System.Windows.Forms;

partial class StudioClone : Form {
    internal StudioClone() {
        Text="SD Studio"; Width=1390; Height=800; FormBorderStyle=FormBorderStyle.FixedSingle;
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
