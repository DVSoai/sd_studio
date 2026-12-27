using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;

partial class StudioClone {
    string ProjectFolder {
        get { return Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, @"..\..")); }
    }

    void AddSystemControls(FlowLayoutPanel strip, FlowLayoutPanel nav) {
        var status=Caption("●  Chế độ cục bộ",9,false);
        status.AutoSize=false;status.Size=new Size(111,30);status.TextAlign=ContentAlignment.MiddleRight;
        status.Margin=new Padding(4,0,2,0);status.ForeColor=Color.FromArgb(139,199,180);
        strip.Controls.Add(status);
        var resources = ToolbarAction("Tài nguyên","download",99,Color.FromArgb(58,116,108));
        resources.Click += delegate { ShowResourceStudio(); };
        strip.Controls.Add(resources);

        nav.Controls.Add(Caption("MỨC SỬ DỤNG", 9, false));
        nav.Controls.Add(new SidebarUsage{Margin=new Padding(2,0,2,4)});

        nav.Controls.Add(Caption("HỆ THỐNG", 9, false));
        var help = Style(new WorkspaceButton { Text = "Hỗ trợ", BadgeAsset="support" });
        help.Click += delegate {
            string file = Path.Combine(ProjectFolder, "README.md");
            if (!File.Exists(file)) { MessageBox.Show("Không tìm thấy README.md."); return; }
            using (var dialog = new Form { Text = "Hỗ trợ · SD Studio", Size = new Size(780, 580),
                StartPosition = FormStartPosition.CenterParent }) {
                dialog.Controls.Add(new TextBox { Dock = DockStyle.Fill, ReadOnly = true, Multiline = true,
                    ScrollBars = ScrollBars.Vertical, Text = File.ReadAllText(file), Font = Font });
                dialog.ShowDialog(DesktopOwner);
            }
        };
        var updates = Style(new WorkspaceButton { Text = "Cập nhật", BadgeAsset="version-history" });
        updates.Click += delegate { UpdateCheck.Show(this); };
        nav.Controls.Add(updates);
        nav.Controls.Add(help);
        var cleanup = Style(new WorkspaceButton { Text = "Dọn rác", BadgeAsset="storage-cleanup" });
        cleanup.Click += delegate { CleanupPage.Show(this); };
        nav.Controls.Add(cleanup);
        var account=Style(new WorkspaceButton{Text="Account",Glyph="\uE77B",BadgeColor=Color.FromArgb(105,83,153)});
        account.Click+=delegate {
            using(var dialog=StudioDialog("Account",475,230)) {
                var content=new FlowLayoutPanel{Dock=DockStyle.Fill,FlowDirection=FlowDirection.TopDown,
                    Padding=new Padding(18),WrapContents=false};
                content.Controls.Add(Caption("Chế độ cục bộ",14,true));
                content.Controls.Add(Caption("Bản này sử dụng hồ sơ cục bộ trên máy.",9,false));
                var settings=ToolbarAction("Thiết lập chung","configure",134);
                settings.Click+=delegate{dialog.Close();ShowSettingsStudio();};
                content.Controls.Add(settings);
                dialog.Controls.Add(content);
                dialog.ShowDialog(DesktopOwner);
            }
        };
        nav.Controls.Add(account);
        foreach(var command in new[]{updates,help,cleanup,account}) {
            command.AutoSize=false;command.Size=new Size(169,36);command.TextAlign=ContentAlignment.MiddleLeft;
        }
    }
}
