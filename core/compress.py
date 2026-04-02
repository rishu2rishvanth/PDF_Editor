import fitz
from PIL import Image
import io


def compress_pdf(input_path, output_path, dpi=200, quality=70):
    doc = fitz.open(input_path)
    new_doc = fitz.open()

    for page in doc:
        # 🔥 Render page
        zoom = dpi / 72
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)

        # Convert to PIL Image
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

        # 🔥 Compress using PIL
        img_bytes_io = io.BytesIO()
        img.save(img_bytes_io, format="JPEG", quality=quality)
        img_bytes = img_bytes_io.getvalue()

        # Create new page
        rect = fitz.Rect(0, 0, pix.width, pix.height)
        new_page = new_doc.new_page(width=rect.width, height=rect.height)

        # Insert compressed image
        new_page.insert_image(rect, stream=img_bytes)

    new_doc.save(output_path, garbage=4, deflate=True)

    doc.close()
    new_doc.close()