from PyQt6.QtWidgets import QGraphicsRectItem
from PyQt6.QtGui import QPen, QBrush, QColor
from PyQt6.QtCore import Qt, QRectF


class CropTool:
    def __init__(self, view, scene):
        self.view = view
        self.scene = scene

        self.active = False
        self.start_pos = None
        self.rect_item = None
        self.overlay_items = []

    def enable(self):
        self.active = True
        self.clear_overlay()

    def mouse_press(self, event):
        if not self.active:
            return

        pos = event.position().toPoint()
        scene_pos = self.view.mapToScene(pos)

        bounds = self.scene.itemsBoundingRect()

        x = max(bounds.left(), min(scene_pos.x(), bounds.right()))
        y = max(bounds.top(), min(scene_pos.y(), bounds.bottom()))

        scene_pos.setX(x)
        scene_pos.setY(y)

        self.start_pos = scene_pos

        if self.rect_item:
            try:
                self.scene.removeItem(self.rect_item)
            except RuntimeError:
                pass

        self.rect_item = QGraphicsRectItem()
        self.rect_item.setPen(QPen(Qt.GlobalColor.red, 2))
        self.rect_item.setBrush(QBrush(QColor(255, 0, 0, 40)))
        self.rect_item.setZValue(2)
        self.scene.addItem(self.rect_item)

    def mouse_move(self, event):
        if not self.active or not self.start_pos:
            return

        pos = event.position().toPoint()
        current_pos = self.view.mapToScene(pos)

        bounds = self.scene.itemsBoundingRect()

        x = max(bounds.left(), min(current_pos.x(), bounds.right()))
        y = max(bounds.top(), min(current_pos.y(), bounds.bottom()))

        current_pos.setX(x)
        current_pos.setY(y)

        rect = QRectF(self.start_pos, current_pos).normalized()

        if self.rect_item:
            self.rect_item.setRect(rect)

        self.update_overlay(rect)

    def mouse_release(self, event):
        self.active = False
        self.start_pos = None

    def update_overlay(self, rect):
        self.clear_overlay()

        bounds = self.scene.itemsBoundingRect()

        areas = [
            QRectF(bounds.left(), bounds.top(), bounds.width(), rect.top() - bounds.top()),
            QRectF(bounds.left(), rect.bottom(), bounds.width(), bounds.bottom() - rect.bottom()),
            QRectF(bounds.left(), rect.top(), rect.left() - bounds.left(), rect.height()),
            QRectF(rect.right(), rect.top(), bounds.right() - rect.right(), rect.height()),
        ]

        for area in areas:
            if area.width() <= 0 or area.height() <= 0:
                continue

            overlay = QGraphicsRectItem(area)
            overlay.setBrush(QBrush(QColor(30, 30, 30, 50)))
            overlay.setPen(QPen(Qt.PenStyle.NoPen))
            overlay.setZValue(1)

            self.scene.addItem(overlay)
            self.overlay_items.append(overlay)

    def clear_overlay(self):
        for item in self.overlay_items:
            try:
                self.scene.removeItem(item)
            except RuntimeError:
                pass
        self.overlay_items.clear()

    def get_rect(self):
        if self.rect_item:
            return self.rect_item.rect()
        return None