using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;

partial class StudioClone {
    Form StudioDialog(string title,int width,int height) {
        return new Form{Text=title+" · SD Studio",Size=new Size(width,height),BackColor=Canvas,ForeColor=Ink,
            StartPosition=FormStartPosition.CenterParent,Icon=Icon,Font=Font,MinimizeBox=false};
    }
}
