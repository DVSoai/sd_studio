using System.Text;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

partial class StudioClone {
    const int ReviewSettingsPage=3;

    static Color SettingsSurface=Color.FromArgb(23,28,36);
    static Color SettingsField=Color.FromArgb(35,43,56);
    static Color SettingsBorder=Color.FromArgb(55,67,87);
    static Color SettingsSelection=Color.FromArgb(39,53,76);

    static TableLayoutPanel SettingsStack() {
        return new TableLayoutPanel{Dock=DockStyle.Top,AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,
            ColumnCount=1,Margin=Padding.Empty,Padding=Padding.Empty,BackColor=SettingsSurface};
    }

    static void SettingsAdd(TableLayoutPanel host,Control item) {
        int row=host.RowCount++;
        host.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        item.Dock=DockStyle.Top;
        host.Controls.Add(item,0,row);
    }

    static Label SettingsText(string text,float size=9,bool bold=false,bool muted=false) {
        return new Label{Text=text,AutoSize=true,Font=new Font("Segoe UI",size,bold?FontStyle.Bold:FontStyle.Regular),
            ForeColor=muted?Muted:Ink,Margin=new Padding(0,3,0,7),UseMnemonic=false};
    }

    static WorkspaceButton SettingsButton(string text,int width=125,bool primary=false) {
        var button=(WorkspaceButton)Style(new WorkspaceButton{Text=text},primary);
        button.AutoSize=false;button.Size=new Size(width,38);button.FlatAppearance.BorderColor=SettingsBorder;
        button.FlatAppearance.BorderSize=0;button.CleanOutline=true;
        if(!primary)button.BackColor=SettingsField;
        return button;
    }

    static FlowLayoutPanel SettingsLine() {
        return new FlowLayoutPanel{AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,WrapContents=false,
            Margin=new Padding(0,1,0,2),Padding=Padding.Empty,BackColor=SettingsSurface};
    }

    static ComboBox SettingsCombo(string label,params string[] choices) {
            var box=new SettingsDropDown{AccessibleName=label,DropDownStyle=ComboBoxStyle.DropDownList,
            FlatStyle=FlatStyle.Flat,BackColor=SettingsField,ForeColor=Ink,DrawMode=DrawMode.OwnerDrawFixed,ItemHeight=27};
        box.Items.AddRange(choices);
        if(choices.Length>0)box.SelectedIndex=0;
        box.DrawItem+=(sender,e)=>{
            if(e.Index<0)return;
            bool selected=(e.State&DrawItemState.Selected)!=0 && (e.State&DrawItemState.ComboBoxEdit)==0;
            using(var fill=new SolidBrush(selected?SettingsSelection:SettingsField))e.Graphics.FillRectangle(fill,e.Bounds);
            var text=new Rectangle(e.Bounds.X+7,e.Bounds.Y,Math.Max(1,e.Bounds.Width-11),e.Bounds.Height);
            TextRenderer.DrawText(e.Graphics,Convert.ToString(box.Items[e.Index]),box.Font,text,
                box.Enabled?Ink:Muted,
                TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPrefix);
        };
        return box;
    }

    static void SettingsRow(TableLayoutPanel host,string label,Control input,int labelWidth=118) {
        var textbox=input as TextBox;
        if(textbox!=null)input=new SettingsEditSurface(textbox);
        var row=new TableLayoutPanel{AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,ColumnCount=2,RowCount=1,
            Margin=new Padding(0,1,0,8),BackColor=host.BackColor};
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,labelWidth));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        var caption=SettingsText(label);caption.Anchor=AnchorStyles.Left;caption.Margin=new Padding(0,0,8,0);
        input.Dock=DockStyle.Fill;input.Margin=new Padding(0,0,1,0);
        row.Controls.Add(caption,0,0);row.Controls.Add(input,1,0);SettingsAdd(host,row);
    }

    static TableLayoutPanel SettingsGroup(TableLayoutPanel host,string name) {
        var group=new WorkspaceCard{AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,ColumnCount=1,
            BackColor=Color.FromArgb(27,33,43),Padding=new Padding(17,11,17,9),Margin=new Padding(0,6,0,8)};
        var heading=SettingsText(name,9,false,false);heading.ForeColor=Color.FromArgb(191,207,233);
        SettingsAdd(group,heading);SettingsAdd(host,group);return group;
    }

    static TextBox SettingsInput(string label,string value,bool multiline) {
        return new SettingsTextBox{Text=value,AccessibleName=label,BackColor=SettingsField,ForeColor=Ink,
            BorderStyle=BorderStyle.None,Multiline=multiline,Height=multiline?96:31,ScrollBars=ScrollBars.None};
    }

    const int AssistantSettingsPage=7;
    void ShowSettingsStudio(int initialPage=0) {
        workspace.Publish(new{openSettings=initialPage});
    }

    static void SettingsSelect(WorkspaceButton button,bool active) {
        button.BackColor=active?SettingsSelection:SettingsField;
        button.FlatAppearance.BorderColor=active?Color.FromArgb(99,131,182):SettingsBorder;
        button.Invalidate();
    }

}
