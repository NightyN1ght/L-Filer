from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_PX = 64


def colorize_svg(svg: str, color: str) -> str:
    """Remplace `currentColor` par une vraie couleur (l'icône suit ainsi le thème)."""
    return svg.replace("currentColor", color)


def _blank(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    return pixmap


def _svg_pixmap(svg: str, color: str, size: int) -> QPixmap | None:
    renderer = QSvgRenderer(QByteArray(colorize_svg(svg, color).encode("utf-8")))
    if not renderer.isValid():
        return None
    pixmap = _blank(size)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def _badge_pixmap(letter: str, background: str, foreground: str, size: int) -> QPixmap:
    """Pastille arrondie avec une lettre : icône de secours."""
    pixmap = _blank(size)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(background))
    margin = size * 0.1
    box = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
    painter.drawRoundedRect(box, size * 0.2, size * 0.2)
    font = QFont()
    font.setBold(True)
    font.setPixelSize(int(size * 0.5))
    painter.setFont(font)
    painter.setPen(QColor(foreground))
    painter.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, letter)
    painter.end()
    return pixmap


def render_icon(
    path: Path | None, label: str, tokens: dict[str, str], size: int = ICON_PX
) -> QIcon:
    """Icône d'un module : fichier SVG/PNG si possible, sinon pastille avec la 1re lettre."""
    text = tokens.get("text", "#e6e6e6")
    accent = tokens.get("accent", "#4f8cff")
    accent_text = tokens.get("accent_text", "#ffffff")

    normal: QPixmap | None = None
    selected: QPixmap | None = None
    if path is not None:
        if path.suffix.lower() == ".svg":
            try:
                svg = path.read_text(encoding="utf-8")
            except (OSError, ValueError):
                svg = ""
            if svg:
                normal = _svg_pixmap(svg, text, size)
                selected = _svg_pixmap(svg, accent_text, size)
        else:
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                normal = selected = pixmap.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )

    if normal is None or selected is None:
        letter = (label.strip()[:1] or "?").upper()
        normal = _badge_pixmap(letter, accent, accent_text, size)
        selected = _badge_pixmap(letter, accent_text, accent, size)

    icon = QIcon()
    icon.addPixmap(normal, QIcon.Mode.Normal)
    icon.addPixmap(selected, QIcon.Mode.Selected)
    return icon