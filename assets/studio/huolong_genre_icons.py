"""Huolong-family genre marks: shared dragon silhouette, distinct details/colors."""

from functools import lru_cache
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
_VARIANTS = {'': ('#1766EF', '#2BDDBF', '#B65BE8', 'M12 9 13 4Q14 2 15 4L15 8M17 8 18 3Q20 2 20 4L19 10', '<rect x="15" y="15" width="2" height="2" rx=".4"/><rect x="18" y="15" width="2" height="2" rx=".4"/><rect x="15" y="18" width="2" height="2" rx=".4"/><rect x="18" y="18" width="2" height="2" rx=".4"/>'), '1': ('#6743CD', '#5999F0', '#DC62CC', 'M12 9 11 3 15 7M17 8 20 2 20 10', '<path d="m17.5 14 .9 2.4 2.6 1.1-2.6 1-.9 2.5-1-2.5-2.5-1 2.5-1.1z"/>'), '2': ('#087AA8', '#38CFC0', '#6878E8', 'M12 9 13 4 15 4 15 8M17 8 18 4 20 4 19 10', '<path d="M15 20v-5h3v5m0-3h2v3" fill="none"/><path d="M16 16h1m-1 2h1m-3 2h7" fill="none"/>'), '3': ('#BD712B', '#F0BC68', '#DC818A', 'M12 9 11 5 15 6M17 8 21 5 19 11', '<path d="m14.5 16 3-2 3 2m-5.5 0h5m-4.5 1v3m4-3v3m-4.5 0h5" fill="none"/>'), '4': ('#AF4288', '#EE8DAD', '#A779DB', 'M12 9Q10 3 13 4L15 8M17 8Q18 2 20 4L19 10', '<path d="M17.5 20.5 14.8 18Q13.5 15 16 15q1 0 1.5 1 1-2 2.6-.6 1.4 1.4-.2 2.8z"/>'), '5': ('#354CB6', '#8B80DE', '#4CBACB', 'M12 9 12 4 15 7M17 8 20 3 19 10', '<circle cx="17" cy="17" r="2.1" fill="none"/><path d="m18.6 18.6 2 2" fill="none"/>')}

def genre_svg(key, disabled=False):
    first, second, third, horns, symbol = _VARIANTS.get(key, _VARIANTS[''])
    if disabled:
        first, second, third = ('#526171', '#7A8898', '#647181')
    return f"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 24 24\">\n      <defs><linearGradient id=\"g\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\">\n        <stop stop-color=\"{first}\"/><stop offset=\".52\" stop-color=\"{second}\"/>\n        <stop offset=\"1\" stop-color=\"{third}\"/>\n      </linearGradient></defs>\n      <rect x=\".75\" y=\".75\" width=\"22.5\" height=\"22.5\" rx=\"6.2\" fill=\"url(#g)\"/>\n      <path d=\"{horns}\" fill=\"{third}\" stroke=\"#202337\" stroke-width=\"1.1\" stroke-linejoin=\"round\"/>\n      <path d=\"M10 21 12 15H5q-1.6 0-1-1.8l1-2.3q.6-1.4 2-1.4H10l1-1.6q.8-1.5 2.5-1.5H17q2.4 0 1.6 2.6l-1.5 4.7-2.2 7.3\" fill=\"#FFFFFF\" stroke=\"#202337\" stroke-width=\"1.2\" stroke-linejoin=\"round\"/>\n      <path d=\"m13.2 9.5-.8 2.5m3.6-2.5-.8 2.5m-8.6-.8-.4 1.1\" fill=\"none\" stroke=\"#202337\" stroke-width=\"1.8\" stroke-linecap=\"round\"/>\n      <circle cx=\"17.7\" cy=\"17.7\" r=\"4.3\" fill=\"{first}\" stroke=\"#FFFFFF\" stroke-opacity=\".45\" stroke-width=\".6\"/>\n      <g fill=\"#FFFFFF\" stroke=\"#FFFFFF\" stroke-width=\"1\" stroke-linecap=\"round\" stroke-linejoin=\"round\">{symbol}</g>\n    </svg>"

@lru_cache(maxsize=12)
def _renderer(key, disabled):
    return QSvgRenderer(QByteArray(genre_svg(key, disabled).encode('utf8')))

class _GenreIcon(QIconEngine):
    def __init__(self, key):
        super().__init__()
        self.genre = key

    def clone(self):
        return _GenreIcon(self.genre)

    def isNull(self):
        return False

    def key(self):
        return 'RinachiHuolongGenre'

    def paint(self, painter, rect, mode, state):
        _renderer(self.genre, mode == QIcon.Disabled).render(painter, QRectF(rect))

    def pixmap(self, size, mode, state):
        pixmap = QPixmap(size)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        self.paint(painter, pixmap.rect(), mode, state)
        painter.end()
        return pixmap

@lru_cache(maxsize=6)
def huolong_genre_icon(key):
    if key in _VARIANTS:
        return QIcon(_GenreIcon(key))
    return QIcon(_GenreIcon(''))
