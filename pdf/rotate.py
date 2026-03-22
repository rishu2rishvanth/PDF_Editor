import fitz

def rotate_page(doc, page_index, angle=90):
    page = doc[page_index]
    current_rotation = page.rotation
    page.set_rotation((current_rotation + angle) % 360)