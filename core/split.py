import fitz
import os


def split_pdf(input_path, output_folder):
    doc = fitz.open(input_path)

    for i in range(len(doc)):
        new_doc = fitz.open()
        new_doc.insert_pdf(doc, from_page=i, to_page=i)

        output_path = os.path.join(output_folder, f"page_{i+1}.pdf")
        new_doc.save(output_path)
        new_doc.close()

    doc.close()

def split_pdf_ranges(input_path, output_folder, ranges):
    import fitz
    import os

    doc = fitz.open(input_path)

    count = 1

    for (start, end) in ranges:
        new_doc = fitz.open()

        for i in range(start, end + 1):
            if i < 0 or i >= len(doc):
                continue
            new_doc.insert_pdf(doc, from_page=i, to_page=i)

        output_path = os.path.join(output_folder, f"split_{count}.pdf")
        new_doc.save(output_path)
        new_doc.close()

        count += 1

    doc.close()