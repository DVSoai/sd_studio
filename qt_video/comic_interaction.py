"""Direct manipulation and clipboard for the comic editor."""
from copy import deepcopy
from uuid import uuid4
from PySide6.QtCore import Qt, QRectF, QPointF, QEvent
from PySide6.QtGui import QColor, QPen, QIcon, QImage
from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox
import comic_document as doc


from PySide6.QtCore import QSize,QTimer
from PySide6.QtGui import QImageReader,QPixmap
from PySide6.QtWidgets import QListWidget,QStyledItemDelegate,QStyle


class PageDelegate(QStyledItemDelegate):
    def sizeHint(self,option,index):
        return QSize(68,108)

    def paint(self,p,option,index):
        p.save()
        try:
            selected=bool(option.state & QStyle.State_Selected)
            rect=option.rect.adjusted(2,2,-2,-2)
            p.setRenderHint(p.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#818cf8" if selected else "#2b3a52"),2 if selected else 1))
            p.setBrush(QColor("#232e52" if selected else "#141c2b"))
            p.drawRoundedRect(rect,6,6)
            icon=index.data(Qt.DecorationRole)
            if icon and not icon.isNull():
                area=rect.adjusted(4,4,-4,-23)
                pix=icon.pixmap(100,140).scaled(area.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation)
                p.drawPixmap(area.center()-pix.rect().center(),pix)
            f=p.font()
            f.setPointSize(8)
            p.setFont(f)
            p.setPen(QColor("#f1f5f9"))
            p.drawText(rect.adjusted(0,rect.height()-21,0,-1),Qt.AlignCenter,index.data())
        finally:p.restore()


class PageList(QListWidget):
    def __init__(self,editor):
        super().__init__()
        self.editor=editor
        self.timer=QTimer(self,interval=20,singleShot=True)
        self.timer.timeout.connect(self.load_icons)

    def resizeEvent(self,e):
        super().resizeEvent(e)
        self.thumbnails()

    def thumbnails(self,*_):
        self.timer.start()

    def load_icons(self):
        e=self.editor
        if not self.count() or self.count()!=len(e.data["pages"]):return
        top=max(0,self.verticalScrollBar().value()//108)
        first=max(0,e.timeline.columnAt(0))
        wanted=set(range(max(0,top-3),min(self.count(),top+self.viewport().height()//108+5)))
        wanted.update(range(first,min(self.count(),first+e.timeline.viewport().width()//max(1,e.timeline.columnWidth(first))+2)))
        for i in e._thumb_rows-wanted:
            if self.item(i):self.item(i).setIcon(QIcon())
            if e.timeline.item(0,i):e.timeline.item(0,i).setIcon(QIcon())
        for i in wanted:
            item=self.item(i)
            if item.icon().isNull():
                reader=QImageReader(str(e.assets/e.data["pages"][i]["image"]))
                if reader.size().isValid():reader.setScaledSize(reader.size().scaled(100,130,Qt.KeepAspectRatio))
                item.setIcon(QIcon(QPixmap.fromImage(reader.read())))
            if e.timeline.item(0,i):e.timeline.item(0,i).setIcon(item.icon())
        e._thumb_rows=wanted

    def reorder(self,where):
        e=self.editor
        indices=e.selected_pages()
        if not indices or not e.editable():return
        pages=e.data["pages"]
        chosen=set(indices)
        order=[i for i in range(len(pages)) if i not in chosen]
        dst=where-sum(i<where for i in indices)
        order[dst:dst]=indices
        if order==list(range(len(pages))):return
        e.snapshot()
        e.data["pages"]=[pages[i] for i in order]
        e.populate(order.index(e.pages.currentRow()))
        e.save()

    def dropEvent(self,event):
        if event.source()!=self or self.editor.busy:
            event.ignore()
            return
        pt=event.position().toPoint()
        index=self.indexAt(pt)
        where=index.row()+int(pt.y()>self.visualRect(index).center().y()) if index.isValid() else self.count()
        # We own the model change. Never let Qt remove the source rows a second time.
        event.setDropAction(Qt.CopyAction)
        event.accept()
        self.reorder(where)


class LayerEditing:
    def page(self):
        return self.data["pages"][self.pages.currentRow()]

    def layers(self):
        return self.regions()+self.page().get("panels",[]) if self.pages.currentRow()>=0 else []

    def apply_panels(self,page,index):
        try:doc.materialize(page,self.assets)
        except (ValueError,OSError) as exc:return self.info(exc)
        n=self.pages.currentRow()
        self.snapshot()
        old=self.data["pages"][n]
        page.setdefault("video_id",old.get("video_id") or old["image"])
        scripts=self.data.get("review_scripts",{})
        if old["image"] in scripts:scripts.setdefault(page["image"],scripts[old["image"]])
        self.data["pages"][n]=page
        self.source=self.image(page)
        self.pages.item(n).setIcon(QIcon())
        self.pages.thumbnails()
        self.populate_regions(index)
        self.resize_canvas()
        self.save()

    def commit_rect(self,i,box,hidden=None):
        if i<0 or not self.editable() or i>=len(self.layers()):return
        r=self.layers()[i]
        if r["rect"]==box and hidden in (None,r.get("hidden",False)):return
        if i<len(self.regions()):
            self.snapshot()
            doc.transform_region(r,r["rect"],box)
            self.region(i)
            self.save()
            return
        page=deepcopy(self.page())
        j=i-len(self.regions())
        try:doc.move_panel(page,j,box)
        except ValueError as exc:
            self.region(i)
            return self.info(exc)
        if hidden is not None:page["panels"][j]["hidden"]=hidden
        self.apply_panels(page,i)

    def panel_for(self,box):
        pt=QRectF(*box).center()
        for p in reversed(self.page()["panels"]):
            if not p.get("hidden") and QRectF(*p["rect"]).contains(pt):return p["id"]
        return ""

    def copy_layer(self,cut=False):
        i=self.dialogues.currentRow()
        if i<0:return
        item=self.layers()[i]
        group=[r for r in self.regions() if r.get("panel_id")==item.get("id")] if "image" in item else []
        self.clipboard_layer=deepcopy((self.path,item,group))
        if cut:self.delete_layer()

    def delete_layer(self):
        i=self.dialogues.currentRow()
        if i<0:return
        if i<len(self.regions()):return self.delete_region()
        page=deepcopy(self.page())
        if len(page["panels"])==1:
            self.status.setText("Không thể xóa lớp ảnh cuối cùng. Dùng Bỏ trang nếu cần.")
            return
        panel=page["panels"].pop(i-len(self.regions()))
        page["regions"]=[r for r in page["regions"] if r.get("panel_id")!=panel["id"]]
        self.apply_panels(page,len(page["regions"]))

    def paste_layer(self):
        if not getattr(self,"clipboard_layer",None):return
        project,item,group=deepcopy(self.clipboard_layer)
        if self.path!=project:return
        page=deepcopy(self.page())
        if len(page["regions"])+len(group)+(0 if "image" in item else 1)>2000:return self.info("Quá nhiều vùng thoại.")
        box=item["rect"].copy()
        box[:2]=[v+20 for v in box[:2]]
        if "image" in item:
            item["id"]=uuid4().hex
            page["panels"].append(item)
            for r in group:r["panel_id"]=item["id"]
            page["regions"].extend(group)
            try:doc.move_panel(page,-1,box)
            except ValueError as exc:return self.info(exc)
            self.apply_panels(page,len(page["regions"])+len(page["panels"])-1)
        else:
            item["panel_id"]=self.panel_for(box)
            item.pop("background",None)
            item["on_clean"]=True
            doc.transform_region(item,item["rect"],box)
            self.snapshot()
            self.regions().append(item)
            self.populate_regions(len(self.regions())-1)
            self.save()

    def eventFilter(self,obj,event):
        if event.type()!=QEvent.KeyPress or not self.isVisible() or QApplication.activeModalWidget() or QApplication.activePopupWidget():return False
        if not hasattr(obj,"isWidgetType") or not obj.isWidgetType() or not self.isAncestorOf(obj) or self.busy or self.production or self.stack.currentWidget()!=self.work:return False
        if isinstance(obj,(QPlainTextEdit,QLineEdit,QAbstractSpinBox,QComboBox)):return False
        k=event.key()
        mods=event.modifiers()
        b=self.brush
        if not self.editable() and k not in (Qt.Key_F1,Qt.Key_O,Qt.Key_N):return False
        if mods==Qt.ControlModifier:
            act={Qt.Key_O:self.catalog.browse,Qt.Key_N:self.create,Qt.Key_C:self.copy_layer,Qt.Key_X:lambda:self.copy_layer(True),Qt.Key_V:self.paste_layer,
                 Qt.Key_0:self.fit,Qt.Key_Equal:lambda:self.canvas.step(10),Qt.Key_Plus:lambda:self.canvas.step(10),
                 Qt.Key_Minus:lambda:self.canvas.step(-10)}.get(k)
            if not act:return False
            act()
            return True
        if mods not in (Qt.NoModifier,Qt.ShiftModifier):return False
        if k==Qt.Key_F1:self.shortcuts_help()
        elif k in (Qt.Key_B,Qt.Key_E,Qt.Key_I):
            b.activate({Qt.Key_B:"paint",Qt.Key_E:"erase",Qt.Key_I:"clone"}[k])
        elif b.mode and k==Qt.Key_C:b.choose()
        elif b.mode and k in (Qt.Key_1,Qt.Key_2,Qt.Key_3):b.shape.setCurrentIndex(k-Qt.Key_1)
        elif b.mode and k in (Qt.Key_BracketLeft,Qt.Key_BracketRight):b.width.setValue(b.width.value()+(2 if k==Qt.Key_BracketRight else -2))
        elif k==Qt.Key_Delete and obj in (self.canvas,self.dialogues):self.delete_layer()
        elif obj in (self.canvas,self.dialogues) and k in (Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down):
            i=self.dialogues.currentRow()
            if i<0:return False
            box=self.layers()[i]["rect"].copy()
            axis=int(k in (Qt.Key_Up,Qt.Key_Down))
            distance=10 if mods==Qt.ShiftModifier else 1
            box[axis]=max(0,box[axis]+(distance if k in (Qt.Key_Right,Qt.Key_Down) else -distance))
            self.commit_rect(i,box)
        else:return False
        return True


class CanvasEditing:
    drag=None

    def step(self,delta,pos=None):
        pt=pos if pos is not None else self.viewport().rect().center()
        before=self.mapToScene(pt)
        self.editor.zoom_mode="manual"
        self.editor.zoom.setValue(self.editor.zoom.value()+delta)
        self.centerOn(self.mapToScene(self.viewport().rect().center())+before-self.mapToScene(pt))

    def wheelEvent(self,event):
        if event.modifiers() & Qt.ControlModifier:
            delta=event.angleDelta().y() or event.pixelDelta().y()
            if delta:self.step(10 if delta>0 else -10,event.position().toPoint())
            event.accept()
        else:super().wheelEvent(event)

    def handle(self,rect):
        s=12/max(.001,self.transform().m11())
        return QRectF(rect.right()-s,rect.bottom()-s,s,s)

    def drawForeground(self,p,rect):
        super().drawForeground(p,rect)
        e=self.editor
        if not e.translated.isChecked() or e.clean_preview or e.brush.mode or not e.outlines.isChecked() and not self.drag:return
        p.save()
        i=e.dialogues.currentRow()
        for j,layer in enumerate(e.layers()):
            if layer.get("hidden") or (j!=i and not e.outlines.isChecked()):continue
            bounds=self.drag[-1] if self.drag and j==i else QRectF(*layer["rect"])
            color=QColor("#88f3e3" if i==j else "#8899ff")
            p.setPen(QPen(color,0))
            p.drawRect(bounds)
            if i==j:p.fillRect(self.handle(bounds),color)
        p.restore()

    def pick(self,point):
        e=self.editor
        if not e.translated.isChecked() or e.clean_preview:return False
        rows=e.layers()
        selected=e.dialogues.currentRow()
        for i in [selected,*reversed(range(len(e.regions()))),*reversed(range(len(e.regions()),len(rows)))]:
            if i<0 or rows[i].get("hidden"):continue
            if i>=len(e.regions()) and not e.outlines.isChecked():continue
            rect=QRectF(*rows[i]["rect"])
            resize=i==selected and e.outlines.isChecked() and self.handle(rect).contains(point)
            if resize or rect.contains(point):
                if i==selected and i>=len(e.regions()) and not resize and any(QRectF(*r["rect"]).contains(point) for r in e.regions() if not r.get("hidden")):continue
                e.dialogues.setCurrentRow(i)
                self.drag=(i,point,resize,rect,rect)
                return True
        return False

    def shift_drag(self,point):
        i,start,resize,rect,_=self.drag
        d=point-start
        new=QRectF(rect)
        if resize:
            new.setWidth(max(6,rect.width()+d.x()))
            new.setHeight(max(6,rect.height()+d.y()))
        else:
            new.moveTo(max(0,rect.x()+d.x()),max(0,rect.y()+d.y()))
        self.drag=(i,start,resize,rect,new)
        self.viewport().update()
