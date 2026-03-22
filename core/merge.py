import fitz


def merge_pdfs(file_list, output_path):
    new_doc = fitz.open()

    for file in file_list:
        doc = fitz.open(file)
        new_doc.insert_pdf(doc)
        doc.close()

    new_doc.save(output_path)
    new_doc.close()