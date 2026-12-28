"""Native Qt selection and input, with an anchored animated popup."""

import ctypes
import sys

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QRect, Qt, QVariantAnimation
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QComboBox, QLabel, QListView, QStyle, QStyledItemDelegate


def motion_enabled():
    if sys.platform == "win32":
        enabled = ctypes.c_int()
        # SPI_GETCLIENTAREAANIMATION follows Windows' Animation effects setting.
        if ctypes.windll.user32.SystemParametersInfoW(
            0x1042, 0, ctypes.byref(enabled), 0
        ):
            return bool(enabled.value)
    return True


def placement(anchor, bounds, height):
    below = bounds.bottom() - anchor.bottom()
    above = anchor.top() - bounds.top()
    up = below < height and above > below
    height = min(height, max(1, above if up else below))
    width = min(anchor.width(), bounds.width())
    x = max(bounds.left(), min(anchor.x(), bounds.right() - width + 1))
    y = anchor.top() - height if up else anchor.bottom() + 1
    return QRect(x, y, width, height), up


class Option(QStyledItemDelegate):
    def __init__(self, combo):
        super().__init__(combo)
        self.highlight = QVariantAnimation(self)
        self.highlight.setDuration(100)
        self.highlight.setStartValue(0.0)
        self.highlight.setEndValue(1.0)
        view = combo.view()
        self.highlight.valueChanged.connect(lambda _: view.viewport().update())
        view.entered.connect(self.entered)
        self.hovered = -1

    def entered(self, index):
        self.hovered = index.row()
        if self.parent().animate:
            self.highlight.start()

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        size.setHeight(size.height() + 12)
        return size

    def paint(self, painter, option, index):
        if index.row() == self.parent().currentIndex():
            option.font.setBold(True)
            marker = option.rect.adjusted(0, 4, 0, -4)
            marker.setWidth(3)
            painter.fillRect(marker, self.parent().palette().highlight())
        if (
            index.row() == self.hovered
            and self.highlight.state() == QVariantAnimation.Running
        ):
            option.state &= ~(QStyle.State_Selected | QStyle.State_MouseOver)
            tint = self.parent().palette().highlight().color()
            tint.setAlphaF(0.12 * self.highlight.currentValue())
            painter.fillRect(option.rect, tint)
        option.rect.adjust(7, 0, -4, 0)
        super().paint(painter, option, index)


class Dropdown(QComboBox):
    def __init__(self):
        super().__init__()
        self.animate = False
        self.setMaxVisibleItems(8)
        self.setView(QListView())
        self.view().setMouseTracking(True)
        self.view().setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setItemDelegate(Option(self))
        self.popup = self.view().window()
        self.popup.installEventFilter(self)
        # Native dismissal releases the mouse immediately. Only the fading
        # image survives, so an outside click can focus another control.
        self.fade = QLabel(self, Qt.ToolTip | Qt.WindowTransparentForInput)
        self.fade.setAttribute(Qt.WA_ShowWithoutActivating)
        self.motion = QVariantAnimation(self)
        self.motion.valueChanged.connect(self.frame)
        self.motion.finished.connect(self.fade.hide)
        self.hover = QVariantAnimation(self)
        self.hover.setDuration(100)
        self.hover.valueChanged.connect(self.update_hover)
        self.angle = 0.0
        self.tint = 0.0

    def update_hover(self, value):
        self.tint = value
        self.update()

    def set_hover(self, value):
        self.hover.stop()
        if motion_enabled():
            self.hover.setStartValue(self.tint)
            self.hover.setEndValue(value)
            self.hover.start()
        else:
            self.update_hover(value)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.set_hover(1.0)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.set_hover(0.0)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        tint = self.palette().highlight().color()
        tint.setAlphaF(self.tint * 0.09)
        painter.setPen(Qt.NoPen)
        painter.setBrush(tint)
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 6, 6)
        painter.translate(self.width() - 14, self.height() / 2)
        painter.rotate(self.angle)
        painter.setPen(
            QPen(self.palette().placeholderText(), 1.6, Qt.SolidLine, Qt.RoundCap)
        )
        painter.drawPolyline([QPoint(-4, -2), QPoint(0, 2), QPoint(4, -2)])
        painter.end()

    def showPopup(self):
        if not self.count() or self.popup.isVisible():
            return
        self.motion.stop()
        self.fade.hide()
        self.animate = motion_enabled()
        self.popup.setWindowOpacity(0.0 if self.animate else 1.0)
        super().showPopup()
        anchor = QRect(self.mapToGlobal(QPoint()), self.size())
        view = self.view()
        height = view.sizeHintForRow(0) * min(self.count(), self.maxVisibleItems())
        height += self.popup.height() - view.viewport().height()
        self.target, up = placement(anchor, self.screen().availableGeometry(), height)
        self.offset = 5 if up else -5
        self.popup.setGeometry(self.target)
        view.scrollTo(self.model().index(self.currentIndex(), 0))
        self.transition(True)

    def eventFilter(self, obj, event):
        if (
            obj is self.popup
            and event.type() == QEvent.Hide
            and hasattr(self, "target")
        ):
            self.motion.stop()
            if self.animate and self.isVisible():
                self.fade.setPixmap(self.popup.grab())
                self.fade.setGeometry(self.popup.geometry())
                self.fade.show()
                self.transition(False)
            else:
                self.angle = 0.0
                self.update()
        return super().eventFilter(obj, event)

    def transition(self, opening):
        self.layer = self.popup if opening else self.fade
        end = 1.0 if opening else 0.0
        if not self.animate:
            self.frame(end)
            return
        self.motion.setDuration(180 if opening else 120)
        self.motion.setEasingCurve(
            QEasingCurve.OutCubic if opening else QEasingCurve.InCubic
        )
        self.motion.setStartValue(self.angle / 180)
        self.motion.setEndValue(end)
        self.motion.start()

    def frame(self, fraction):
        self.layer.setWindowOpacity(fraction)
        self.layer.move(
            self.target.topLeft() + QPoint(0, round(self.offset * (1 - fraction)))
        )
        self.angle = fraction * 180
        self.update()
