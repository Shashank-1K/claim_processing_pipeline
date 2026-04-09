from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Iterable

import fitz


def render_pdf_pages(pdf_path: Path, image_output_dir: Path, dpi: int = 144) -> list[dict[str, Any]]:
    image_output_dir.mkdir(parents=True, exist_ok=True)
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    pages: list[dict[str, Any]] = []
    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document, start=1):
            image_path = image_output_dir / f"page_{page_index:03d}.png"
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            pixmap.save(str(image_path))

            text = (page.get_text("text") or "").strip()
            pages.append(
                {
                    "page_number": page_index,
                    "image_path": str(image_path),
                    "extracted_text": text,
                }
            )
    return pages


def image_to_data_url(image_path: str | Path) -> str:
    path = Path(image_path)
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def chunked(items: list[Any], size: int) -> Iterable[list[Any]]:
    if size <= 0:
        size = 1
    for idx in range(0, len(items), size):
        yield items[idx : idx + size]
