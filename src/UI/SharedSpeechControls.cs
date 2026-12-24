using System;
using System.Drawing;
using System.Windows.Forms;

partial class StudioClone {
    static FlowLayoutPanel SpeechActions(Color background,params Control[] controls) {
        var buttons=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,WrapContents=true,BackColor=background,Margin=Padding.Empty};
        buttons.Controls.AddRange(controls);return buttons;
    }
}

internal sealed class SpeechEditor : TextBox {
    [System.Runtime.InteropServices.DllImport("user32.dll",CharSet=System.Runtime.InteropServices.CharSet.Auto)]
    static extern IntPtr SendMessage(IntPtr window,int message,IntPtr wParam,IntPtr lParam);
    internal SpeechEditor() {
        Multiline=true;ScrollBars=ScrollBars.None;BorderStyle=BorderStyle.None;
        ForeColor=Color.FromArgb(225,232,248);
    }
    protected override void WndProc(ref Message message) {
        if(message.Msg==0x020A) {
            short delta=unchecked((short)(message.WParam.ToInt64()>>16));
            SendMessage(Handle,0x00B6,IntPtr.Zero,new IntPtr(-delta/40));
            return;
        }
        base.WndProc(ref message);
    }
}
