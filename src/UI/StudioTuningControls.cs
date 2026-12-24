using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

internal sealed class StudioLoadingBar : Control {
    int value;
    internal int Value {get{return value;}set{this.value=Math.Max(0,Math.Min(100,value));Invalidate();}}
    internal StudioLoadingBar(){Height=17;DoubleBuffered=true;}
    protected override void OnPaint(PaintEventArgs e){base.OnPaint(e);var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;
        using(var background=Rounded(new Rectangle(0,0,Width-1,Height-1),5))
        using(var brush=new SolidBrush(Color.FromArgb(35,43,56)))g.FillPath(brush,background);
        int amount=(int)Math.Round((Width-1)*value/100.0);
        if(amount>0)using(var fill=Rounded(new Rectangle(0,0,Math.Max(7,amount),Height-1),5))
        using(var brush=new SolidBrush(Color.FromArgb(105,134,180)))g.FillPath(brush,fill);
    }
    static GraphicsPath Rounded(Rectangle bounds,int radius){var path=new GraphicsPath();int d=2*radius;
        path.AddArc(bounds.X,bounds.Y,d,d,180,90);path.AddArc(bounds.Right-d,bounds.Y,d,d,270,90);
        path.AddArc(bounds.Right-d,bounds.Bottom-d,d,d,0,90);path.AddArc(bounds.X,bounds.Bottom-d,d,d,90,90);
        path.CloseFigure();return path;}
}
