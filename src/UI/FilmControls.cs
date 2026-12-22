using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Windows.Forms;

partial class StudioClone {
    sealed class FilmButton:Button {
        static readonly Dictionary<string,Image> Artwork=new Dictionary<string,Image>(StringComparer.Ordinal);
        static Image LocalArtwork(string name){
            Image icon=null;
            if(Artwork.TryGetValue(name,out icon))return icon;
            string file=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"platform-icons",name+".png");
            if(File.Exists(file))using(var stream=new MemoryStream(File.ReadAllBytes(file)))
                icon=new Bitmap(stream);
            Artwork[name]=icon;
            return icon;
        }
        readonly string icon;
        readonly bool tab;
        bool hot;
        internal bool PosterAction;
        internal bool PosterQueued;
        internal bool PosterPrimary;
        internal bool PosterExpanded;
        internal string FallbackText="";
        void PaintPosterBackground(Graphics g){
            FilmCover cover=null;
            if(Parent!=null)foreach(Control child in Parent.Controls)if(child is FilmCover){cover=(FilmCover)child;break;}
            if(cover==null||cover.Width<1||cover.Height<1){g.Clear(Parent==null?Canvas:Parent.BackColor);return;}
            // Draw the same poster pixels as the cover, including its crop and hover shade.
            // This also fills the rounded button corners instead of exposing Button's dark background.
            using(var surface=new Bitmap(cover.Width,cover.Height)){
                cover.DrawToBitmap(surface,new Rectangle(Point.Empty,cover.Size));
                g.DrawImage(surface,ClientRectangle,
                    new Rectangle(Left-cover.Left,Top-cover.Top,Width,Height),GraphicsUnit.Pixel);
            }
        }
        internal FilmButton(string text,int width,string symbol,bool asTab=false) {
            icon=symbol;tab=asTab;Text=text;Width=width;Height=36;
            BackColor=Toolbar;ForeColor=Ink;Cursor=Cursors.Hand;
            Font=new Font("Segoe UI",9f);Margin=new Padding(2,2,2,1);
            SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw,true);
        }
        protected override void OnMouseEnter(EventArgs e){hot=true;Invalidate();base.OnMouseEnter(e);}
        protected override void OnMouseLeave(EventArgs e){hot=false;Invalidate();base.OnMouseLeave(e);}
        static void DrawIcon(Graphics g,string name,Color fg){
            string artwork=name.StartsWith("HuoGenre:",StringComparison.Ordinal)?
                "HuoGenre-"+(name.Length==9?"all":name.Substring(9)):name;
            if(new[]{"Hongguo","Huolong","MangoTV","WeTV","iQIYI","DramaBox","Anime","Phim truyền hình",
                "Douyin","BiliBili","Xiaohongshu","Tải qua link","Tìm kiếm","Nhật ký","download","plus",
                "previous","next","refresh"}.Contains(artwork) || artwork.StartsWith("HuoGenre-",StringComparison.Ordinal)){
                var image=LocalArtwork(artwork);
                if(image!=null){
                    g.InterpolationMode=InterpolationMode.HighQualityBicubic;
                    g.DrawImage(image,new Rectangle(1,1,22,22));
                    return;
                }
            }
            if(name.StartsWith("HuoGenre:",StringComparison.Ordinal)){
                string kind=name.Substring("HuoGenre:".Length);
                Color accent=kind=="1"?Color.FromArgb(166,119,255):kind=="2"?Color.FromArgb(77,210,230):
                    kind=="3"?Color.FromArgb(242,166,98):kind=="4"?Color.FromArgb(235,124,184):
                    kind=="5"?Color.FromArgb(139,156,242):Color.FromArgb(77,196,226);
                using(var tile=StudioShapes.Round(new Rectangle(2,2,20,20),5))
                using(var brush=new LinearGradientBrush(new Point(2,2),new Point(22,22),accent,Color.FromArgb(45,76,137)))
                    g.FillPath(brush,tile);
                using(var face=new Font("Segoe UI Symbol",10f,FontStyle.Bold))
                    TextRenderer.DrawText(g,kind==""?"▦":kind=="1"?"✦":kind=="2"?"⌂":kind=="3"?"♜":kind=="4"?"♥":"◈",face,
                        new Rectangle(1,1,22,22),Color.White,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
                return;
            }
            using(var p=new Pen(fg,1.55f){StartCap=LineCap.Round,EndCap=LineCap.Round,LineJoin=LineJoin.Round}){
                switch(name){
                case "Tìm kiếm":g.DrawEllipse(p,4,4,11,11);g.DrawLine(p,14,14,19,19);break;
                case "Nhật ký":g.DrawPolygon(p,new[]{new Point(4,4),new Point(19,4),new Point(19,17),new Point(8,17),new Point(4,20)});g.DrawLine(p,8,8,15,8);g.DrawLine(p,8,12,13,12);break;
                case "Tải qua link":
                    g.DrawLines(p,new[]{new Point(12,5),new Point(5,12),new Point(5,16),new Point(8,19),new Point(12,19),new Point(20,11),new Point(20,7),new Point(17,4),new Point(14,4),new Point(7,11),new Point(7,14),new Point(10,15),new Point(16,9)});break;
                case "queue":
                    using(var shape=StudioShapes.Round(new Rectangle(1,1,20,21),6)){
                        g.DrawPath(p,shape);g.SetClip(shape,CombineMode.Intersect);
                        using(var b=new LinearGradientBrush(new Point(3,15),new Point(19,22),Color.DeepSkyBlue,Color.MediumSlateBlue))g.FillEllipse(b,-4,15,31,18);
                    }break;
                case "Mở rộng":
                    p.Color=Color.LightSteelBlue;
                    foreach(int i in new[]{0,1,2})using(var shape=StudioShapes.Round(new Rectangle(3+i%2*10,3+i/2*10,7,7),2))g.DrawPath(p,shape);
                    g.DrawLine(p,16,13,16,20);g.DrawLine(p,13,16,20,16);break;
                case "Douyin":
                    foreach(int i in new[]{-1,1,0}){
                        p.Width=3;p.Color=i<0?Color.Cyan:i>0?Color.DeepPink:Color.White;
                        g.DrawLines(p,new[]{new Point(13+i,15),new Point(13+i,5),new Point(16+i,8),new Point(18+i,8)});
                        g.DrawArc(p,6+i,11,7,7,0,270);
                    }break;
                case "BiliBili":
                    p.Color=Color.DeepSkyBlue;
                    using(var shape=StudioShapes.Round(new Rectangle(2,6,20,14),4))g.DrawPath(p,shape);
                    g.DrawLine(p,7,2,10,5);g.DrawLine(p,17,2,14,5);g.DrawLine(p,8,11,8,14);g.DrawLine(p,16,11,16,14);break;
                case "Xiaohongshu":
                    using(var shape=StudioShapes.Round(new Rectangle(1,1,22,22),6))g.FillPath(Brushes.Crimson,shape);
                    using(var f=new Font("Microsoft YaHei",6f,FontStyle.Bold))g.DrawString("红薯",f,Brushes.White,2,6);break;
                case "MangoTV":
                    using(var brush=new SolidBrush(Color.FromArgb(255,117,10)))
                    using(var shape=StudioShapes.Round(new Rectangle(2,2,20,20),5))g.FillPath(brush,shape);
                    using(var f=new Font("Segoe UI",9f,FontStyle.Bold))TextRenderer.DrawText(g,"M",f,new Rectangle(2,1,20,21),
                        Color.White,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
                    break;
                case "WeTV":
                    using(var brush=new LinearGradientBrush(new Point(2,3),new Point(22,20),Color.FromArgb(32,212,124),Color.FromArgb(13,112,241)))
                        g.FillPolygon(brush,new[]{new Point(4,2),new Point(22,12),new Point(4,22)});
                    using(var brush=new SolidBrush(Color.FromArgb(255,224,39)))
                        g.FillPolygon(brush,new[]{new Point(8,7),new Point(18,12),new Point(8,17)});
                    break;
                case "iQIYI":
                    g.FillRectangle(new SolidBrush(Color.FromArgb(3,195,70)),1,2,22,20);
                    using(var f=new Font("Segoe UI",6.2f,FontStyle.Bold))TextRenderer.DrawText(g,"iQIYI",f,new Rectangle(1,3,22,18),
                        Color.White,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
                    break;
                case "DramaBox":case "Anime":case "Phim truyền hình":
                    Color tile=name=="DramaBox"?Color.FromArgb(251,48,110):name=="Anime"?Color.FromArgb(116,94,242):Color.FromArgb(28,180,224);
                    using(var brush=new SolidBrush(tile))using(var shape=StudioShapes.Round(new Rectangle(2,2,20,20),5))g.FillPath(brush,shape);
                    if(name=="Phim truyền hình"){
                        p.Color=Color.White;g.DrawLine(p,6,6,9,3);g.DrawLine(p,18,6,15,3);g.DrawRectangle(p,6,8,12,10);
                        g.FillPolygon(Brushes.White,new[]{new Point(10,10),new Point(15,13),new Point(10,16)});
                    }else g.FillPolygon(Brushes.White,new[]{new Point(9,6),new Point(18,12),new Point(9,18)});
                    break;
                case "Huolong":
                    using(var b=new LinearGradientBrush(new Point(0,0),new Point(18,22),Color.DeepSkyBlue,Color.DarkViolet))
                    using(var shape=StudioShapes.Round(new Rectangle(1,1,22,22),6))g.FillPath(b,shape);
                    g.FillPolygon(Brushes.White,new[]{new Point(13,3),new Point(5,14),new Point(11,14),new Point(9,21),new Point(19,9),new Point(13,9)});break;
                case "refresh":g.DrawArc(p,4,4,15,15,0,295);g.DrawLines(p,new[]{new Point(11,9),new Point(16,5),new Point(11,2)});break;
                case "plus":g.DrawLine(p,5,12,19,12);g.DrawLine(p,12,5,12,19);break;
                case "download":
                    g.DrawLine(p,12,3,12,15);
                    g.DrawLines(p,new[]{new Point(7,11),new Point(12,16),new Point(17,11)});
                    g.DrawLine(p,5,19,19,19);break;
                case "favorite":
                    using(var heart=new GraphicsPath()){
                        heart.AddBezier(12,20,8,17,2,12,3,8);
                        heart.AddBezier(3,8,4,3,10,3,12,7);
                        heart.AddBezier(12,7,15,3,21,3,21,8);
                        heart.AddBezier(21,8,22,12,16,17,12,20);
                        g.DrawPath(p,heart);
                    }break;
                default:
                    Color a=name=="Hongguo"?Color.OrangeRed:name=="Mạn kịch"?Color.LawnGreen:name=="Phim AI"?Color.Cyan:Color.BlueViolet;
                    Color endColor=name=="Hongguo"?Color.Gold:name=="Phim người thật"?Color.OrangeRed:Color.DeepPink;
                    using(var grad=new LinearGradientBrush(new Point(4,4),new Point(20,17),a,endColor)){
                        g.FillEllipse(grad,1,2,19,20);
                        g.FillPolygon(grad,new[]{new Point(14,3),new Point(24,12),new Point(14,21)});
                        
                        g.FillPolygon(Brushes.Black,new[]{new Point(8,6),new Point(19,12),new Point(8,18)});
                    }break;
                }
            }
        }
        protected override void OnPaint(PaintEventArgs e){
            var g=e.Graphics;
            if(PosterAction||((icon=="favorite"||icon=="badge")&&Text.Length==0))PaintPosterBackground(g);
            else g.Clear(Parent==null?Canvas:Parent.BackColor);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            if(icon=="favorite"&&Text.Length==0){
                var heartRect=new Rectangle(1,1,Width-3,Height-3);
                using(var fill=new SolidBrush(BackColor==Toolbar?Color.FromArgb(25,31,43):Color.FromArgb(79,43,65)))
                using(var edge=new Pen(Color.FromArgb(148,163,188),1.1f)){
                    g.FillEllipse(fill,heartRect);g.DrawEllipse(edge,heartRect);
                }
                var saved=g.Save();g.TranslateTransform((Width-24)/2f,(Height-24)/2f);
                DrawIcon(g,icon,ForeColor);g.Restore(saved);
                return;
            }
            if(icon=="badge"){
                using(var shape=StudioShapes.Round(new Rectangle(2,2,Width-4,Height-4),5))
                using(var fill=new SolidBrush(Color.FromArgb(154,175,219)))g.FillPath(fill,shape);
                using(var font=new Font("Segoe UI",11f,FontStyle.Bold))
                    TextRenderer.DrawText(g,"✓",font,ClientRectangle,Color.FromArgb(29,36,54),
                        TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
                return;
            }
            if(PosterAction){
                bool selected=PosterQueued;
                var actionRect=new Rectangle(1,1,Width-3,Height-3);
                bool featured=PosterExpanded&&PosterPrimary;
                int radius=featured?Height/2:9;
                Color first=featured?Color.FromArgb(125,78,214):Color.FromArgb(36,48,69);
                Color second=featured?Color.FromArgb(80,99,211):Color.FromArgb(34,43,61);
                Color outline=featured?Color.FromArgb(166,137,235):Color.FromArgb(108,134,169);
                if(hot){first=ControlPaint.Light(first,.08f);second=ControlPaint.Light(second,.06f);}
                using(var shape=StudioShapes.Round(actionRect,radius))
                using(var fill=new LinearGradientBrush(actionRect,first,second,20f))
                using(var edge=new Pen(outline,1f)){
                    g.FillPath(fill,shape);g.DrawPath(edge,shape);
                }
                bool drawIcon=PosterPrimary||!selected;
                using(var actionFont=new Font("Segoe UI",featured?10f:9f,
                    featured?FontStyle.Bold:FontStyle.Regular)){
                    int textWidth=TextRenderer.MeasureText(Text,actionFont).Width;
                    int iconWidth=drawIcon?24:0;
                    int start=Math.Max(6,(Width-textWidth-iconWidth)/2);
                    if(drawIcon){
                        var saved=g.Save();g.TranslateTransform(start,(Height-22)/2f);
                        DrawIcon(g,icon,Color.White);g.Restore(saved);start+=iconWidth;
                    }
                    TextRenderer.DrawText(g,Text,actionFont,new Rectangle(start,0,Width-start-4,Height),Color.White,
                        TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.NoPadding);
                }
                return;
            }
            if(AccessibleName=="Chủ đề phim"){
                var field=new Rectangle(1,1,Width-3,Height-3);
                using(var shape=StudioShapes.Round(field,9))
                using(var fill=new SolidBrush(Color.FromArgb(29,35,47)))
                using(var edge=new Pen(Color.FromArgb(60,77,102))){
                    g.FillPath(fill,shape);g.DrawPath(edge,shape);
                }
                string value=String.IsNullOrWhiteSpace(Text)?FallbackText:Text;
                if(String.IsNullOrWhiteSpace(value))value="Tất cả chủ đề";
                TextRenderer.DrawText(g,value,Font,new Rectangle(12,2,Width-36,Height-4),Ink,
                    TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPadding);
                using(var arrow=new Pen(Color.FromArgb(173,192,221),1.4f))
                    g.DrawLines(arrow,new[]{new Point(Width-21,Height/2-2),new Point(Width-17,Height/2+2),new Point(Width-13,Height/2-2)});
                return;
            }
            bool on=BackColor!=Toolbar,queue=icon=="queue";
            var rect=new Rectangle(1,1,Width-3,Height-3);
            using(var shape=StudioShapes.Round(rect,tab?9:9))
            using(var edge=new Pen(hot||Focused||on?Color.FromArgb(103,135,181):Color.FromArgb(54,64,82)))
            using(var fill=new LinearGradientBrush(rect,icon=="Tải qua link"?Color.FromArgb(101,115,177):hot?Color.FromArgb(53,67,90):BackColor,
                icon=="Tải qua link"?Color.FromArgb(102,69,168):hot?Color.FromArgb(46,57,78):BackColor,68f)){
                if(!tab||on||hot||Focused){g.FillPath(fill,shape);g.DrawPath(edge,shape);}
            }
            Color color=Enabled?ForeColor:Color.SlateGray;
            string label=queue?"Hàng đợi":(String.IsNullOrWhiteSpace(Text)?FallbackText:Text);
            if(AccessibleName=="Chủ đề phim"&&String.IsNullOrWhiteSpace(label))label="Tất cả chủ đề";
            int x=Math.Max(4,(Width-TextRenderer.MeasureText(label,Font).Width-(icon==""?0:26))/2);
            if(icon!=""){
                var save=g.Save();g.TranslateTransform(x,(Height-22)/2);g.ScaleTransform(.91f,.91f);DrawIcon(g,icon,color);g.Restore(save);x+=26;
            }
            var flags=TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.NoPadding|TextFormatFlags.EndEllipsis;
            TextRenderer.DrawText(g,label,Font,new Rectangle(x,queue?1:0,Width-x-2,queue?18:Height),color,flags);
            if(queue)using(var small=new Font("Segoe UI",7.5f))TextRenderer.DrawText(g,Text.Substring(Text.LastIndexOf(' ')+1)+" đang tải",small,new Rectangle(x,17,Width-x,17),Color.LightSteelBlue,flags);
            if(tab&&on)g.DrawLine(Pens.LightSteelBlue,Width/2-12,Height-2,Width/2+12,Height-2);
        }
    }

    sealed class FilmCover:PictureBox {
        internal int Count;
        internal bool Dimmed;
        bool hot;
        protected override void OnMouseEnter(EventArgs e){hot=true;Invalidate();base.OnMouseEnter(e);}
        protected override void OnMouseLeave(EventArgs e){hot=false;Invalidate();base.OnMouseLeave(e);}
        protected override void OnPaint(PaintEventArgs e){
            var g=e.Graphics;g.Clear(Canvas);g.SmoothingMode=SmoothingMode.AntiAlias;
            using(var path=StudioShapes.Round(new Rectangle(1,1,Width-3,Height-3),11)){
                var saved=g.Save();g.SetClip(path);
                if(Image!=null){
                    float k=Math.Max((float)Width/Image.Width,(float)Height/Image.Height);
                    g.InterpolationMode=InterpolationMode.HighQualityBicubic;
                    g.DrawImage(Image,(Width-Image.Width*k)/2,(Height-Image.Height*k)/2,Image.Width*k,Image.Height*k);
                    if(Dimmed)using(var dark=new SolidBrush(Color.FromArgb(100,0,0,0)))g.FillPath(dark,path);
                }else {
                    using(var b=new LinearGradientBrush(ClientRectangle,Color.FromArgb(43,53,72),Color.FromArgb(27,32,42),60f))g.FillPath(b,path);
                    int cx=Width/2,cy=Height/2;
                    using(var p=new Pen(Color.SlateGray,2))g.DrawEllipse(p,cx-17,cy-17,34,34);
                    g.FillPolygon(Brushes.LightSlateGray,new[]{new Point(cx-4,cy-7),new Point(cx+8,cy),new Point(cx-4,cy+7)});
                }
                using(var shade=new LinearGradientBrush(new Rectangle(0,Height-56,Width,58),Color.Transparent,Color.FromArgb(224,0,0,0),90f))
                    g.FillRectangle(shade,0,Height-56,Width,58);
                using(var f=new Font("Segoe UI",9,FontStyle.Bold))g.DrawString(Count>0?Count+" tập":"Chọn tập",f,Brushes.White,9,Height-24);
                g.Restore(saved);
                if(hot)using(var p=new Pen(Color.LightSteelBlue,2))g.DrawPath(p,path);
            }
        }
    }

    sealed class FilmScrollTrack:Control {
        internal ScrollableControl Target;
        bool dragging;
        internal FilmScrollTrack(){Width=17;Cursor=Cursors.Hand;SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer,true);}
        Rectangle Thumb(){
            if(Target==null)return Rectangle.Empty;
            int content=Math.Max(Target.ClientSize.Height,Target.DisplayRectangle.Height);
            if(content<=Target.ClientSize.Height+1)return Rectangle.Empty;
            int track=Math.Max(1,Height-8),size=Math.Max(36,(int)((double)Target.ClientSize.Height/content*track));
            int max=Math.Max(1,content-Target.ClientSize.Height);
            int y=4+(int)((double)Math.Max(0,Target.VerticalScroll.Value)/max*(track-size));
            return new Rectangle(5,y,7,size);
        }
        protected override void OnPaint(PaintEventArgs e){
            e.Graphics.Clear(Canvas);
            var thumb=Thumb();if(thumb.IsEmpty)return;
            using(var rail=new SolidBrush(Color.FromArgb(38,47,65)))e.Graphics.FillRectangle(rail,7,4,3,Height-8);
            using(var shape=StudioShapes.Round(thumb,4))
            using(var fill=new SolidBrush(Color.FromArgb(117,137,175)))e.Graphics.FillPath(fill,shape);
        }
        void MoveTo(int y){
            var thumb=Thumb();if(thumb.IsEmpty||Target==null)return;
            int content=Math.Max(Target.ClientSize.Height,Target.DisplayRectangle.Height);
            int max=Math.Max(0,content-Target.ClientSize.Height);
            int span=Math.Max(1,Height-8-thumb.Height);
            int value=(int)((double)Math.Max(0,Math.Min(span,y-4-thumb.Height/2))/span*max);
            Target.AutoScrollPosition=new Point(0,value);Invalidate();
        }
        protected override void OnMouseDown(MouseEventArgs e){base.OnMouseDown(e);dragging=true;Capture=true;MoveTo(e.Y);}
        protected override void OnMouseMove(MouseEventArgs e){base.OnMouseMove(e);if(dragging)MoveTo(e.Y);}
        protected override void OnMouseUp(MouseEventArgs e){base.OnMouseUp(e);dragging=false;Capture=false;}
        protected override void OnMouseWheel(MouseEventArgs e){base.OnMouseWheel(e);if(Target!=null){Target.AutoScrollPosition=new Point(0,Math.Max(0,Target.VerticalScroll.Value-e.Delta));Invalidate();}}
    }
    sealed class FilmListTrack:Control {
        internal ListBox Target;
        bool dragging;
        internal FilmListTrack(){Width=16;Cursor=Cursors.Hand;SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer,true);}
        Rectangle Thumb(){
            if(Target==null||Target.Items.Count*Target.ItemHeight<=Target.Height)return Rectangle.Empty;
            int track=Math.Max(1,Height-8),size=Math.Max(28,(int)((double)Target.Height/(Target.Items.Count*Target.ItemHeight)*track));
            int max=Math.Max(1,Target.Items.Count-Math.Max(1,Target.Height/Target.ItemHeight));
            return new Rectangle(5,4+(int)((double)Target.TopIndex/max*(track-size)),7,size);
        }
        protected override void OnPaint(PaintEventArgs e){
            e.Graphics.Clear(PanelColor);var rect=Thumb();if(rect.IsEmpty)return;
            using(var shape=StudioShapes.Round(rect,4))using(var fill=new SolidBrush(Color.FromArgb(117,137,175)))e.Graphics.FillPath(fill,shape);
        }
        void MoveTo(int y){
            var thumb=Thumb();if(thumb.IsEmpty||Target==null)return;
            int max=Math.Max(0,Target.Items.Count-Math.Max(1,Target.Height/Target.ItemHeight));
            int span=Math.Max(1,Height-8-thumb.Height);
            Target.TopIndex=(int)((double)Math.Max(0,Math.Min(span,y-4-thumb.Height/2))/span*max);Invalidate();
        }
        protected override void OnMouseDown(MouseEventArgs e){base.OnMouseDown(e);dragging=true;Capture=true;MoveTo(e.Y);}
        protected override void OnMouseMove(MouseEventArgs e){base.OnMouseMove(e);if(dragging)MoveTo(e.Y);}
        protected override void OnMouseUp(MouseEventArgs e){base.OnMouseUp(e);dragging=false;Capture=false;}
        protected override void OnMouseWheel(MouseEventArgs e){base.OnMouseWheel(e);if(Target!=null){Target.TopIndex=Math.Max(0,Target.TopIndex-e.Delta/40);Invalidate();}}
    }
    sealed class FilmTopicList:ListBox {
        protected override CreateParams CreateParams {
            get {var parameters=base.CreateParams;parameters.Style&=~0x00200000;return parameters;}
        }
    }
    sealed class FilmTopicButton:Control {
        internal FilmTopicButton(){Height=32;Cursor=Cursors.Hand;Text="Tất cả chủ đề";Font=new Font("Segoe UI",9f);
            SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw,true);}
        protected override void OnPaint(PaintEventArgs e){
            var g=e.Graphics;g.Clear(Parent==null?Canvas:Parent.BackColor);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            var area=new Rectangle(1,1,Width-3,Height-3);
            using(var round=StudioShapes.Round(area,8))
            using(var fill=new SolidBrush(Color.FromArgb(28,34,46)))
            using(var edge=new Pen(Color.FromArgb(62,78,103))){g.FillPath(fill,round);g.DrawPath(edge,round);}
            string label=String.IsNullOrWhiteSpace(Text)?"Tất cả chủ đề":Text;
            TextRenderer.DrawText(g,label,Font,new Rectangle(12,1,Width-29,Height-2),Ink,
                TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPadding);
            using(var arrow=new Pen(Color.FromArgb(171,190,215),1.3f))
                g.DrawLines(arrow,new[]{new Point(Width-19,Height/2-2),new Point(Width-16,Height/2+1),new Point(Width-13,Height/2-2)});
        }
    }
    sealed class FilmPageLabel:Control {
        internal FilmPageLabel(){Height=34;ForeColor=Ink;BackColor=Canvas;
            SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw,true);}
        protected override void OnPaint(PaintEventArgs e){
            e.Graphics.Clear(Parent==null?Canvas:Parent.BackColor);
            e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;
            var rect=new Rectangle(1,1,Width-3,Height-3);
            using(var shape=StudioShapes.Round(rect,8))
            using(var fill=new SolidBrush(PanelColor))
            using(var line=new Pen(Color.FromArgb(55,67,85))){e.Graphics.FillPath(fill,shape);e.Graphics.DrawPath(line,shape);}
            TextRenderer.DrawText(e.Graphics,Text,Font,ClientRectangle,Ink,
                TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine);
        }
    }
}

