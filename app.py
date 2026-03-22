import sys
import fitz
import os

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QFileDialog,
    QToolBar, QGraphicsView, QGraphicsScene,
    QListWidget, QListWidgetItem, QHBoxLayout, QWidget,
    QMessageBox
)
from PyQt6.QtGui import QPixmap, QImage, QAction, QIcon
from PyQt6.QtCore import Qt, QSize

from pdf.rotate import rotate_page
from ui.crop_tool import CropTool
from core.undo_manager import UndoManager


class PDFApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Editor")
        self.resize(900, 700)

        self.doc = None
        self.page_index = 0
        self.file_path = None
        self._reordering = False

        # Viewer
        self.view = QGraphicsView()
        self.scene = QGraphicsScene()
        self.view.setScene(self.scene)

        # Layout
        container = QWidget()
        layout = QHBoxLayout(container)

        self.thumbnail_list = QListWidget()
        self.thumbnail_list.setFixedWidth(150)
        self.thumbnail_list.setIconSize(QSize(120, 160))
        self.thumbnail_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)

        layout.addWidget(self.thumbnail_list)
        layout.addWidget(self.view)

        self.setCentralWidget(container)

        # Drag reorder
        self.thumbnail_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.thumbnail_list.setDefaultDropAction(Qt.DropAction.MoveAction)

        self.thumbnail_list.currentRowChanged.connect(self.change_page)
        self.thumbnail_list.model().rowsMoved.connect(self.reorder_pages)

        # Tools
        self.crop_tool = CropTool(self.view, self.scene)
        self.undo_manager = UndoManager()

        self.view.mousePressEvent = self.crop_tool.mouse_press
        self.view.mouseMoveEvent = self.crop_tool.mouse_move
        self.view.mouseReleaseEvent = self.crop_tool.mouse_release

        # Toolbar
        toolbar = QToolBar("Tools")
        self.addToolBar(toolbar)

        open_action = QAction("📂", self)
        rotate_action = QAction("⟳", self)
        rotate_all_action = QAction("⟳⟳", self)
        reset_rotation_action = QAction("↺", self)

        zoom_in_action = QAction("＋", self)
        zoom_out_action = QAction("－", self)
        fit_width_action = QAction("↔", self)

        crop_action = QAction("✂", self)
        self.crop_action = crop_action  # ✅ FIXED

        apply_crop_action = QAction("✔", self)

        save_action = QAction("💾", self)
        save_as_action = QAction("💾+", self)
        save_action.setVisible(False)

        delete_action = QAction("🗑", self)
        undo_action = QAction("↶", self)
        redo_action = QAction("↷", self)

        undo_action.setShortcut("Ctrl+Z")
        redo_action.setShortcut("Ctrl+Y")

        toolbar.addActions([
            open_action,
            rotate_action, rotate_all_action, reset_rotation_action,
            zoom_in_action, zoom_out_action, fit_width_action,
            crop_action, apply_crop_action,
            save_action, save_as_action,
            delete_action,
            undo_action, redo_action
        ])

        # Connections
        open_action.triggered.connect(self.open_pdf)
        rotate_action.triggered.connect(self.rotate_current_page)
        rotate_all_action.triggered.connect(self.rotate_all_pages)
        reset_rotation_action.triggered.connect(self.reset_rotation)

        zoom_in_action.triggered.connect(self.zoom_in)
        zoom_out_action.triggered.connect(self.zoom_out)
        fit_width_action.triggered.connect(self.fit_to_width)

        crop_action.triggered.connect(self.enable_crop_mode)
        apply_crop_action.triggered.connect(self.apply_crop)

        save_action.triggered.connect(self.save_pdf)
        save_as_action.triggered.connect(self.save_as_pdf)

        delete_action.triggered.connect(self.delete_pages)
        undo_action.triggered.connect(self.undo)
        redo_action.triggered.connect(self.redo)

    # ---------- THUMBNAILS ----------
    def load_thumbnails(self):
        self.thumbnail_list.clear()
        if not self.doc:
            return

        for i in range(len(self.doc)):
            page = self.doc[i]
            pix = page.get_pixmap(matrix=fitz.Matrix(0.2, 0.2))

            img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
            icon = QPixmap.fromImage(img)

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, i)
            item.setText(str(i + 1))
            item.setIcon(QIcon(icon))

            self.thumbnail_list.addItem(item)

        self.thumbnail_list.setCurrentRow(self.page_index)

    def change_page(self, index):
        if index >= 0 and self.doc:
            item = self.thumbnail_list.item(index)
            self.page_index = item.data(Qt.ItemDataRole.UserRole)
            self.show_page()

    def reorder_pages(self, *args):
        if not self.doc or self._reordering:
            return

        self._reordering = True

        new_doc = fitz.open()
        order = [self.thumbnail_list.item(i).data(Qt.ItemDataRole.UserRole)
                 for i in range(self.thumbnail_list.count())]

        for i in order:
            new_doc.insert_pdf(self.doc, from_page=i, to_page=i)

        self.undo_manager.push(self.doc)
        self.doc = new_doc

        self.page_index = min(self.page_index, len(self.doc) - 1)

        self.show_page()
        self.load_thumbnails()

        self._reordering = False

    # ---------- FILE ----------
    def open_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open PDF", "", "PDF Files (*.pdf)")
        if path:
            self.doc = fitz.open(path)
            self.file_path = path
            self.page_index = 0
            self.show_page()
            self.load_thumbnails()

    def show_page(self):
        if not self.doc:
            return

        self.view.resetTransform()

        page = self.doc[self.page_index]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))

        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(img)

        self.scene.clear()
        self.pixmap_item = self.scene.addPixmap(pixmap)

        # ✅ Enable/disable crop dynamically
        self.crop_action.setEnabled(page.rotation == 0)

    # ---------- TOOLS ----------
    def rotate_current_page(self):
        self.undo_manager.push(self.doc)
        rotate_page(self.doc, self.page_index, 90)
        self.show_page()
        self.load_thumbnails()

    def rotate_all_pages(self):
        if not self.doc:
            return

        self.undo_manager.push(self.doc)

        for i in range(len(self.doc)):
            page = self.doc[i]
            page.set_rotation((page.rotation + 90) % 360)

        self.show_page()
        self.load_thumbnails()

    def reset_rotation(self):
        if not self.doc:
            return

        self.undo_manager.push(self.doc)

        page = self.doc[self.page_index]
        page.set_rotation(0)

        self.show_page()
        self.load_thumbnails()

    def zoom_in(self):
        self.view.scale(1.2, 1.2)

    def zoom_out(self):
        self.view.scale(1/1.2, 1/1.2)

    def fit_to_width(self):
        if self.doc:
            self.view.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)

    def enable_crop_mode(self):
        if not self.doc:
            return

        page = self.doc[self.page_index]

        if page.rotation != 0:
            QMessageBox.warning(
                self,
                "Crop Disabled",
                "Crop is disabled for rotated pages.\nReset rotation first."
            )
            return

        self.crop_tool.enable()

    def apply_crop(self):
        rect = self.crop_tool.get_rect()
        if not rect:
            return

        self.undo_manager.push(self.doc)

        src_doc = self.doc
        page_index = self.page_index
        src_page = src_doc[page_index]
        pdf_rect = src_page.rect

        pixmap_rect = self.pixmap_item.boundingRect()

        x0 = rect.x() - pixmap_rect.x()
        y0 = rect.y() - pixmap_rect.y()
        x1 = rect.right() - pixmap_rect.x()
        y1 = rect.bottom() - pixmap_rect.y()

        x0, x1 = sorted([x0, x1])
        y0, y1 = sorted([y0, y1])

        x0 = max(0, min(x0, pixmap_rect.width()))
        y0 = max(0, min(y0, pixmap_rect.height()))
        x1 = max(0, min(x1, pixmap_rect.width()))
        y1 = max(0, min(y1, pixmap_rect.height()))

        if x1 <= x0 or y1 <= y0:
            return

        scale_x = pdf_rect.width / pixmap_rect.width()
        scale_y = pdf_rect.height / pixmap_rect.height()

        crop_rect = fitz.Rect(x0*scale_x, y0*scale_y, x1*scale_x, y1*scale_y)

        new_doc = fitz.open()

        for i in range(len(src_doc)):
            if i == page_index:
                new_page = new_doc.new_page(width=crop_rect.width, height=crop_rect.height)
                new_page.show_pdf_page(new_page.rect, src_doc, i, clip=crop_rect)
            else:
                new_doc.insert_pdf(src_doc, from_page=i, to_page=i)

        self.doc = new_doc
        self.show_page()
        self.load_thumbnails()

    # ---------- SAVE ----------
    def save_pdf(self):
        if not self.doc or not self.file_path:
            return

        temp = self.file_path + ".tmp"
        try:
            self.doc.save(temp)
            os.replace(temp, self.file_path)
        except Exception as e:
            print("Save failed:", e)

    def save_as_pdf(self):
        if not self.doc:
            return

        path, _ = QFileDialog.getSaveFileName(self, "Save As", "", "PDF Files (*.pdf)")
        if path:
            self.doc.save(path)
            self.file_path = path

    # ---------- DELETE ----------
    def delete_pages(self):
        if not self.doc:
            return

        items = self.thumbnail_list.selectedItems()
        if not items:
            return

        self.undo_manager.push(self.doc)

        indices = sorted([i.data(Qt.ItemDataRole.UserRole) for i in items], reverse=True)

        new_doc = fitz.open()
        for i in range(len(self.doc)):
            if i not in indices:
                new_doc.insert_pdf(self.doc, from_page=i, to_page=i)

        if len(new_doc) == 0:
            return

        self.doc = new_doc
        self.page_index = min(self.page_index, len(self.doc)-1)

        self.show_page()
        self.load_thumbnails()

    # ---------- UNDO/REDO ----------
    def undo(self):
        prev = self.undo_manager.undo(self.doc)
        if prev:
            self.doc = prev
            self.page_index = min(self.page_index, len(self.doc)-1)
            self.show_page()
            self.load_thumbnails()

    def redo(self):
        nxt = self.undo_manager.redo(self.doc)
        if nxt:
            self.doc = nxt
            self.page_index = min(self.page_index, len(self.doc)-1)
            self.show_page()
            self.load_thumbnails()


app = QApplication(sys.argv)
window = PDFApp()
window.show()
sys.exit(app.exec())