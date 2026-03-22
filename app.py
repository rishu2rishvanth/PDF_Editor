import sys
import fitz
import os

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QFileDialog,
    QToolBar, QGraphicsView, QGraphicsScene,
    QListWidget, QListWidgetItem, QHBoxLayout, QWidget,
    QMessageBox, QDialog, QVBoxLayout, QPushButton
)
from PyQt6.QtGui import QPixmap, QImage, QAction, QIcon, QTransform
from PyQt6.QtCore import Qt, QSize

from pdf.rotate import rotate_page
from ui.crop_tool import CropTool
from core.undo_manager import UndoManager
from core.compress import compress_pdf
from core.merge import merge_pdfs
from core.split import split_pdf, split_pdf_ranges

class ImageToPDFDialog(QDialog):
    def __init__(self, files):
        super().__init__()
        self.setWindowTitle("Reorder Images")
        self.resize(400, 500)

        layout = QVBoxLayout(self)

        self.list_widget = QListWidget()
        self.list_widget.setDragDropMode(QListWidget.DragDropMode.InternalMove)

        for i, f in enumerate(files):
            item = QListWidgetItem(f"{i+1}. {os.path.basename(f)}")
            item.setData(Qt.ItemDataRole.UserRole, f)
            self.list_widget.addItem(item)

        layout.addWidget(self.list_widget)

        btn_ok = QPushButton("Create PDF")
        btn_cancel = QPushButton("Cancel")

        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)

        layout.addWidget(btn_ok)
        layout.addWidget(btn_cancel)

    def get_files(self):
        return [
            self.list_widget.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.list_widget.count())
        ]

class MergeDialog(QDialog):
    def __init__(self, files):
        super().__init__()
        self.setWindowTitle("Reorder PDFs for Merge")
        self.resize(400, 500)

        self.files = files

        layout = QVBoxLayout(self)

        self.list_widget = QListWidget()
        self.list_widget.setDragDropMode(QListWidget.DragDropMode.InternalMove)

        # Load files
        for f in files:
            item = QListWidgetItem(f"{i+1}. {os.path.basename(f)}")
            item.setData(Qt.ItemDataRole.UserRole, f)  # 🔥 store full path
            self.list_widget.addItem(item)

        layout.addWidget(self.list_widget)

        # Buttons
        merge_btn = QPushButton("Merge")
        cancel_btn = QPushButton("Cancel")

        merge_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)

        layout.addWidget(merge_btn)
        layout.addWidget(cancel_btn)

    def get_ordered_files(self):
        return [
            self.list_widget.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.list_widget.count())
        ]

class PDFApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Editor")
        self.resize(900, 700)
        self.current_scale = 1.0
        self.fit_mode = False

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
        open_action.setToolTip("Open PDF")
        rotate_action = QAction("⟳", self)
        rotate_action.setToolTip("Rotate Page")
        rotate_all_action = QAction("⟳⟳", self)
        rotate_all_action.setToolTip("Rotate All")
        reset_rotation_action = QAction("↺", self)
        reset_rotation_action.setToolTip("Reset Rotation")

        zoom_in_action = QAction("＋", self)
        zoom_in_action.setToolTip("Zoom In")
        zoom_out_action = QAction("－", self)
        zoom_out_action.setToolTip("Zoom Out")
        fit_width_action = QAction("↔", self)
        fit_width_action.setToolTip("Fit to Width")

        crop_action = QAction("✂", self)
        self.crop_action = crop_action  # ✅ FIXED
        crop_action.setToolTip("Crop Page")

        apply_crop_action = QAction("✔", self)
        apply_crop_action.setToolTip("Confirm Crop")

        save_action = QAction("💾", self)
        save_as_action = QAction("💾+", self)
        save_as_action.setToolTip("Save as")
        save_action.setVisible(False)

        delete_action = QAction("🗑", self)
        delete_action.setToolTip("Delete")
        undo_action = QAction("↶", self)
        undo_action.setToolTip("Undo")
        redo_action = QAction("↷", self)
        redo_action.setToolTip("Redo")

        undo_action.setShortcut("Ctrl+Z")
        redo_action.setShortcut("Ctrl+Y")

        compress_action = QAction("🗜", self)
        compress_action.setToolTip("Compress PDF")

        merge_action = QAction("🔗", self)
        merge_action.setToolTip("Merge PDFs")

        split_action = QAction("✂📄", self)
        split_action.setToolTip("Split PDF")

        move_action = QAction("⇄#", self)
        move_action.setToolTip("Move to Page Number")

        image_to_pdf_action = QAction("🖼➡📄", self)
        image_to_pdf_action.setToolTip("Images to PDF")

        toolbar.addActions([
            open_action,
            rotate_action, rotate_all_action, reset_rotation_action,
            zoom_in_action, zoom_out_action, fit_width_action,
            crop_action, apply_crop_action,
            save_action, save_as_action,
            delete_action,
            undo_action, redo_action, compress_action, merge_action,
            split_action, move_action, image_to_pdf_action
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

        compress_action.triggered.connect(self.compress_mode)
        merge_action.triggered.connect(self.merge_mode)
        split_action.triggered.connect(self.split_mode)
        move_action.triggered.connect(self.move_to_position)
        
        image_to_pdf_action.triggered.connect(self.images_to_pdf_mode)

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
            item.setData(Qt.ItemDataRole.UserRole, i)  # current index
            item.setData(Qt.ItemDataRole.UserRole + 1, i + 1)  # 🔥 original page number

            item.setText(f"P{original_number[i]}")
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
        order = []
        original_numbers = []

        for i in range(self.thumbnail_list.count()):
            item = self.thumbnail_list.item(i)
            order.append(item.data(Qt.ItemDataRole.UserRole))
            original_numbers.append(item.data(Qt.ItemDataRole.UserRole + 1))

        for i in order:
            new_doc.insert_pdf(self.doc, from_page=i, to_page=i)

        self.undo_manager.push(self.doc)
        self.doc = new_doc

        for i in range(self.thumbnail_list.count()):
            item = self.thumbnail_list.item(i)
            item.setData(Qt.ItemDataRole.UserRole, order[i])
            item.setData(Qt.ItemDataRole.UserRole + 1, original_numbers[i])
            item.setText(f"P{original_numbers[i]}")

        self.page_index = min(self.page_index, len(self.doc) - 1)

        self.show_page()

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

        page = self.doc[self.page_index]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))

        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(img)

        self.scene.clear()
        self.pixmap_item = self.scene.addPixmap(pixmap)

        # 🔥 Apply view state
        if self.fit_mode:
            self.view.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)
        else:
            self.view.setTransform(QTransform().scale(self.current_scale, self.current_scale))

        # crop enable/disable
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
        self.fit_mode = False
        self.current_scale *= 1.2
        self.view.scale(1.2, 1.2)

    def zoom_out(self):
        self.fit_mode = False
        self.current_scale /= 1.2
        self.view.scale(1/1.2, 1/1.2)

    def fit_to_width(self):
        if self.doc:
            self.fit_mode = True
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

    def compress_mode(self):
        if not self.file_path:
            return

        output_path, _ = QFileDialog.getSaveFileName(
            self, "Save Compressed PDF", "", "PDF Files (*.pdf)"
        )

        if output_path:
            compress_pdf(self.file_path, output_path)
            QMessageBox.information(self, "Done", "PDF Compressed Successfully")

    def merge_mode(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select PDFs to Merge", "", "PDF Files (*.pdf)"
        )

        if not files:
            return

        # 🔥 Open reorder dialog
        dialog = MergeDialog(files)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        ordered_files = dialog.get_ordered_files()

        output_path, _ = QFileDialog.getSaveFileName(
            self, "Save Merged PDF", "", "PDF Files (*.pdf)"
        )

        if output_path:
            merge_pdfs(ordered_files, output_path)
            QMessageBox.information(self, "Done", "PDFs Merged Successfully")

    def split_mode(self):
        if not self.file_path:
            return

        from PyQt6.QtWidgets import QInputDialog

        # 🔥 Ask for range
        text, ok = QInputDialog.getText(
            self,
            "Split PDF",
            "Enter page ranges (e.g. 1-3,5,7-9)\nLeave empty for all pages:"
        )

        if not ok:
            return

        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")

        if not folder:
            return

        # 🔥 Failsafe: empty = split all pages
        if text.strip() == "":
            split_pdf(self.file_path, folder)
            QMessageBox.information(self, "Done", "All pages split successfully")
            return

        # 🔥 Parse ranges
        try:
            ranges = []
            parts = text.split(",")

            for part in parts:
                part = part.strip()

                if "-" in part:
                    nums = part.split("-")
                    if len(nums) != 2:
                        raise ValueError

                    start = int(nums[0].strip())
                    end = int(nums[1].strip())

                    if start > end:
                        start, end = end, start

                    ranges.append((start-1, end-1))

                else:
                    p = int(part)
                    ranges.append((p-1, p-1))

        except:
            QMessageBox.warning(self, "Error", "Invalid range format")
            return

        split_pdf_ranges(self.file_path, folder, ranges)

        QMessageBox.information(self, "Done", "Selected pages split successfully")

    def move_to_position(self):
        if not self.doc:
            return

        from PyQt6.QtWidgets import QInputDialog

        items = self.thumbnail_list.selectedItems()
        if not items:
            QMessageBox.warning(self, "Error", "Select pages first")
            return

        target, ok = QInputDialog.getInt(
            self,
            "Move Pages",
            "Move selected pages BEFORE page number:",
            min=1,
            max=self.thumbnail_list.count()
        )

        if not ok:
            return

        target -= 1  # zero-based

        self.undo_manager.push(self.doc)

        # Get selected indices
        selected = sorted(
            [self.thumbnail_list.row(item) for item in items]
        )

        # Extract order
        all_items = [
            self.thumbnail_list.item(i)
            for i in range(self.thumbnail_list.count())
        ]

        selected_items = [all_items[i] for i in selected]

        # Remove selected
        remaining = [item for i, item in enumerate(all_items) if i not in selected]

        # Insert at new position
        for i, item in enumerate(selected_items):
            remaining.insert(target + i, item)

        # Build new order
        new_order = [item.data(Qt.ItemDataRole.UserRole) for item in remaining]

        new_doc = fitz.open()
        for i in new_order:
            new_doc.insert_pdf(self.doc, from_page=i, to_page=i)

        self.doc = new_doc

        self.page_index = min(target, len(self.doc)-1)

        self.show_page()

    def images_to_pdf_mode(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Images",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )

        if not files:
            return

        dialog = ImageToPDFDialog(files)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        ordered_files = dialog.get_files()

        output_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save PDF",
            "",
            "PDF Files (*.pdf)"
        )

        if not output_path:
            return

        self.create_pdf_from_images(ordered_files, output_path)

        QMessageBox.information(self, "Done", "PDF created successfully")

    def create_pdf_from_images(self, image_files, output_path):
        doc = fitz.open()

        for img_path in image_files:
            pix = fitz.Pixmap(img_path)
            rect = fitz.Rect(0, 0, pix.width, pix.height)

            pdf_page = doc.new_page(width=rect.width, height=rect.height)

            pdf_page.insert_image(rect, filename=img_path)

            img.close()

        doc.save(output_path)
        doc.close()

app = QApplication(sys.argv)
window = PDFApp()
window.show()
sys.exit(app.exec())