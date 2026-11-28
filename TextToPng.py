"""
Text to PNG — A PyQt6 GUI application for creating styled text images.

Architecture:
  TextWindow  — hosts the QTextEdit rich-text editor (separate window).
  MainWindow  — tool window with all formatting controls and export logic.
  Both windows are linked via _sibling references and kept in sync.
  TransparentPreview — frameless always-on-top window showing the exact
                       transparent PNG that would be exported, updated live.

Data flow:
  User edits text in TextWindow → cursor/selection signals fire →
  MainWindow._update_format_from_cursor() syncs toolbar state.

  User clicks a control → signal fires → _apply_* method modifies
  the QTextDocument via QTextCursor/QTextCharFormat.
"""

import sys
import os
import subprocess
import json

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QTextEdit, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QComboBox, QPushButton, QLabel, QColorDialog,
    QDoubleSpinBox, QCheckBox, QRadioButton,
    QFileDialog, QMessageBox, QFrame, QScrollArea, QSizePolicy, QLayout,
    QStyledItemDelegate, QStyleOptionViewItem, QMenu
)
from PyQt6.QtGui import (
    QFont, QTextCharFormat, QTextBlockFormat, QTextCursor, QColor, QPen,
    QFontDatabase, QImage, QPainter, QPixmap, QIcon, QGuiApplication
)
from PyQt6.QtCore import Qt, QRect, QRectF, QSize, QPoint, QEvent, QTimer
import strings as _s


class FlowLayout(QLayout):
    """Custom QLayout that arranges widgets in a wrapping horizontal flow, similar to CSS flexbox wrap."""
    def __init__(self, parent=None, spacing=-1, margin=-1):
        super().__init__(parent)
        if margin >= 0:
            self.setContentsMargins(margin, margin, margin, margin)
        self._spacing = spacing
        self._items = []

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), test=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, test=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize(0, 0)
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect, test):
        """Core layout engine. Positions items left-to-right, wrapping to new rows
        when width is exceeded. If test=True, calculates height without positioning."""
        margins = self.contentsMargins()
        effective = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x = effective.x()
        y = effective.y()
        line_height = 0
        spacing = self._spacing if self._spacing >= 0 else self.spacing()
        line_items = []

        for item in self._items:
            wid = item.widget()
            space_x = spacing
            space_y = spacing
            if wid:
                if spacing < 0:
                    space_x = wid.style().layoutSpacing(
                        QSizePolicy.ControlType.PushButton, QSizePolicy.ControlType.PushButton,
                        Qt.Orientation.Horizontal
                    )
                    space_y = wid.style().layoutSpacing(
                        QSizePolicy.ControlType.PushButton, QSizePolicy.ControlType.PushButton,
                        Qt.Orientation.Vertical
                    )

            next_x = x + item.sizeHint().width() + space_x
            if next_x - space_x > effective.right() + 1 and line_height > 0:
                if not test:
                    for li, lx in line_items:
                        offset = (line_height - li.sizeHint().height()) // 2
                        li.setGeometry(QRect(QPoint(lx, y + offset), li.sizeHint()))
                x = effective.x()
                y = y + line_height + space_y
                next_x = x + item.sizeHint().width() + space_x
                line_height = 0
                line_items = []

            line_items.append((item, x))
            x = next_x
            line_height = max(line_height, item.sizeHint().height())

        if not test:
            for li, lx in line_items:
                offset = (line_height - li.sizeHint().height()) // 2
                li.setGeometry(QRect(QPoint(lx, y + offset), li.sizeHint()))

        return y + line_height - rect.y() + margins.bottom()


