"""Render the bundled platform artwork to PNG for the WinForms toolbar.

The input files are bundled in assets/studio. Running SD Studio does not
depend on an installed Rinachi application.
"""

from pathlib import Path
import importlib.util

from PySide6.QtCore import Qt, QSize, QByteArray
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "assets" / "studio" / "desktop" / "features" / "download"
PLATFORMS = MEDIA / "assets" / "platforms"
EXPANDED = MEDIA / "expanded" / "assets" / "icons"
OUTPUT = ROOT / "assets" / "platform-icons"
BASE_ICONS = ROOT / "assets" / "studio" / "desktop" / "assets" / "icons"
SOURCES = {
    "Hongguo": PLATFORMS / "hongguo.webp",
    "Huolong": PLATFORMS / "huolong.png",
    "MangoTV": EXPANDED / "official-mango.png",
    "WeTV": EXPANDED / "official-wetv.svg",
    "iQIYI": EXPANDED / "official-iqiyi.png",
    "DramaBox": PLATFORMS / "dramabos.svg",
    "Anime": PLATFORMS / "tencent-video.svg",
    "Phim truyền hình": EXPANDED / "source-tv.svg",
    "Douyin": PLATFORMS / "douyin.svg",
    "BiliBili": PLATFORMS / "bilibili.svg",
    "Xiaohongshu": PLATFORMS / "xiaohongshu.svg",
}
ACTIONS = {
    "Tải qua link": "link.svg",
    "Tìm kiếm": "search.svg",
    "Nhật ký": "guide.svg",
    "download": "download-action.svg",
    "plus": "add.svg",
    "previous": "previous.svg",
    "next": "next.svg",
    "refresh": "refresh.svg",
}


def render(source: Path) -> QImage:
    image = QImage(96, 96, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    if source.suffix == ".svg":
        renderer = QSvgRenderer(str(source))
        if not renderer.isValid():
            raise ValueError(f"Invalid SVG: {source}")
        renderer.render(painter)
    else:
        original = QImage(str(source))
        if original.isNull():
            raise ValueError(f"Cannot read image: {source}")
        scaled = original.scaled(QSize(96, 96), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        painter.drawImage((96 - scaled.width()) // 2, (96 - scaled.height()) // 2, scaled)
    painter.end()
    return image


def render_genre(svg: str) -> QImage:
    image = QImage(96, 96, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid():
        raise ValueError("Invalid HuoLong genre icon")
    renderer.render(painter)
    painter.end()
    return image


if __name__ == "__main__":
    app = QGuiApplication([])
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, path in SOURCES.items():
        if not render(path).save(str(OUTPUT / (name + ".png"))):
            raise IOError(f"Could not save {name}")
    for name, file in ACTIONS.items():
        if not render(BASE_ICONS / file).save(str(OUTPUT / (name + ".png"))):
            raise IOError(f"Could not save {name}")
    source = ROOT / "assets" / "studio" / "huolong_genre_icons.py"
    spec = importlib.util.spec_from_file_location("studio_huolong_genres", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for key in ("", "1", "2", "3", "4", "5"):
        if not render_genre(module.genre_svg(key)).save(str(OUTPUT / ("HuoGenre-" + (key or "all") + ".png"))):
            raise IOError(f"Could not save HuoLong genre {key}")
    print(f"Rendered {len(SOURCES)} platform, {len(ACTIONS)} action, and 6 HuoLong genre icons")
