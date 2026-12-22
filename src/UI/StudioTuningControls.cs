using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

internal sealed class StudioTuningSlider : Control {
    int minimum, maximum=100, value;
    bool dragging;
    internal event EventHandler ValueChanged;
    internal int Minimum {get{return minimum;}set{minimum=value;if(maximum<minimum)maximum=minimum;Value=Math.Max(minimum,this.value);Invalidate();}}
    internal int Maximum {get{return maximum;}set{maximum=Math.Max(minimum,value);Value=Math.Min(maximum,this.value);Invalidate();}}
    internal int Value {get{return value;}set{int next=Math.Max(minimum,Math.Min(maximum,value));if(this.value==next)return;this.value=next;Invalidate();if(ValueChanged!=null)ValueChanged(this,EventArgs.Empty);}}
    internal StudioTuningSlider(){Height=23;Cursor=Cursors.Hand;TabStop=true;AccessibleRole=AccessibleRole.Slider;
        DoubleBuffered=true;SetStyle(ControlStyles.Selectable|ControlStyles.UserPaint,true);}
    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;
        int left=9,right=Math.Max(left+1,Width-10),cy=Height/2;
        using(var track=new SolidBrush(Color.FromArgb(55,66,85)))g.FillRectangle(track,left,cy-3,right-left,6);
        int x=left+(int)Math.Round((right-left)*(maximum==minimum?0:(double)(value-minimum)/(maximum-minimum)));
        using(var active=new SolidBrush(Color.FromArgb(144,164,205)))g.FillRectangle(active,left,cy-3,Math.Max(0,x-left),6);
        using(var fill=new SolidBrush(Color.FromArgb(158,182,222)))g.FillEllipse(fill,x-8,cy-8,16,16);
        using(var border=new Pen(Color.FromArgb(91,122,168),1.3f))g.DrawEllipse(border,x-8,cy-8,16,16);
        if(Focused)ControlPaint.DrawFocusRectangle(g,new Rectangle(0,0,Width-1,Height-1));
    }
    void SetFromMouse(int x){int left=9,right=Math.Max(left+1,Width-10);Value=minimum+(int)Math.Round((maximum-minimum)*Math.Max(0,Math.Min(1,(double)(x-left)/(right-left))));}
    protected override void OnMouseDown(MouseEventArgs e){base.OnMouseDown(e);if(e.Button!=MouseButtons.Left)return;Focus();dragging=true;Capture=true;SetFromMouse(e.X);}
    protected override void OnMouseMove(MouseEventArgs e){base.OnMouseMove(e);if(dragging)SetFromMouse(e.X);}
    protected override void OnMouseUp(MouseEventArgs e){base.OnMouseUp(e);dragging=false;Capture=false;}
    protected override void OnKeyDown(KeyEventArgs e){base.OnKeyDown(e);if(e.KeyCode==Keys.Left||e.KeyCode==Keys.Down){Value--;e.Handled=true;}else if(e.KeyCode==Keys.Right||e.KeyCode==Keys.Up){Value++;e.Handled=true;}else if(e.KeyCode==Keys.Home){Value=minimum;e.Handled=true;}else if(e.KeyCode==Keys.End){Value=maximum;e.Handled=true;}}
}

internal sealed class StudioTuningSwitch : Control {
    bool isChecked;
    internal event EventHandler CheckedChanged;
    internal bool Checked {get{return isChecked;}set{if(isChecked==value)return;isChecked=value;Invalidate();if(CheckedChanged!=null)CheckedChanged(this,EventArgs.Empty);}}
    internal StudioTuningSwitch(){Size=new Size(44,24);Cursor=Cursors.Hand;TabStop=true;AccessibleRole=AccessibleRole.CheckButton;DoubleBuffered=true;SetStyle(ControlStyles.Selectable|ControlStyles.UserPaint,true);}
    protected override void OnClick(EventArgs e){Checked=!Checked;base.OnClick(e);}
    protected override void OnKeyDown(KeyEventArgs e){base.OnKeyDown(e);if(e.KeyCode==Keys.Space){Checked=!Checked;e.Handled=true;}}
    protected override void OnPaint(PaintEventArgs e){base.OnPaint(e);var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;
        using(var path=new GraphicsPath()){path.AddArc(0,0,24,24,90,180);path.AddArc(20,0,24,24,270,180);path.CloseFigure();
            using(var brush=new SolidBrush(Checked?Color.FromArgb(76,108,169):Color.FromArgb(53,65,83)))g.FillPath(brush,path);}
        using(var thumb=new SolidBrush(Checked?Color.FromArgb(222,230,248):Color.FromArgb(190,204,224)))g.FillEllipse(thumb,Checked?23:3,3,18,18);
        if(Focused)ControlPaint.DrawFocusRectangle(g,new Rectangle(0,0,Width-1,Height-1));
    }
}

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
