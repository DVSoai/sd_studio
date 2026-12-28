"""Editor parameters should not consume page scrolling."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSlider, QSpinBox, QDoubleSpinBox, QStyle, QStyleOptionSlider


class _FocusedWheel:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class Number(_FocusedWheel, QDoubleSpinBox):
    pass


class Integer(_FocusedWheel, QSpinBox):
    pass


class DragSlider(QSlider):
    def wheelEvent(self, event):
        event.ignore()


class SeekSlider(DragSlider):
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            option = QStyleOptionSlider()
            self.initStyleOption(option)
            style = self.style()
            handle = style.subControlRect(QStyle.CC_Slider, option, QStyle.SC_SliderHandle, self)
            if not handle.contains(event.position().toPoint()):
                span = max(1, self.width() - handle.width())
                self.setValue(QStyle.sliderValueFromPosition(self.minimum(), self.maximum(),
                              round(event.position().x() - handle.width()/2), span, option.upsideDown))
        super().mousePressEvent(event)
