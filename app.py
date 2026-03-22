import sys
import fitz
import os

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QFileDialog,
    QToolBar, QGraphicsView, QGraphicsScene
)
from PyQt6.QtGui import QPixmap, QImage, QAction
from PyQt6.QtCore import Qt

from pdf.rotate import rotate_page
from ui.crop_tool import CropTool


class PDFApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Editor")
        self.resize(900, 700)

        # 🔹 Viewer
        self.view = QGraphicsView()
        self.scene = QGraphicsScene()
        self.view.setScene(self.scene)
        self.setCentralWidget(self.view)

        # 🔹 Crop tool
        self.crop_tool = CropTool(self.view, self.scene)

        # Attach mouse events
        self.view.mousePressEvent = self.crop_tool.mouse_press
        self.view.mouseMoveEvent = self.crop_tool.mouse_move
        self.view.mouseReleaseEvent = self.crop_tool.mouse_release

        # 🔹 Toolbar
        toolbar = QToolBar("Tools")
        self.addToolBar(toolbar)

        open_action = QAction("📂", self)
        rotate_action = QAction("⟳", self)
        zoom_in_action = QAction("＋", self)
        zoom_out_action = QAction("－", self)
        fit_width_action = QAction("↔", self)
        crop_action = QAction("✂", self)
        apply_crop_action = QAction("✔", self)
        save_action = QAction("💾", self)
        save_action.setToolTip("Save")

        save_as_action = QAction("💾+", self)
        save_as_action.setToolTip("Save As")

        open_action.setToolTip("Open PDF")
        rotate_action.setToolTip("Rotate Page")
        zoom_in_action.setToolTip("Zoom In")
        zoom_out_action.setToolTip("Zoom Out")
        fit_width_action.setToolTip("Fit Width")
        crop_action.setToolTip("Crop")
        apply_crop_action.setToolTip("Apply Crop")

        toolbar.addAction(open_action)
        toolbar.addAction(rotate_action)
        toolbar.addSeparator()
        toolbar.addAction(zoom_in_action)
        toolbar.addAction(zoom_out_action)
        toolbar.addAction(fit_width_action)
        toolbar.addSeparator()
        toolbar.addAction(crop_action)
        toolbar.addAction(apply_crop_action)
        toolbar.addSeparator()
        toolbar.addAction(save_action)
        toolbar.addAction(save_as_action)

        open_action.triggered.connect(self.open_pdf)
        rotate_action.triggered.connect(self.rotate_current_page)
        zoom_in_action.triggered.connect(self.zoom_in)
        zoom_out_action.triggered.connect(self.zoom_out)
        fit_width_action.triggered.connect(self.fit_to_width)
        crop_action.triggered.connect(self.enable_crop_mode)
        apply_crop_action.triggered.connect(self.apply_crop)
        save_action.triggered.connect(self.save_pdf)
        save_as_action.triggered.connect(self.save_as_pdf)

        self.doc = None
        self.page_index = 0
        self.file_path = None

    def open_pdf(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open PDF", "", "PDF Files (*.pdf)")
        if file_path:
            self.doc = fitz.open(file_path)
            self.page_index = 0
            self.show_page()
            self.file_path = file_path

    def show_page(self):
        if not self.doc:
            return

        page = self.doc[self.page_index]

        # 🔥 FIXED render (NO zoom distortion)
        matrix = fitz.Matrix(2, 2)
        pix = page.get_pixmap(matrix=matrix)

        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(img)

        self.scene.clear()
        self.pixmap_item = self.scene.addPixmap(pixmap)

    def rotate_current_page(self):
        if not self.doc:
            return
        rotate_page(self.doc, self.page_index, 90)
        self.show_page()

    def zoom_in(self):
        self.view.scale(1.2, 1.2)

    def zoom_out(self):
        self.view.scale(1/1.2, 1/1.2)

    def fit_to_width(self):
        if not self.doc:
            return
        self.view.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)

    def enable_crop_mode(self):
        self.crop_tool.enable()

    def apply_crop(self):
        rect = self.crop_tool.get_rect()
        if not rect or not self.doc:
            return

        src_doc = self.doc
        page_index = self.page_index
        src_page = src_doc[page_index]
        pdf_rect = src_page.rect

        pixmap_rect = self.pixmap_item.boundingRect()

        # 🔹 Map to pixmap
        x0 = rect.x() - pixmap_rect.x()
        y0 = rect.y() - pixmap_rect.y()
        x1 = rect.right() - pixmap_rect.x()
        y1 = rect.bottom() - pixmap_rect.y()

        x0, x1 = sorted([x0, x1])
        y0, y1 = sorted([y0, y1])

        # Clamp
        x0 = max(0, min(x0, pixmap_rect.width()))
        y0 = max(0, min(y0, pixmap_rect.height()))
        x1 = max(0, min(x1, pixmap_rect.width()))
        y1 = max(0, min(y1, pixmap_rect.height()))

        if x1 <= x0 or y1 <= y0:
            return

        # 🔹 Convert to PDF coords
        scale_x = pdf_rect.width / pixmap_rect.width()
        scale_y = pdf_rect.height / pixmap_rect.height()

        crop_rect = fitz.Rect(
            x0 * scale_x,
            y0 * scale_y,
            x1 * scale_x,
            y1 * scale_y
        )

        # 🔥 Create new document
        new_doc = fitz.open()

        for i in range(len(src_doc)):
            if i == page_index:
                # 🔥 Replace cropped page
                new_page = new_doc.new_page(
                    width=crop_rect.width,
                    height=crop_rect.height
                )

                new_page.show_pdf_page(
                    fitz.Rect(0, 0, crop_rect.width, crop_rect.height),
                    src_doc,
                    i,
                    clip=crop_rect
                )
            else:
                # 🔥 Copy other pages unchanged
                new_doc.insert_pdf(src_doc, from_page=i, to_page=i)

        # Replace document
        self.doc = new_doc
        self.show_page()

    def save_pdf(self):
        if not self.doc or not self.file_path:
            return

        temp_path = self.file_path + ".tmp"

        try:
            # 🔥 Save to temp file first
            self.doc.save(temp_path)

            # 🔥 Replace original safely
            os.replace(temp_path, self.file_path)

            print("Saved successfully")

        except Exception as e:
            print("Save failed:", e)

            # Cleanup temp if exists
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def save_as_pdf(self):
        if not self.doc:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save PDF As", "", "PDF Files (*.pdf)"
        )

        if file_path:
            try:
                self.doc.save(file_path)
                self.file_path = file_path
                print("Saved as:", file_path)
            except Exception as e:
                print("Save failed:", e)


app = QApplication(sys.argv)
window = PDFApp()
window.show()
sys.exit(app.exec())