class Ruler(QWidget):
    """Thin ruler painted along the editor's edges, showing pixel ticks and the
    measured size of the visible writing area (the QTextEdit viewport).

    The writing-area region is highlighted and its end is marked with a bold
    boundary line plus a size label, making the actual area clearly visible."""

    TICK_STEP = 10
    LABEL_STEP = 50

    def __init__(self, orientation, parent=None):
        super().__init__(parent)
        self._orientation = orientation
        self._measured = 0
        if orientation == Qt.Orientation.Horizontal:
            self.setFixedHeight(20)
        else:
            self.setFixedWidth(20)

    def set_measured_size(self, px):
        """Store the actual viewport size (px) to display as the final label."""
        self._measured = max(0, px)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        horizontal = self._orientation == Qt.Orientation.Horizontal
        length = self.width() if horizontal else self.height()
        painter.fillRect(self.rect(), QColor("#e8e8e8"))
        painter.setPen(QPen(QColor("#bbbbbb"), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))

        measured = min(self._measured, length)

        # Highlight the actual writing-area region.
        highlight = QColor("#bcd9f0")
        if horizontal:
            painter.fillRect(QRect(0, 0, measured, self.height()), highlight)
        else:
            painter.fillRect(QRect(0, 0, self.width(), measured), highlight)

        font = self.font()
        font.setPointSize(7)
        painter.setFont(font)
        tick_pen = QPen(QColor("#666666"), 1)
        label_color = QColor("#444444")

        if horizontal:
            for x in range(0, measured, self.TICK_STEP):
                painter.setPen(tick_pen)
                if x % self.LABEL_STEP == 0:
                    painter.drawLine(x, self.height() - 12, x, self.height())
                    painter.setPen(label_color)
                    painter.drawText(x + 2, 10, f"{x}")
                else:
                    painter.drawLine(x, self.height() - 7, x, self.height())
        else:
            for y in range(0, measured, self.TICK_STEP):
                painter.setPen(tick_pen)
                if y % self.LABEL_STEP == 0:
                    painter.drawLine(self.width() - 12, y, self.width(), y)
                    painter.setPen(label_color)
                    painter.drawText(3, y + 8, f"{y}")
                else:
                    painter.drawLine(self.width() - 7, y, self.width(), y)

        # Bold boundary line marking the end of the writing area.
        painter.setPen(QPen(QColor("#0078D4"), 2))
        if horizontal:
            painter.drawLine(measured, 0, measured, self.height())
        else:
            painter.drawLine(0, measured, self.width(), measured)

        # Prominent size label at the end of the highlighted region.
        font.setBold(True)
        font.setPointSize(8)
        painter.setFont(font)
        text = f"{self._measured} px"
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text)
        th = fm.height()
        label_bg = QColor("#0078D4")
        if horizontal:
            x0 = min(max(0, measured - tw - 8), self.width() - tw - 8)
            y0 = max(0, (self.height() - th) // 2 - 1)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(label_bg)
            painter.drawRoundedRect(QRect(x0, y0, tw + 8, th), 3, 3)
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(x0 + 4, y0 + fm.ascent() + 1, text)
        else:
            # Vertical ruler: draw the size label rotated, reading top-to-bottom,
            # so it is never truncated by the ruler's narrow width.
            painter.save()
            pad = 6
            w_box = tw + pad
            bx = max(0, self.width())
            by = min(max(0, measured - w_box - 2), self.height() - w_box - 2)
            painter.translate(bx, by)
            painter.rotate(90)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(label_bg)
            painter.drawRoundedRect(0, 0, w_box, th, 3, 3)
            painter.setPen(Qt.GlobalColor.white)
            painter.drawText(0, th - fm.descent() - 1, text)
            painter.restore()


class TextWindow(QWidget):
    """Separate window hosting the rich-text editor. Cannot be closed independently — MainWindow controls its lifecycle."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Text to PNG - Editor")
        self.setWindowFlags(
            self.windowFlags()
            & ~Qt.WindowType.WindowCloseButtonHint
            & ~Qt.WindowType.WindowMinimizeButtonHint
        )
        self.resize(800, 600)
        self.setMinimumSize(20, 20)

        self._allow_close = False

        screen = QGuiApplication.primaryScreen()
        if screen:
            max_rect = screen.virtualGeometry()
            self.setMaximumSize(max_rect.width(), max_rect.height())

        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.text_edit = TextEdit()
        self.text_edit.setAcceptRichText(True)
        self.text_edit.setUndoRedoEnabled(True)
        self.text_edit.setFont(QFont("Arial", 24))
        self.text_edit.setTextColor(QColor("#000000"))
        self.text_edit.document().setDefaultFont(QFont("Arial", 24))
        self.text_edit.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)

        self.h_ruler = Ruler(Qt.Orientation.Horizontal)
        self.v_ruler = Ruler(Qt.Orientation.Vertical)
        self.corner = QWidget()
        self.corner.setFixedSize(20, 20)
        self.corner.setStyleSheet("background-color: #f0f0f0;")

        layout.addWidget(self.corner, 0, 0)
        layout.addWidget(self.h_ruler, 0, 1)
        layout.addWidget(self.v_ruler, 1, 0)
        layout.addWidget(self.text_edit, 1, 1)

    def set_rulers_visible(self, visible):
        """Show or hide the pixel rulers (and the corner widget)."""
        self.h_ruler.setVisible(visible)
        self.v_ruler.setVisible(visible)
        self.corner.setVisible(visible)

    def closeEvent(self, e):
        if self._allow_close:
            super().closeEvent(e)
        else:
            e.ignore()

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        self.text_edit.setFocus()


class FontPreviewLabel(QLabel):
    """Label that displays 'Aa. Lorem ipsum' in the currently selected font as a live preview."""
    def __init__(self, parent=None):
        super().__init__("Aa. Lorem ipsum", parent)
        self._font = QFont("Arial", 18)
        self.setFont(self._font)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def update_font(self, family: str):
        self._font.setFamily(family)
        self.setFont(self._font)


class FontListDelegate(QStyledItemDelegate):
    """Custom delegate that renders each font combo item in its own typeface. Separator items are drawn as a black horizontal line."""
    def paint(self, painter, option, index):
        family = index.data(Qt.ItemDataRole.DisplayRole)
        if family:
            opt = QStyleOptionViewItem(option)
            opt.font = QFont(option.font)
            opt.font.setFamily(family)
            super().paint(painter, opt, index)
        else:
            super().paint(painter, option, index)
            painter.save()
            painter.setPen(QPen(Qt.GlobalColor.black, 2))
            y = option.rect.top() + option.rect.height() // 2
            painter.drawLine(option.rect.left() + 4, y, option.rect.right() - 4, y)
            painter.restore()


class SpinMinusPlus(QWidget):
    """Reusable [-][editable combo][+] widget for numeric parameters (size, spacing, padding, line height)."""
    def __init__(self, label, values, default, vmin, vmax, step=1.0, parent=None):
        super().__init__(parent)
        self.vmin = vmin
        self.vmax = vmax
        self.step = step
        self._callback = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.lbl = QLabel(label)
        self.lbl.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.lbl)

        self.btn_m = QPushButton("-")
        self.btn_m.setFixedWidth(24)
        layout.addWidget(self.btn_m)

        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.addItems([str(v) for v in values])
        self.combo.setCurrentText(str(default))
        self.combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.combo)

        self.btn_p = QPushButton("+")
        self.btn_p.setFixedWidth(24)
        layout.addWidget(self.btn_p)

        self.btn_m.clicked.connect(self._decrement)
        self.btn_p.clicked.connect(self._increment)
        self.combo.activated.connect(self._on_change)
        self.combo.lineEdit().editingFinished.connect(self._on_change)

    def set_callback(self, fn):
        self._callback = fn

    def set_label(self, text):
        self.lbl.setText(text)

    def value(self):
        try:
            return float(self.combo.currentText())
        except ValueError:
            return self.vmin

    def set_value(self, v):
        s = str(int(v)) if v == int(v) else str(round(v, 2))
        self.combo.setCurrentText(s)

    def _increment(self):
        v = min(self.vmax, round(self.value() + self.step, 2))
        self.set_value(v)
        self._on_change()

    def _decrement(self):
        v = max(self.vmin, round(self.value() - self.step, 2))
        self.set_value(v)
        self._on_change()

    def _on_change(self):
        if self._callback:
            self._callback()


class TextEdit(QTextEdit):
    """Subclass of QTextEdit reserved for future customization."""
    def __init__(self, parent=None):
        super().__init__(parent)


class TransparentPreview(QWidget):
    """Frameless, always-on-top window that shows the exact transparent PNG
    that would be exported. The widget size equals the exported image size and
    the QImage is painted 1:1, with no scaling. It can be dragged anywhere; it
    closes with Esc, right-click or the small X shown while hovering."""

    def __init__(self, on_closed=None):
        super().__init__(None)
        self._on_closed = on_closed
        self._image = None
        self._drag_pos = None
        self._hover = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

    def set_image(self, image):
        """Replaces the displayed image, resizing the window to match it exactly."""
        if image is None:
            return
        self._image = image.copy()
        size = self._image.size()
        size.setWidth(max(1, size.width()))
        size.setHeight(max(1, size.height()))
        if self.size() != size:
            pos = self.pos()
            self.setFixedSize(size)
            self.move(pos)
        self.update()

    def _close_rect(self):
        """Top-right hover control; not painted unless the mouse is inside."""
        return QRect(self.width() - 22, 4, 18, 18)

    def paintEvent(self, event):
        if self._image is None:
            return
        painter = QPainter(self)
        # Source replaces the widget buffer with the exported ARGB image,
        # preserving every alpha value (including fully transparent pixels).
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.drawImage(0, 0, self._image)
        if self._hover:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            r = self._close_rect()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 170))
            painter.drawRoundedRect(r, 4, 4)
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawLine(r.left() + 5, r.top() + 5, r.right() - 5, r.bottom() - 5)
            painter.drawLine(r.right() - 5, r.top() + 5, r.left() + 5, r.bottom() - 5)
        painter.end()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        point = event.position().toPoint()
        if event.button() == Qt.MouseButton.LeftButton and self._close_rect().contains(point):
            self.close()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = None
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        action = menu.addAction(_s.tr("chiudi_anteprima"))
        if menu.exec(event.globalPos()) == action:
            self.close()

    def closeEvent(self, event):
        if self._on_closed is not None:
            self._on_closed()
        super().closeEvent(event)


class MainWindow(QMainWindow):
    """Central controller. Builds the toolbar UI, connects signals, handles formatting, save/load, and PNG export."""

    def __init__(self):
        """Creates TextWindow, builds UI, connects signals, loads placeholder text, syncs toolbar to cursor format."""
        super().__init__()
        self.setWindowTitle("Text to PNG")
        self.resize(585, 350)
        self.setMinimumSize(300, 200)

        self._sibling = None

        # Persistent color state shared between color dialogs and rendering.
        self.cfg = {
            "fg": QColor("#000000"),
            "bg": QColor("#ffffff"),
            "highlight_bg": QColor("#ffff00"),
            "outline_color": QColor("#000000"),
            "png_bg": QColor("#ffffff"),
        }

        # Re-entrancy guard: prevents _update_format_from_cursor from running
        # while we are programmatically modifying formats (avoids feedback loops).
        self._in_format_change = False

        self.text_window = TextWindow()
        # _sibling keeps a reference to TextWindow so MainWindow.__del__
        # can cleanly hide it when the toolbar window is closed.
        self._sibling = self.text_window

        # Rulers display the size the exported PNG will have, which depends on
        # the editor geometry and padding only (not on the text content), so it
        # is refreshed instantly on viewport resize.
        self.text_window.text_edit.viewport().installEventFilter(self)
        self._ruler_timer = QTimer(self)
        self._ruler_timer.setSingleShot(True)
        self._ruler_timer.setInterval(150)
        self._ruler_timer.timeout.connect(self._update_ruler_sizes)

        # Live transparent preview: reuses the exact export renderer, debounced
        # so rapid typing does not trigger a re-render on every keystroke.
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(80)
        self._preview_timer.timeout.connect(self._refresh_preview)
        self._preview_window = None
        self._preview_pos = None

        self.setParent(self.text_window)
        self.setWindowFlags(
            Qt.WindowType.Tool
        )

        self._build_ui()
        self._connect_signals()
        self._load_initial_text()
        self._update_format_from_cursor()
        self._schedule_ruler_update()

        if self._custom_families:
            self.font_combo.blockSignals(True)
            self.font_combo.setCurrentIndex(0)
            self.font_combo.blockSignals(False)
            self._on_font_changed(self.font_combo.currentText())

        self.text_window.show()
        self.show()

    def closeEvent(self, e):
        self._close_preview()
        if self._sibling:
            self._sibling._allow_close = True
            self._sibling.close()
        super().closeEvent(e)

    def changeEvent(self, e):
        if e.type() == QEvent.Type.WindowStateChange:
            if self._sibling:
                if self.isMinimized():
                    self._sibling.showMinimized()
                elif self.isMaximized():
                    self._sibling.showMaximized()
                else:
                    self._sibling.showNormal()
        super().changeEvent(e)

    def _on_language_changed(self):
        code = self.lang_combo.currentData()
        _s.set_language(code)
        self._retranslate_ui()

    def _retranslate_ui(self):
        self.font_label.setText(_s.tr("font"))
        self.lang_label.setText(_s.tr("lingua_interfaccia"))
        self.label_sfondo.setText(_s.tr("label_sfondo"))
        self.bg_transparent.setText(_s.tr("trasparente"))
        self.bg_color.setText(_s.tr("colore_sfondo"))
        self.btn_scegli_sfondo.setText(_s.tr("scegli_sfondo"))
        self.btn_salva.setText(_s.tr("salva_json"))
        self.btn_carica.setText(_s.tr("carica_json"))
        self.btn_esporta.setText(_s.tr("esporta_png_btn"))
        self.btn_anteprima.setText(_s.tr("anteprima_png_trasparente"))
        self.btn_text_color.setText(_s.tr("btn_colore_testo"))
        self.btn_highlight.setText(_s.tr("btn_evidenziazione"))
        self.chk_outline.setText(_s.tr("chk_outline"))
        self.btn_outline_color.setText(_s.tr("btn_colore_contorno"))
        self.size_ctrl.set_label(_s.tr("dim"))
        self.line_height_ctrl.set_label(_s.tr("interlinea"))
        self.spacing_ctrl.set_label(_s.tr("spaziatura"))
        self.pad_x_ctrl.set_label(_s.tr("pad_x"))
        self.pad_y_ctrl.set_label(_s.tr("pad_y"))
        self.chk_rulers.setText(_s.tr("mostra_righelli"))
        self.align_label.setText(_s.tr("allinea"))
        current_align = self.align_combo.currentData()
        self.align_combo.blockSignals(True)
        self.align_combo.clear()
        for key in ("left", "center", "right", "justify"):
            self.align_combo.addItem(_s.tr(f"align_{key}"), key)
        idx = self.align_combo.findData(current_align)
        if idx >= 0:
            self.align_combo.setCurrentIndex(idx)
        self.align_combo.blockSignals(False)

    def _make_color_icon(self, color, size=16):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setPen(QPen(Qt.GlobalColor.black, 1))
        p.setBrush(color)
        p.drawRect(1, 1, size - 2, size - 2)
        p.end()
        return QIcon(pixmap)

    def _update_color_button(self, btn, color):
        btn.setIcon(self._make_color_icon(color))
        btn.setIconSize(QSize(16, 16))

    def _make_save_icon(self, size=16):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setPen(QPen(Qt.GlobalColor.black, 1))
        p.setBrush(Qt.GlobalColor.white)
        p.drawRect(2, 1, size - 5, size - 2)
        p.setBrush(Qt.GlobalColor.black)
        p.drawRect(size // 2 - 1, 1, 3, 4)
        p.drawRect(4, size - 6, size - 8, 3)
        p.end()
        return QIcon(pixmap)

    def _make_load_icon(self, size=16):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setPen(QPen(Qt.GlobalColor.black, 1))
        p.setBrush(Qt.GlobalColor.white)
        p.drawRect(1, 4, size - 2, size - 5)
        p.setBrush(Qt.GlobalColor.white)
        p.drawRect(1, 2, 6, 3)
        p.end()
        return QIcon(pixmap)

    def _make_export_icon(self, size=16):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setPen(QPen(Qt.GlobalColor.black, 1))
        p.setBrush(Qt.GlobalColor.white)
        p.drawRect(1, 1, size - 2, size - 2)
        p.setBrush(Qt.GlobalColor.green)
        p.drawEllipse(5, 5, 3, 3)
        p.setBrush(Qt.GlobalColor.blue)
        points = [QPoint(1, size - 2), QPoint(5, 9), QPoint(9, size - 2)]
        p.drawPolygon(*points)
        p.end()
        return QIcon(pixmap)

    # ── UI BUILD ──────────────────────────────────────────────

    def _build_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setCentralWidget(scroll)

        content = QWidget()
        main_layout = QVBoxLayout(content)
        main_layout.setContentsMargins(5, 5, 5, 5)
        main_layout.setSpacing(3)

        def _add_sep():
            sep = QFrame()
            sep.setFrameShape(QFrame.Shape.HLine)
            sep.setFrameShadow(QFrame.Shadow.Sunken)
            main_layout.addWidget(sep)

        # 1. FONT BAR
        font_bar = self._build_font_bar()
        main_layout.addWidget(font_bar)

        _add_sep()

        # 2. EFFECTS BAR
        effects_bar = self._build_effects_bar()
        main_layout.addWidget(effects_bar)

        _add_sep()

        # 3. LAYOUT BAR
        layout_bar = self._build_layout_bar()
        main_layout.addWidget(layout_bar)

        _add_sep()

        # 4. SPACING BAR
        spacing_bar = self._build_spacing_bar()
        main_layout.addWidget(spacing_bar)

        _add_sep()

        # 5. BOTTOM BAR
        bottom_bar = self._build_bottom_bar()
        main_layout.addWidget(bottom_bar)

        scroll.setWidget(content)

    def _load_custom_fonts(self):
        custom_families = []
        font_dir = os.path.join(os.path.dirname(__file__), "fonts")
        if not os.path.isdir(font_dir):
            return custom_families
        seen = set()
        for root, _dirs, files in os.walk(font_dir):
            for fname in sorted(files):
                if fname.lower().endswith(('.ttf', '.otf', '.woff', '.woff2')):
                    path = os.path.join(root, fname)
                    font_id = QFontDatabase.addApplicationFont(path)
                    if font_id >= 0:
                        for fam in QFontDatabase.applicationFontFamilies(font_id):
                            if fam not in seen:
                                seen.add(fam)
                                custom_families.append(fam)
        return custom_families

    def _build_font_bar(self):
        bar = QWidget()
        layout = FlowLayout(bar, spacing=4, margin=4)

        self.font_label = QLabel(_s.tr("font"))
        self.font_label.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.font_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.font_label)

        self.font_combo = QComboBox()
        self.font_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._custom_families = self._load_custom_fonts()
        for fam in self._custom_families:
            self.font_combo.addItem(fam)
        if self._custom_families:
            self.font_combo.insertSeparator(len(self._custom_families))

        for fam in QFontDatabase.families():
            if fam not in self._custom_families:
                self.font_combo.addItem(fam)

        if self._custom_families:
            self.font_combo.setCurrentIndex(0)
        else:
            idx = self.font_combo.findText("Arial")
            if idx >= 0:
                self.font_combo.setCurrentIndex(idx)

        self.font_combo.setItemDelegate(FontListDelegate(self.font_combo))
        layout.addWidget(self.font_combo)

        self.font_preview = FontPreviewLabel()
        layout.addWidget(self.font_preview)

        self.size_ctrl = SpinMinusPlus(_s.tr("dim"), list(range(10, 81, 5)), 24, 1, 200, 1)
        layout.addWidget(self.size_ctrl)

        self._add_separator(layout)

        self.lang_label = QLabel(_s.tr("lingua_interfaccia"))
        self.lang_label.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.lang_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.lang_label)

        self.lang_combo = QComboBox()
        for code, name in _s.LANG_NAMES.items():
            self.lang_combo.addItem(name, code)
        self.lang_combo.setCurrentText(_s.LANG_NAMES[_s._current_lang])
        self.lang_combo.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)
        layout.addWidget(self.lang_combo)

        return bar

    def _build_effects_bar(self):
        bar = QWidget()
        layout = FlowLayout(bar, spacing=4, margin=4)

        # Formatting buttons group
        fmt_group = QWidget()
        fmt_layout = QHBoxLayout(fmt_group)
        fmt_layout.setContentsMargins(0, 0, 0, 0)
        fmt_layout.setSpacing(2)

        self.btn_bold = QPushButton("B")
        self.btn_bold.setCheckable(True)
        self.btn_bold.setFixedWidth(24)
        self.btn_bold.setStyleSheet("font-weight: bold;")
        fmt_layout.addWidget(self.btn_bold)

        self.btn_italic = QPushButton("I")
        self.btn_italic.setCheckable(True)
        self.btn_italic.setFixedWidth(24)
        self.btn_italic.setStyleSheet("font-style: italic;")
        fmt_layout.addWidget(self.btn_italic)

        self.btn_underline = QPushButton("U")
        self.btn_underline.setCheckable(True)
        self.btn_underline.setFixedWidth(24)
        self.btn_underline.setStyleSheet("text-decoration: underline;")
        fmt_layout.addWidget(self.btn_underline)

        self.btn_strike = QPushButton("S")
        self.btn_strike.setCheckable(True)
        self.btn_strike.setFixedWidth(24)
        self.btn_strike.setStyleSheet("text-decoration: line-through;")
        fmt_layout.addWidget(self.btn_strike)

        self.btn_upper = QPushButton("AA")
        self.btn_upper.setFixedWidth(30)
        self.btn_upper.setStyleSheet("font-weight: bold; font-size: 14px;")
        fmt_layout.addWidget(self.btn_upper)

        self.btn_lower = QPushButton("aa")
        self.btn_lower.setFixedWidth(30)
        self.btn_lower.setStyleSheet("font-weight: bold; font-size: 14px;")
        fmt_layout.addWidget(self.btn_lower)

        layout.addWidget(fmt_group)

        self._add_separator(layout)

        # Color buttons group
        color_group = QWidget()
        color_layout = QHBoxLayout(color_group)
        color_layout.setContentsMargins(0, 0, 0, 0)
        color_layout.setSpacing(2)

        self.btn_text_color = QPushButton(_s.tr("btn_colore_testo"))
        self.btn_text_color.setMinimumWidth(40)
        self._update_color_button(self.btn_text_color, self.cfg["fg"])
        color_layout.addWidget(self.btn_text_color)

        self.btn_highlight = QPushButton(_s.tr("btn_evidenziazione"))
        self.btn_highlight.setMinimumWidth(60)
        self._update_color_button(self.btn_highlight, self.cfg["highlight_bg"])
        color_layout.addWidget(self.btn_highlight)

        layout.addWidget(color_group)

        self._add_separator(layout)

        # Outline group
        outline_group = QWidget()
        outline_layout = QHBoxLayout(outline_group)
        outline_layout.setContentsMargins(0, 0, 0, 0)
        outline_layout.setSpacing(2)

        self.chk_outline = QCheckBox(_s.tr("chk_outline"))
        outline_layout.addWidget(self.chk_outline)

        self.outline_width_spin = QDoubleSpinBox()
        self.outline_width_spin.setRange(0.5, 20.0)
        self.outline_width_spin.setValue(2.0)
        self.outline_width_spin.setSingleStep(0.5)
        self.outline_width_spin.setMinimumWidth(55)
        self.outline_width_spin.setSuffix("px")
        outline_layout.addWidget(self.outline_width_spin)

        self.btn_outline_color = QPushButton(_s.tr("btn_colore_contorno"))
        self.btn_outline_color.setMinimumWidth(40)
        self._update_color_button(self.btn_outline_color, self.cfg["outline_color"])
        outline_layout.addWidget(self.btn_outline_color)

        layout.addWidget(outline_group)

        return bar

    def _build_layout_bar(self):
        bar = QWidget()
        layout = FlowLayout(bar, spacing=4, margin=4)

        self.align_combo = QComboBox()
        for key in ("left", "center", "right", "justify"):
            self.align_combo.addItem(_s.tr(f"align_{key}"), key)
        self.align_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.align_label = QLabel(_s.tr("allinea"))
        self.align_label.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

        layout.addWidget(self.align_label)
        layout.addWidget(self.align_combo)

        self.pad_x_ctrl = SpinMinusPlus(_s.tr("pad_x"), ["0", "10", "20", "40", "60"], 20, 0, 200, 5)
        layout.addWidget(self.pad_x_ctrl)

        self.pad_y_ctrl = SpinMinusPlus(_s.tr("pad_y"), ["0", "10", "20", "40", "60"], 20, 0, 200, 5)
        layout.addWidget(self.pad_y_ctrl)

        self._add_separator(layout)

        self.chk_rulers = QCheckBox(_s.tr("mostra_righelli"))
        self.chk_rulers.setChecked(True)
        layout.addWidget(self.chk_rulers)

        return bar

    def _build_spacing_bar(self):
        bar = QWidget()
        layout = FlowLayout(bar, spacing=4, margin=4)

        self.line_height_ctrl = SpinMinusPlus(
            _s.tr("interlinea"), ["15", "50", "75", "100", "125", "150", "175", "200"], 100, 10, 200, 1
        )
        layout.addWidget(self.line_height_ctrl)

        self._add_separator(layout)

        self.spacing_ctrl = SpinMinusPlus(
            _s.tr("spaziatura"),
            ["-0.5", "-0.3", "-0.1", "0", "0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1.0"],
            0, -1.0, 20, 0.1
        )
        layout.addWidget(self.spacing_ctrl)

        return bar

    def _build_bottom_bar(self):
        bar = QWidget()
        main_layout = QVBoxLayout(bar)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(2)

        row1 = QWidget()
        layout1 = FlowLayout(row1, spacing=4, margin=0)

        self.label_sfondo = QLabel(_s.tr("label_sfondo"))
        self.label_sfondo.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.label_sfondo.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout1.addWidget(self.label_sfondo)

        self.bg_transparent = QRadioButton(_s.tr("trasparente"))
        self.bg_transparent.setChecked(True)
        layout1.addWidget(self.bg_transparent)

        self.bg_color = QRadioButton(_s.tr("colore_sfondo"))
        layout1.addWidget(self.bg_color)

        self.btn_scegli_sfondo = QPushButton(_s.tr("scegli_sfondo"))
        self._update_color_button(self.btn_scegli_sfondo, self.cfg["png_bg"])
        layout1.addWidget(self.btn_scegli_sfondo)

        main_layout.addWidget(row1)

        row2 = QWidget()
        layout2 = FlowLayout(row2, spacing=4, margin=0)

        self.btn_salva = QPushButton(_s.tr("salva_json"))
        self.btn_salva.setIcon(self._make_save_icon())
        layout2.addWidget(self.btn_salva)

        self.btn_carica = QPushButton(_s.tr("carica_json"))
        self.btn_carica.setIcon(self._make_load_icon())
        layout2.addWidget(self.btn_carica)

        self.btn_esporta = QPushButton(_s.tr("esporta_png_btn"))
        self.btn_esporta.setIcon(self._make_export_icon())
        self.btn_esporta.setStyleSheet(
            "QPushButton { background-color: #0078D4; color: white; font-weight: bold; padding: 4px 12px; }"
        )
        layout2.addWidget(self.btn_esporta)

        self.btn_anteprima = QPushButton(_s.tr("anteprima_png_trasparente"))
        self.btn_anteprima.setCheckable(True)
        self.btn_anteprima.setToolTip(_s.tr("anteprima_png_trasparente"))
        self.btn_anteprima.setStyleSheet(
            "QPushButton { background-color: #2E8B57; color: white; font-weight: bold; padding: 4px 12px; }"
            "QPushButton:checked { background-color: #1E6E43; }"
            "QPushButton:disabled { background-color: #BDBDBD; color: #757575; font-weight: normal; }"
        )
        self.btn_anteprima.setEnabled(self.bg_transparent.isChecked())
        layout2.addWidget(self.btn_anteprima)

        main_layout.addWidget(row2)

        return bar

    def _add_separator(self, layout):
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        sep.setFixedHeight(20)
        layout.addWidget(sep)

    # ── SIGNALS ───────────────────────────────────────────────

    def _connect_signals(self):
        self.font_combo.currentTextChanged.connect(self._on_font_changed)
        self.size_ctrl.set_callback(self._on_size_changed)

        self.btn_bold.clicked.connect(lambda: self._toggle_effect("bold"))
        self.btn_italic.clicked.connect(lambda: self._toggle_effect("italic"))
        self.btn_underline.clicked.connect(lambda: self._toggle_effect("underline"))
        self.btn_strike.clicked.connect(lambda: self._toggle_effect("strike"))

        self.btn_upper.clicked.connect(lambda: self._change_case("upper"))
        self.btn_lower.clicked.connect(lambda: self._change_case("lower"))

        self.btn_text_color.clicked.connect(self._pick_text_color)
        self.btn_highlight.clicked.connect(self._pick_highlight_color)

        self.chk_outline.stateChanged.connect(self._apply_outline)
        self.outline_width_spin.valueChanged.connect(self._apply_outline)
        self.btn_outline_color.clicked.connect(self._pick_outline_color)

        self.line_height_ctrl.set_callback(self._apply_line_height)
        self.align_combo.currentTextChanged.connect(self._apply_alignment)
        self.pad_x_ctrl.set_callback(self._apply_padding)
        self.pad_y_ctrl.set_callback(self._apply_padding)
        self.chk_rulers.toggled.connect(self.text_window.set_rulers_visible)

        self.spacing_ctrl.set_callback(self._apply_spacing)

        self.bg_transparent.toggled.connect(self._toggle_bg_mode)
        self.bg_color.toggled.connect(self._toggle_bg_mode)
        self.btn_scegli_sfondo.clicked.connect(self._pick_png_bg)
        self.btn_esporta.clicked.connect(self._esporta_png)
        self.btn_anteprima.toggled.connect(self._toggle_preview)

        self.btn_salva.clicked.connect(self._save_project)
        self.btn_carica.clicked.connect(self._load_project)

        self.text_window.text_edit.cursorPositionChanged.connect(self._on_cursor_moved)
        self.text_window.text_edit.selectionChanged.connect(self._on_selection_changed)

        # Live preview follows content, formatting and scroll changes.
        te = self.text_window.text_edit
        te.document().contentsChanged.connect(self._schedule_preview_update)
        te.horizontalScrollBar().valueChanged.connect(lambda *_: self._schedule_preview_update())
        te.verticalScrollBar().valueChanged.connect(lambda *_: self._schedule_preview_update())

    # ── FONT ──────────────────────────────────────────────────

    def _on_font_changed(self, family: str):
        if not family:
            return
        self.font_preview.update_font(family)
        self._apply_font_to_selection()

    def _on_size_changed(self):
        self._apply_font_to_selection()

    def _apply_font_to_selection(self):
        cursor = self.text_window.text_edit.textCursor()
        if not cursor.hasSelection():
            return
        fmt = QTextCharFormat()
        fmt.setFontFamily(self.font_combo.currentText())
        fmt.setFontPointSize(self.size_ctrl.value())
        cursor.mergeCharFormat(fmt)
        self.text_window.text_edit.setTextCursor(cursor)

    # ── EFFECTS ───────────────────────────────────────────────

    def _toggle_effect(self, effect: str):
        cursor = self.text_window.text_edit.textCursor()
        if not cursor.hasSelection():
            return
        fmt = QTextCharFormat()
        if effect == "bold":
            current = cursor.charFormat().fontWeight()
            fmt.setFontWeight(QFont.Weight.Bold if current != QFont.Weight.Bold else QFont.Weight.Normal)
        elif effect == "italic":
            current = cursor.charFormat().fontItalic()
            fmt.setFontItalic(not current)
        elif effect == "underline":
            current = cursor.charFormat().fontUnderline()
            fmt.setFontUnderline(not current)
        elif effect == "strike":
            current = cursor.charFormat().fontStrikeOut()
            fmt.setFontStrikeOut(not current)
        cursor.mergeCharFormat(fmt)
        self.text_window.text_edit.setTextCursor(cursor)

    def _change_case(self, case: str):
        cursor = self.text_window.text_edit.textCursor()
        if not cursor.hasSelection():
            return
        selected = cursor.selectedText()
        if case == "upper":
            cursor.insertText(selected.upper())
        else:
            cursor.insertText(selected.lower())
        self.text_window.text_edit.setTextCursor(cursor)

    def _pick_text_color(self):
        c = QColorDialog.getColor(self.cfg["fg"], self, _s.tr("colore_testo"))
        if c.isValid():
            self.cfg["fg"] = c
            self._update_color_button(self.btn_text_color, c)
            cursor = self.text_window.text_edit.textCursor()
            if cursor.hasSelection():
                fmt = QTextCharFormat()
                fmt.setForeground(c)
                cursor.mergeCharFormat(fmt)
                self.text_window.text_edit.setTextCursor(cursor)

    def _pick_highlight_color(self):
        c = QColorDialog.getColor(self.cfg["highlight_bg"], self, _s.tr("colore_evidenziazione"))
        if c.isValid():
            self.cfg["highlight_bg"] = c
            self._update_color_button(self.btn_highlight, c)
            cursor = self.text_window.text_edit.textCursor()
            if cursor.hasSelection():
                fmt = QTextCharFormat()
                fmt.setBackground(c)
                cursor.mergeCharFormat(fmt)
                self.text_window.text_edit.setTextCursor(cursor)

    # ── OUTLINE ───────────────────────────────────────────────

    def _apply_outline(self):
        if self._in_format_change:
            return
        cursor = self.text_window.text_edit.textCursor()
        if not cursor.hasSelection():
            return
        fmt = QTextCharFormat()
        if self.chk_outline.isChecked():
            pen = QPen(self.cfg["outline_color"], self.outline_width_spin.value())
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            fmt.setTextOutline(pen)
        else:
            fmt.setTextOutline(QPen(Qt.PenStyle.NoPen))
        cursor.mergeCharFormat(fmt)
        self.text_window.text_edit.setTextCursor(cursor)

    def _pick_outline_color(self):
        c = QColorDialog.getColor(self.cfg["outline_color"], self, _s.tr("colore_outline"))
        if c.isValid():
            self.cfg["outline_color"] = c
            self._update_color_button(self.btn_outline_color, c)
            if self.chk_outline.isChecked():
                self._apply_outline()

    # ── LAYOUT ────────────────────────────────────────────────

    def _apply_line_height(self):
        lh = int(self.line_height_ctrl.value())
        cursor = self.text_window.text_edit.textCursor()
        cursor.select(QTextCursor.SelectionType.Document)
        block_fmt = QTextBlockFormat()
        block_fmt.setLineHeight(lh, 1)
        cursor.mergeBlockFormat(block_fmt)
        self.text_window.text_edit.setTextCursor(cursor)

    def _apply_alignment(self):
        align_map = {
            "left": Qt.AlignmentFlag.AlignLeft,
            "center": Qt.AlignmentFlag.AlignCenter,
            "right": Qt.AlignmentFlag.AlignRight,
            "justify": Qt.AlignmentFlag.AlignJustify,
        }
        align = align_map.get(self.align_combo.currentData(), Qt.AlignmentFlag.AlignLeft)
        cursor = self.text_window.text_edit.textCursor()
        cursor.select(QTextCursor.SelectionType.Document)
        block_fmt = QTextBlockFormat()
        block_fmt.setAlignment(align)
        cursor.mergeBlockFormat(block_fmt)
        self.text_window.text_edit.setTextCursor(cursor)

    def _apply_padding(self):
        px = int(self.pad_x_ctrl.value())
        py = int(self.pad_y_ctrl.value())
        self.text_window.text_edit.setViewportMargins(px, py, px, py)
        self._update_ruler_sizes()

    # ── SPACING ───────────────────────────────────────────────

    def _apply_spacing(self):
        if self._in_format_change:
            return
        cursor = self.text_window.text_edit.textCursor()
        if not cursor.hasSelection():
            return
        spacing_pct = self.spacing_ctrl.value() * 100 + 100
        fmt = QTextCharFormat()
        fmt.setFontLetterSpacing(spacing_pct)
        cursor.mergeCharFormat(fmt)
        self.text_window.text_edit.setTextCursor(cursor)

    # ── FORMAT OVERRIDES (save/load helpers) ──────────────────
    # Each override dict has: start, end, font_family, size_px, bold, italic,
    # underline, strike, fg, bg, outline_color, outline_width, letter_spacing.
    # Colors stored as "#rrggbb" strings; absent keys are left unchanged on load.

    def _extract_format_overrides(self):
        """Serializes all text formatting into a list of dicts with start/end positions
        and formatting properties (font, size, bold, italic, underline, strike,
        foreground, background, outline, spacing)."""
        doc = self.text_window.text_edit.document()
        overrides = []
        block = doc.firstBlock()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                if fragment.isValid():
                    fmt = fragment.charFormat()
                    start = fragment.position()
                    length = fragment.length()
                    entry = {"start": start, "end": start + length}

                    font = fmt.font()
                    entry["font_family"] = font.family()
                    entry["font_size"] = font.pointSize()
                    entry["bold"] = font.bold()
                    entry["italic"] = font.italic()
                    entry["underline"] = font.underline()
                    entry["strike"] = font.strikeOut()

                    fg = fmt.foreground().color()
                    entry["foreground"] = fg.name()
                    if fmt.hasProperty(QTextCharFormat.Property.BackgroundBrush):
                        entry["background"] = fmt.background().color().name()

                    has_outline = fmt.hasProperty(QTextCharFormat.Property.TextOutline) and fmt.textOutline().style() != Qt.PenStyle.NoPen
                    if has_outline:
                        pen = fmt.textOutline()
                        entry["outline_color"] = pen.color().name()
                        entry["outline_width"] = pen.widthF()

                    has_spacing = fmt.hasProperty(QTextCharFormat.Property.FontLetterSpacing) and abs(fmt.fontLetterSpacing() - 100) > 0.1
                    if has_spacing:
                        entry["letter_spacing"] = round((fmt.fontLetterSpacing() - 100) / 100, 2)

                    overrides.append(entry)
                it += 1
            block = block.next()
        return overrides

    def _apply_format_overrides(self, overrides):
        """Deserializes format overrides list and applies each entry to the corresponding
        character range in the document. Used by _load_project."""
        cursor = self.text_window.text_edit.textCursor()
        for entry in overrides:
            start = entry["start"]
            end = min(entry["end"], cursor.document().characterCount() - 1)
            if start < 0 or start >= end:
                continue
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            fmt = QTextCharFormat()
            if "font_family" in entry:
                fmt.setFontFamily(entry["font_family"])
            if "font_size" in entry and entry["font_size"] > 0:
                fmt.setFontPointSize(entry["font_size"])
            if "bold" in entry:
                fmt.setFontWeight(QFont.Weight.Bold if entry["bold"] else QFont.Weight.Normal)
            if "italic" in entry:
                fmt.setFontItalic(entry["italic"])
            if "underline" in entry:
                fmt.setFontUnderline(entry["underline"])
            if "strike" in entry:
                fmt.setFontStrikeOut(entry["strike"])
            if "foreground" in entry:
                c = QColor(entry["foreground"])
                if c.isValid():
                    fmt.setForeground(c)
            if "background" in entry and entry.get("background"):
                c = QColor(entry["background"])
                if c.isValid():
                    fmt.setBackground(c)
            if "outline_color" in entry:
                pen = QPen(QColor(entry["outline_color"]), entry["outline_width"])
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                fmt.setTextOutline(pen)
            if "letter_spacing" in entry:
                fmt.setFontLetterSpacing(entry["letter_spacing"] * 100 + 100)
            cursor.mergeCharFormat(fmt)

    # ── BACKGROUND ────────────────────────────────────────────

    def _toggle_bg_mode(self):
        if self.bg_transparent.isChecked():
            self.text_window.text_edit.setStyleSheet("background-color: white;")
        else:
            c = self.cfg["png_bg"]
            self.text_window.text_edit.setStyleSheet(f"background-color: {c.name()};")
        # The preview button only makes sense while exporting transparency.
        preview_enabled = self.bg_transparent.isChecked()
        self.btn_anteprima.setEnabled(preview_enabled)
        if not preview_enabled:
            self._close_preview()
        self._schedule_ruler_update()

    def _pick_png_bg(self):
        c = QColorDialog.getColor(self.cfg["png_bg"], self, _s.tr("sfondo_png"))
        if c.isValid():
            self.cfg["png_bg"] = c
            self._update_color_button(self.btn_scegli_sfondo, c)
            self.bg_color.setChecked(True)
            self.text_window.text_edit.setStyleSheet(f"background-color: {c.name()};")

    # ── SAVE / LOAD PROJECT ──────────────────────────────────

    def _save_project(self):
        path, _ = QFileDialog.getSaveFileName(
            self, _s.tr("salva_progetto"), "", "JSON (*.json)"
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        doc = self.text_window.text_edit.document()
        default_font = doc.defaultFont()
        block = doc.firstBlock()
        block_fmt = block.blockFormat()
        align_val = block_fmt.alignment()
        align_map = {}
        for name, flag in [
            ("left", Qt.AlignmentFlag.AlignLeft),
            ("center", Qt.AlignmentFlag.AlignCenter),
            ("right", Qt.AlignmentFlag.AlignRight),
            ("justify", Qt.AlignmentFlag.AlignJustify),
        ]:
            align_map[flag] = name
        alignment = align_map.get(align_val, "left")
        line_height = int(self.line_height_ctrl.value())
        data = {
            "version": 2,
            "document": {
                "plain_text": doc.toPlainText(),
                "default_font": {
                    "family": default_font.family(),
                    "size": default_font.pointSize(),
                },
                "format_overrides": self._extract_format_overrides(),
            },
            "settings": {
                "line_height": line_height,
                "alignment": alignment,
                "padding_x": int(self.pad_x_ctrl.value()),
                "padding_y": int(self.pad_y_ctrl.value()),
                "bg_mode": "transparent" if self.bg_transparent.isChecked() else "color",
                "bg_color": self.cfg["png_bg"].name(),
            }
        }
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            QMessageBox.critical(self, _s.tr("errore"), _s.tr("impossibile_salvare") + f"\n{e}")

    def _load_project(self):
        """Loads v2 JSON (plain text + format overrides) or v1 (HTML). Restores all settings:
        line height, alignment, padding, background. Handles _in_format_change guard."""
        path, _ = QFileDialog.getOpenFileName(
            self, _s.tr("carica_progetto"), "", "JSON (*.json)"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, _s.tr("errore"), _s.tr("impossibile_leggere") + f"\n{e}")
            return
        self._in_format_change = True

        doc = self.text_window.text_edit.document()
        doc_data = data["document"]

        te = self.text_window.text_edit
        if "html" in doc_data:
            te.setCurrentCharFormat(QTextCharFormat())
            doc.setHtml(doc_data["html"])
        else:
            def_font_data = doc_data.get("default_font", {})
            default_font = QFont(
                def_font_data.get("family", "Arial"),
                def_font_data.get("size", 24)
            )
            doc.setDefaultFont(default_font)
            te.setFont(default_font)
            te.setCurrentCharFormat(QTextCharFormat())
            doc.setPlainText(doc_data.get("plain_text", ""))

        self._apply_format_overrides(doc_data.get("format_overrides", []))

        settings = data.get("settings", {})
        self.line_height_ctrl.set_value(settings.get("line_height", 100))
        self._apply_line_height()
        idx = self.align_combo.findData(settings.get("alignment", "left"))
        if idx >= 0:
            self.align_combo.setCurrentIndex(idx)
        self._apply_alignment()
        self.pad_x_ctrl.set_value(settings.get("padding_x", 20))
        self.pad_y_ctrl.set_value(settings.get("padding_y", 20))
        self._apply_padding()
        bg_mode = settings.get("bg_mode", "transparent")
        if bg_mode == "color":
            bg_color = QColor(settings.get("bg_color", "#ffffff"))
            self.cfg["png_bg"] = bg_color
            self.bg_color.setChecked(True)
            self._update_color_button(self.btn_scegli_sfondo, bg_color)
            self.text_window.text_edit.setStyleSheet(f"background-color: {bg_color.name()};")
        else:
            self.bg_transparent.setChecked(True)
            self.text_window.text_edit.setStyleSheet("background-color: white;")
        # Sync the preview button with the loaded background mode (no signal is
        # emitted when the radio button was already in the required state).
        self._toggle_bg_mode()

        self._in_format_change = False

        cursor = self.text_window.text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        self.text_window.text_edit.setTextCursor(cursor)
        self._update_format_from_cursor()

    # ── CURSOR / SELECTION ────────────────────────────────────

    def _on_cursor_moved(self):
        self._update_format_from_cursor()

    def _on_selection_changed(self):
        self._update_format_from_cursor()

    def _update_format_from_cursor(self):
        """Reads char format at cursor position and syncs all toolbar controls (bold/italic/strike
        state, font, size, outline, spacing). Uses _in_format_change guard."""
        if self._in_format_change:
            return
        self._in_format_change = True
        cursor = self.text_window.text_edit.textCursor()
        fmt = cursor.charFormat()
        self.btn_bold.setChecked(fmt.fontWeight() >= QFont.Weight.Bold)
        self.btn_italic.setChecked(fmt.fontItalic())
        self.btn_underline.setChecked(fmt.fontUnderline())
        self.btn_strike.setChecked(fmt.fontStrikeOut())

        outline_pen = fmt.textOutline()
        has_outline = outline_pen.style() != Qt.PenStyle.NoPen
        self.chk_outline.blockSignals(True)
        self.chk_outline.setChecked(has_outline)
        self.chk_outline.blockSignals(False)
        if has_outline:
            self.cfg["outline_color"] = outline_pen.color()
            self.outline_width_spin.blockSignals(True)
            self.outline_width_spin.setValue(outline_pen.widthF())
            self.outline_width_spin.blockSignals(False)

        if fmt.font().family():
            self.font_combo.blockSignals(True)
            self.font_combo.setCurrentText(fmt.font().family())
            self.font_combo.blockSignals(False)
            self.font_preview.update_font(fmt.font().family())
        if fmt.fontPointSize() > 0:
            self.size_ctrl.combo.blockSignals(True)
            self.size_ctrl.set_value(fmt.fontPointSize())
            self.size_ctrl.combo.blockSignals(False)

        ls = fmt.fontLetterSpacing()
        # Qt 6 returns 0 (not 100) for unset fontLetterSpacing — treat as no spacing.
        if ls == 0:
            v = 0.0
        else:
            v = round((ls - 100) / 100, 2)
        self.spacing_ctrl.combo.blockSignals(True)
        self.spacing_ctrl.set_value(v)
        self.spacing_ctrl.combo.blockSignals(False)

        self._in_format_change = False

    # ── RULERS ────────────────────────────────────────────────

    def eventFilter(self, obj, event):
        """Refresh ruler sizes immediately when the text viewport is resized."""
        if event.type() == QEvent.Type.Resize:
            try:
                if obj is self.text_window.text_edit.viewport():
                    self._update_ruler_sizes()
            except RuntimeError:
                return False
        return super().eventFilter(obj, event)

    def _schedule_ruler_update(self):
        self._ruler_timer.start()

    def _update_ruler_sizes(self):
        try:
            w, h = self._compute_png_size()
        except Exception:
            return
        self.text_window.h_ruler.set_measured_size(w)
        self.text_window.v_ruler.set_measured_size(h)
        # Geometry/padding/background changes also affect the preview size.
        self._schedule_preview_update()

    def _compute_png_size(self):
        """Returns the (width, height) in px of the PNG that will be exported.

        The export area mirrors the editor window itself: the user defines it
        by resizing the window. It depends only on the editor geometry and the
        padding, NOT on the text content (WYSIWYG)."""
        te = self.text_window.text_edit
        fw = te.frameWidth()
        pad_x = int(self.pad_x_ctrl.value())
        pad_y = int(self.pad_y_ctrl.value())
        w = te.width() - 2 * fw + 2 + 2 * pad_x
        h = te.height() - 2 * fw + 2 + 2 * pad_y
        return (w, h)

    # ── LIVE TRANSPARENT PREVIEW ──────────────────────────────

    def _schedule_preview_update(self):
        """Debounced refresh; no-op when the preview window is not open."""
        if self._preview_window is not None and self._preview_window.isVisible():
            self._preview_timer.start()

    def _toggle_preview(self, checked):
        if not checked:
            self._close_preview()
            return
        if not self.bg_transparent.isChecked():
            self.btn_anteprima.blockSignals(True)
            self.btn_anteprima.setChecked(False)
            self.btn_anteprima.blockSignals(False)
            return

        if self._preview_window is None:
            self._preview_window = TransparentPreview(on_closed=self._on_preview_closed)
        try:
            img = self._render_transparent()
        except Exception as e:
            self._close_preview()
            QMessageBox.critical(
                self, _s.tr("errore"), _s.tr("impossibile_salvare") + f"\n{e}"
            )
            return

        self._preview_window.set_image(img)
        if not self._preview_window.isVisible():
            if self._preview_pos is None:
                self._preview_pos = self.text_window.frameGeometry().topLeft() + QPoint(40, 40)
            self._preview_window.move(self._preview_pos)
            self._preview_window.show()
        self._preview_window.raise_()
        self._preview_window.activateWindow()
        self._preview_window.setFocus()

    def _refresh_preview(self):
        """Re-renders the preview using the same QImage used by PNG export."""
        if self._preview_window is None or not self._preview_window.isVisible():
            return
        if not self.bg_transparent.isChecked():
            self._close_preview()
            return
        try:
            img = self._render_transparent()
        except Exception:
            return
        self._preview_window.set_image(img)

    def _close_preview(self):
        if self._preview_window is not None:
            self._preview_window.close()
        self._on_preview_closed()

    def _on_preview_closed(self):
        """Called by TransparentPreview.closeEvent and by _close_preview."""
        self._preview_timer.stop()
        w = self._preview_window
        if w is not None:
            try:
                self._preview_pos = w.pos()
            except RuntimeError:
                pass
            self._preview_window = None
        if self.btn_anteprima.isChecked():
            self.btn_anteprima.blockSignals(True)
            self.btn_anteprima.setChecked(False)
            self.btn_anteprima.blockSignals(False)

    # ── EXPORT ────────────────────────────────────────────────

    def _esporta_png(self):
        vuole_trans = self.bg_transparent.isChecked()
        try:
            if vuole_trans:
                img_output = self._render_transparent()
            else:
                img_output = self._render_with_bg()

            path, _ = QFileDialog.getSaveFileName(
                self, _s.tr("salva_png"), "", "PNG (*.png)"
            )
            if path:
                if img_output.format() != QImage.Format.Format_ARGB32:
                    img_output = img_output.convertToFormat(QImage.Format.Format_ARGB32)
                img_output.save(path, "PNG")
                self._open_file(path)
        except Exception as e:
            QMessageBox.critical(self, _s.tr("errore"), _s.tr("impossibile_salvare") + f"\n{e}")

    def _render_transparent(self):
        """Renders the visible editor area to ARGB32 with transparent background.

        The canvas mirrors the editor window (padding + frame + text area), so
        its size is the one chosen by resizing the window, not the text size.
        Only what is currently visible is drawn, at the current scroll offset."""
        return self._render_area(Qt.GlobalColor.transparent)

    def _render_with_bg(self):
        """Renders the visible editor area to ARGB32 filled with the chosen
        background color. Same geometry as _render_transparent (WYSIWYG)."""
        return self._render_area(self.cfg["png_bg"])

    def _render_area(self, bg_color):
        """Common renderer: window-sized canvas, document drawn clipped to the
        currently visible viewport region, respecting padding and scroll."""
        te = self.text_window.text_edit
        vp = te.viewport()
        fw = te.frameWidth()
        pad_x = int(self.pad_x_ctrl.value())
        pad_y = int(self.pad_y_ctrl.value())
        vw, vh = vp.width(), vp.height()
        w = te.width() - 2 * fw + 2 + 2 * pad_x
        h = te.height() - 2 * fw + 2 + 2 * pad_y

        img = QImage(w, h, QImage.Format.Format_ARGB32)
        img.fill(bg_color)

        hx = te.horizontalScrollBar().value()
        vy = te.verticalScrollBar().value()

        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        # Map document coords to canvas: doc point (hx, vy) lands exactly where
        # the viewport origin sits inside the padded, framed export area.
        painter.translate(pad_x + fw - hx, pad_y + fw - vy)
        # Clip to the visible text region so overflowing text never paints over
        # the padding bands or beyond the canvas.
        painter.setClipRect(QRectF(hx, vy, vw, vh))
        te.document().drawContents(painter)
        painter.end()
        return img

    # ── UTILS ─────────────────────────────────────────────────

    def _open_file(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:
            QMessageBox.warning(
                self, _s.tr("avviso"),
                _s.tr("file_salvato", path=path)
            )

    def _load_initial_text(self):
        te = self.text_window.text_edit
        te.setCurrentCharFormat(QTextCharFormat())
        te.setPlainText(
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Vestibulum consequat mi quis pretium semper. Proin luctus orci ac neque venenatis, quis commodo dolor posuere."
        )
        cursor = te.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        te.setTextCursor(cursor)
        self._apply_padding()
        self._apply_alignment()


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
