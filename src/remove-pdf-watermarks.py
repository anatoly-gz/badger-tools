# /// script
# requires-python = "==3.14"
# dependencies = [
#     "marimo>=0.26.1",
#     "pillow==13.0.0",
#     "pymupdf==2.2",
# ]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    from typing import Protocol
    from collections.abc import Iterable
    from dataclasses import dataclass, field
    from io import BytesIO

    import marimo as mo
    import pymupdf, PIL


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Remove watermarks from pdf

    > made with :heart: for cutie 🦡
    """)


@app.class_definition
@dataclass(frozen=True)
class PDFImage:
    bbox: pymupdf.Rect
    xref: int | None = None
    smask: int | None = None

    @staticmethod
    def find_all(page: pymupdf.Page) -> Iterable[PDFImage]:
        image_data = {data[0]: data for data in page.get_images()}
        for image_info in page.get_image_info(xrefs=True):
            xref = image_info['xref'] or None
            bbox = pymupdf.Rect(image_info['bbox'])
            smask = image_data.get(xref, (0, 0))[1] or None
            yield PDFImage(xref=xref, bbox=bbox, smask=smask)

    @staticmethod
    def find_recurring(pages: Iterable[pymupdf.Page]) -> list[PDFImage]:
        pages_seq = iter(pages)
        if (first_page := next(pages_seq, None)) is None:
            return []
        recurring = set(PDFImage.find_all(first_page))
        for page in pages_seq:
            recurring.intersection_update(PDFImage.find_all(page))
        return list(recurring)

    def render(self, doc: pymupdf.Document) -> PIL.Image:
        pixmap = pymupdf.Pixmap(doc, self.xref)
        if self.smask is not None:
            pixmap = pymupdf.Pixmap(pixmap, pymupdf.Pixmap(doc, self.smask))
        return pixmap.pil_image()

    def remove_from(self, pages: Iterable[pymupdf.Page]) -> None:
        for page in pages:
            page.delete_image(self.xref)
            for link in page.get_links():
                page.delete_link(link)


@app.class_definition
class PDFFile:
    def __init__(self, name: str, data: bytes) -> None:
        with mo.status.spinner(title=f'Parsing {name}'):
            self.data = pymupdf.Document(stream=data)
        self.name = name

    def find_watermarks(self) -> Iterable[PDFImage]:
        pages = mo.status.progress_bar(self.data, title=f'Scanning {self.name}', remove_on_exit=True)
        return PDFImage.find_recurring(pages)

    def preview(self, image: PDFImage) -> mo.image:
        return image.render(self.data)

    def remove_watermarks(self, watermarks: Iterable[PDFImage]) -> PDFFile:
        for i, image in enumerate(watermarks, start=1):
            pages = mo.status.progress_bar(
                self.data, title=f'Processing {self.name}', remove_on_exit=True,
                subtitle=f'{i}/{len(watermarks)}' if len(watermarks) > 1 else None)
            image.remove_from(pages)
        return self

    def save(self) -> BytesIO:
        return BytesIO(self.data.tobytes())


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 1. Upload watermarked pdfs
    """)


@app.cell
def _():
    (file_upload := mo.ui.file(kind="area", multiple=True, filetypes=['.pdf'], max_size=200_000_000))
    return (file_upload,)


@app.cell
def _(file_upload):
    file_contents = {file.name: file.contents for file in file_upload.value}
    return (file_contents,)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 2. Select watermarks to remove
    """)


@app.cell
def _(file_contents):
    watermarks = []
    for _filename, _data in file_contents.items():
        pdf = PDFFile(_filename, _data)
        watermarks.extend([{
            'filename': _filename,
            'watermark': watermark,
            'preview': mo.ui.checkbox(label=mo.image(
                src=pdf.preview(watermark), caption=_filename, 
                style={"max-width": "10rem", "max-height": "10rem", "object-fit": "contain"}).text),
        } for watermark in pdf.find_watermarks()])
    previews = mo.ui.array([w['preview'] for w in watermarks])
    mo.hstack(previews, justify='center', gap=3)
    return previews, watermarks


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 3. Download result
    """)


@app.cell
def _(file_contents, file_upload):
    mo.stop(not file_upload.value)
    file_selection = mo.ui.dropdown(file_contents.keys(), allow_select_none=False)
    return (file_selection,)


@app.cell
def _(file_contents, file_selection, previews, watermarks):
    target_file = file_selection.value
    target_watermarks = [w['watermark'] for w, p in zip(watermarks, previews) 
                         if w['filename'] == target_file and p.value]
    result = PDFFile(target_file, file_contents[target_file]).remove_watermarks(target_watermarks).save()
    mo.vstack([
        mo.hstack([file_selection, mo.download(result, filename=target_file)], 
                  justify='center', align='center', gap=1),
        mo.pdf(result),
    ])


if __name__ == "__main__":
    app.run()
