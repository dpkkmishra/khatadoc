"""Local-only review app. Raw uploads are never saved by this application."""

import json
import os
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .engine import backend, extract, hf_source, reader
from .fields import parse_fields, select_fields, standardize
from .inputs import MAX_BYTES, pages
from .region import LANGUAGES, Mode, decode_crop, read_region
from .schema import Cell, Document, Label, Table, review

STATIC = Path(__file__).parent / "static"
EXAMPLES = Path("examples")
SAVED = json.loads((EXAMPLES / "saved.json").read_text(encoding="utf-8"))
app = FastAPI(title="Indic Invoice Parser", version="1.0.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
if STATIC.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC), name="assets")
inference_lock = threading.Lock()


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/examples")
def examples():
    runtime = "MLX" if backend() == "mlx" else "Transformers"
    if os.getenv("INDIC_INVOICE_PARSER_ADAPTER"):
        runtime += " + LoRA"
        if label := os.getenv("INDIC_INVOICE_PARSER_RUN_LABEL"):
            runtime += f" · {label}"
    model = "Custom model" if os.getenv("INDIC_INVOICE_PARSER_MODEL") else "Qwen3-VL 2B"
    if (backend() == "hf" or os.getenv("INDIC_INVOICE_PARSER_ADAPTER")) and not os.getenv(
        "INDIC_INVOICE_PARSER_MODEL"
    ):
        model = (
            hf_source()[0]
            .split("/")[-1]
            .removesuffix("-Instruct")
            .replace("-2B", " 2B")
            .replace("-4B", " 4B")
        )
    return {
        "backend": backend(),
        "region_languages": LANGUAGES,
        "runtime": f"{model} · {runtime}",
        **SAVED,
    }


@app.get("/api/example/{name}")
def sample(name: str):
    if name not in {row["image"] for row in SAVED["rows"]}:
        raise HTTPException(404)
    return FileResponse(EXAMPLES / name)


@app.post("/api/check")
def check(document: Document):
    clean = standardize(document.root, aliases=False)
    if not clean:
        raise HTTPException(422, "Add at least one business field.")
    return {"document": clean, "issues": review(Document.model_construct(root=clean))}


class Preset(BaseModel):
    fields: str = ""
    include_other: bool = False
    documents: list[dict[Label, Cell | Table] | None]


def read_fields(text):
    try:
        return parse_fields(text)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/preset")
def preset(request: Preset):
    """Reapply field selection to local drafts without running inference again."""
    fields = read_fields(request.fields)
    rows = []
    for document in request.documents:
        if document is None:
            rows.append(None)
            continue
        data = standardize(document, aliases=False)
        selected, sources = select_fields(data, fields, request.include_other)
        rows.append(
            {
                "document": selected,
                "sources": sources,
                "issues": review(Document.model_construct(root=selected)),
            }
        )
    return {"rows": rows, "keys": list(fields)}


@app.post("/api/region")
def region(file: UploadFile, mode: Mode, language: str = ""):
    """Return a suggestion only. The browser owns the destination and any edits."""
    if language and language not in LANGUAGES:
        raise HTTPException(422, "Choose a supported language or leave it automatic.")
    if file.size and file.size > MAX_BYTES:
        raise HTTPException(413, "File exceeds 15 MiB")
    if not inference_lock.acquire(blocking=False):
        raise HTTPException(409, "Another extraction is running. Try again shortly.")
    try:
        try:
            image = decode_crop(file.file.read(MAX_BYTES + 1))
        except Exception as exc:
            raise HTTPException(422, "Select a readable photo area.") from exc
        try:
            return read_region(reader(), image, mode, language)
        except Exception as exc:
            raise HTTPException(503, "Could not read this area with the local model.") from exc
    finally:
        inference_lock.release()


@app.post("/api/extract")
def run(
    file: UploadFile,
    handwritten: bool = False,
    fields: str = Form(""),
    include_other: bool = False,
    orientation: Literal["auto", "0", "90", "-90", "180"] = "auto",
    check_total: bool = True,
    invoice_total_only: bool = False,
    summary: bool = False,
    language: str = "",
):
    if language and language not in LANGUAGES:
        raise HTTPException(422, "Choose a supported language or leave it automatic.")
    preset = read_fields(fields)
    if invoice_total_only and (preset != {"total": []} or include_other or not check_total):
        raise HTTPException(422, "Use the total field alone for a focused invoice read.")
    if file.size and file.size > MAX_BYTES:
        raise HTTPException(413, "File exceeds 15 MiB")
    # PDFium and Metal should not process simultaneous requests in this app.
    if not inference_lock.acquire(blocking=False):
        raise HTTPException(409, "Another extraction is running. Try again shortly.")
    try:
        try:
            inputs = pages(
                file.file.read(MAX_BYTES + 1),
                file.filename or "",
                handwritten=handwritten,
                orientation=orientation,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(422, "Unreadable or unsupported document") from exc
        try:
            for page in inputs:
                page.language = language
                page.summary = summary
            predict = reader()
            return [
                extract(
                    page,
                    predict,
                    fields=preset,
                    include_other=include_other,
                    check_total=check_total,
                    invoice_total_only=invoice_total_only,
                )
                for page in inputs
            ]
        except ImportError as exc:
            raise HTTPException(
                503, "Install the mac or gpu extra to run live extraction."
            ) from exc
        except Exception as exc:
            raise HTTPException(
                503, "Model inference failed. Check the runtime and model path."
            ) from exc
    finally:
        inference_lock.release()
