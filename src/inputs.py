"""Bounded, local input decoding. Documents are processed one page at a time."""

import io
import zipfile
from dataclasses import dataclass

from PIL import Image, ImageOps

MAX_BYTES = 15 * 1024 * 1024
MAX_PAGES = 8
MAX_PIXELS = 24_000_000


@dataclass
class Page:
    image: Image.Image | None = None
    text: str = ""
    handwritten: bool = False
    rotation: int = 0
    orientation_uncertain: bool = False
    summary: bool = False
    language: str = ""


def resize(image: Image.Image, *, long_edge: int = 1408) -> Image.Image:
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("Image exceeds 24 megapixels")
    image = ImageOps.exif_transpose(image)
    image.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        image = Image.new("RGB", rgba.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
    return image.convert("RGB")


def _decode(data: bytes, name: str, long_edge: int = 1408, orientation="0") -> list[Page]:
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Use a non-empty file up to 15 MiB")
    if data.startswith(b"%PDF-"):
        import pypdfium2 as pdf

        result = []
        with pdf.PdfDocument(data) as doc:
            if not 1 <= len(doc) <= MAX_PAGES:
                raise ValueError("Split the PDF into 1–8 pages")
            for page in doc:
                scale = long_edge / max(page.get_size())
                textpage = page.get_textpage()
                try:
                    embedded = textpage.get_text_bounded().strip()[:10000]
                finally:
                    textpage.close()
                result.append(
                    Page(resize(page.render(scale=scale).to_pil(), long_edge=long_edge), embedded)
                )
        return result
    if name.lower().endswith(".docx"):
        from docx import Document
        from docx.table import Table

        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(m.file_size for m in archive.infolist()) > 32 * 1024 * 1024:
                raise ValueError("Expanded DOCX exceeds 32 MiB")
        doc = Document(io.BytesIO(data))
        lines = []
        for block in doc.iter_inner_content():
            if isinstance(block, Table):
                lines.extend(" | ".join(cell.text for cell in row.cells) for row in block.rows)
            else:
                lines.append(block.text)
        text = "\n".join(lines).strip()
        if doc.inline_shapes or not text or len(text) > 10000:
            raise ValueError("For long or image-based DOCX files, export to PDF first")
        return [Page(text=text)]
    with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP", "TIFF"]) as img:
        if getattr(img, "n_frames", 1) != 1:
            raise ValueError("Use PDF for multi-page scans")
        image = resize(img, long_edge=long_edge)
        if orientation == "auto":
            from .orientation import rotation

            angle = rotation(image)
        else:
            angle = int(orientation)
        if angle:
            # Rotate before final resampling to match a manually upright upload.
            upright = ImageOps.exif_transpose(img).rotate(angle, expand=True)
            image = resize(upright, long_edge=long_edge)
        return [Page(image, rotation=angle or 0, orientation_uncertain=angle is None)]


def pages(
    data: bytes,
    name: str,
    *,
    handwritten: bool = False,
    long_edge: int = 1408,
    orientation: str = "0",
) -> list[Page]:
    if orientation not in {"auto", "0", "90", "180", "-90"}:
        raise ValueError("Choose auto, 0, 90, 180 or -90 degrees")
    if long_edge not in (1408, 1792):
        raise ValueError("Choose 1408 or 1792 pixels")
    result = _decode(data, name, long_edge, orientation)
    if handwritten:
        for page in result:
            if page.image is None:
                raise ValueError("For handwriting, upload a photo, scan or PDF.")
            page.handwritten = True
            page.image = ImageOps.autocontrast(page.image, preserve_tone=True)
    return result
