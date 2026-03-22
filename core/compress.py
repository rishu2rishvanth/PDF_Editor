import fitz


def compress_pdf(input_path, output_path, quality=70):
    doc = fitz.open(input_path)

    # 🔥 Save with compression
    doc.save(
        output_path,
        garbage=4,
        deflate=True,
        clean=True
    )

    doc.close()