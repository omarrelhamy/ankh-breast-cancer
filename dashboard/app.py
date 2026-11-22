"""Minimal local FastAPI application. No inference, database, outbound lookup or upload retention."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import tempfile
import warnings
from functools import partial
from io import BytesIO
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError as ModelError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from genomics.pipeline import ClinVarCatalog, process_variants

from .demo import IMAGE_SVG, imaging_fixture
from .integration import ROOT, adapt_imaging, combined_report, html_report

MAX_FILE = 20_000_000
MAX_JSON = 4_000_000
MAX_PROVENANCE = 100_000
MANIFEST = json.loads(
    (ROOT / "genomics/sources/public_demo_manifest.json").read_text(encoding="utf-8")
)


def strict_json(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON keys")
            result[key] = value
        return result

    def bad_constant(value):
        raise ValueError("Nonfinite JSON number")

    try:
        value = json.loads(data, object_pairs_hook=pairs, parse_constant=bad_constant)

        def finite(node, depth=0):
            if depth > 40:
                raise ValueError("JSON nesting limit exceeded")
            if isinstance(node, float) and not __import__("math").isfinite(node):
                raise ValueError("Nonfinite JSON number")
            if isinstance(node, dict):
                for v in node.values():
                    finite(v, depth + 1)
            elif isinstance(node, list):
                for v in node:
                    finite(v, depth + 1)

        finite(value)
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid UTF-8 JSON") from exc


class InputBoundary:
    """Count actual bytes including chunked requests before multipart/JSON parsing."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])

        async def reject(status, message):
            await JSONResponse({"detail": message}, status_code=status)(
                scope, receive, send
            )

        if headers.get(b"content-encoding", b"identity") != b"identity":
            return await reject(
                415,
                "Encoded HTTP request bodies are unsupported; upload a .gz file normally",
            )
        origin = headers.get(b"origin")
        host = headers.get(b"host", b"")
        if (
            scope["method"] == "POST"
            and origin
            and origin not in (b"http://" + host, b"https://" + host)
        ):
            return await reject(403, "Cross-origin research uploads are not allowed")
        limit = (
            21_000_000
            if scope["path"] == "/api/parse-variants"
            else 25_000_000
            if scope["path"] == "/api/imaging"
            else MAX_JSON
        )
        chunks, count = [], 0
        if scope["method"] == "POST":
            try:
                if int(headers.get(b"content-length", b"0")) > limit:
                    return await reject(413, "Request exceeds endpoint byte limit")
                while True:
                    message = await asyncio.wait_for(receive(), timeout=30)
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    count += len(chunk)
                    if count > limit:
                        return await reject(413, "Request exceeds endpoint byte limit")
                    chunks.append(chunk)
                    if not message.get("more_body", False):
                        break
            except ValueError:
                return await reject(400, "Invalid Content-Length")
            except TimeoutError:
                return await reject(408, "Upload timed out")
        body = b"".join(chunks)
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        async def secure_send(message):
            if message["type"] == "http.response.start":
                message["headers"] += [
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                    (
                        b"content-security-policy",
                        b"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
                    ),
                ]
            await send(message)

        return await self.app(
            scope, replay if scope["method"] == "POST" else receive, secure_send
        )


async def upload_bytes(file, *, max_bytes, types, suffixes):
    name = file.filename or ""
    if (
        not name
        or "/" in name
        or "\\" in name
        or not any(name.lower().endswith(s) for s in suffixes)
    ):
        raise HTTPException(415, "Unsupported or unsafe upload filename")
    if file.content_type not in types:
        raise HTTPException(415, "Unsupported upload media type")
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, "File exceeds byte limit")
    if not data:
        raise HTTPException(422, "Empty upload")
    return data


def preview_image(data, expected):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if (
                    image.format not in ("PNG", "JPEG")
                    or image.width * image.height > 16_000_000
                ):
                    raise ValueError("Preview supports PNG/JPEG up to 16 megapixels")
                if image.size != (expected["width"], expected["height"]):
                    raise ValueError("Image dimensions do not match imaging JSON")
                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError("Animated/multiframe images unsupported")
                image.load()
                image = image.convert("RGB")
                image.thumbnail((1600, 1600))
                out = BytesIO()
                image.save(
                    out, format="PNG"
                )  # strip uploaded metadata; no persistent image file
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode(
            "ascii"
        )
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
    ) as exc:
        raise ValueError("Invalid or oversized PNG/JPEG preview") from exc


def create_app(data_dir=None):
    app = FastAPI(
        title="ANKH independent research evidence",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"],
    )
    app.add_middleware(InputBoundary)
    directory = (
        Path(data_dir or os.environ["ANKH_PUBLIC_DEMO_DIR"]).resolve()
        if data_dir or os.environ.get("ANKH_PUBLIC_DEMO_DIR")
        else None
    )
    catalog = (
        ClinVarCatalog(
            directory / MANIFEST["clinvar_subset"]["file_name"],
            MANIFEST["clinvar_subset"],
        )
        if directory
        else None
    )
    app.state.catalog = catalog
    app.state.data_dir = directory
    gate = asyncio.Semaphore(2)

    async def compute(function, *args, **kwargs):
        try:
            await asyncio.wait_for(gate.acquire(), timeout=1)
        except TimeoutError as exc:
            raise HTTPException(429, "Research processor busy; retry shortly") from exc
        try:
            return await run_in_threadpool(partial(function, *args, **kwargs))
        finally:
            gate.release()

    @app.exception_handler(RequestValidationError)
    async def request_error(request, exc):
        return JSONResponse(
            {
                "detail": "Invalid request fields",
                "fields": [list(e["loc"]) for e in exc.errors()],
            },
            status_code=422,
        )

    @app.exception_handler(ValueError)
    async def value_error(request, exc):
        # Avoid echoing uploaded text or Pydantic input values in error responses/logs.
        detail = (
            "Invalid structured input"
            if isinstance(exc, ModelError)
            else str(exc)[:200]
        )
        return JSONResponse({"detail": detail}, status_code=422)

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "scope": "research_only",
            "catalog_ready": catalog is not None,
            "demo_ready": directory is not None,
            "linkage_status": "unpaired_demo",
            "patient_specific_confirmation": False,
        }

    @app.get("/")
    def index():
        return FileResponse(ROOT / "dashboard/static/index.html")

    @app.post("/api/parse-variants")
    async def parse_variants(
        file: Annotated[UploadFile, File()],
        provenance: Annotated[str, Form(max_length=MAX_PROVENANCE)],
        file_format: Annotated[Literal["VCF", "MAF"], Form()],
        allow_unfiltered: Annotated[bool, Form()] = False,
    ):
        try:
            suffixes = (
                (".vcf", ".vcf.gz") if file_format == "VCF" else (".maf", ".maf.gz")
            )
            data = await upload_bytes(
                file,
                max_bytes=MAX_FILE,
                suffixes=suffixes,
                types={
                    "text/plain",
                    "text/tab-separated-values",
                    "application/octet-stream",
                    "application/gzip",
                    "application/x-gzip",
                    "text/vcf",
                    "text/x-vcf",
                    "application/vcf",
                    "text/vcard",  # Browsers may associate .vcf with vCard MIME.
                    "text/x-vcard",
                },
            )
            source = strict_json(provenance)

            def parse():
                with tempfile.TemporaryDirectory(prefix="ankh-upload-") as tmp:
                    path = Path(tmp) / (
                        "input.vcf" if file_format == "VCF" else "input.maf"
                    )
                    path.write_bytes(data)
                    result = process_variants(
                        path,
                        source,
                        file_format=file_format,
                        catalog=catalog,
                        allow_unfiltered=allow_unfiltered,
                    )
                    if len(result["variants"]) > 1000:
                        raise ValueError("Dashboard limit is 1000 retained variants")
                    result["verification"] = {
                        "original_input_bytes": "sha256_verified_during_this_request",
                        "reference_assertions": "checked_against_local_catalog"
                        if catalog
                        else "catalog_unavailable",
                    }
                    return result

            return await compute(parse)
        finally:
            await file.close()

    @app.post("/api/imaging")
    async def imaging(
        imaging_json: Annotated[UploadFile, File()],
        provenance: Annotated[str, Form(max_length=MAX_PROVENANCE)],
        image: Annotated[UploadFile | None, File()] = None,
    ):
        try:
            data = await upload_bytes(
                imaging_json,
                max_bytes=MAX_JSON,
                types={"application/json", "text/plain"},
                suffixes=(".json",),
            )
            original = strict_json(data)
            adapted = adapt_imaging(original, strict_json(provenance))
            preview = None
            if image:
                raw = await upload_bytes(
                    image,
                    max_bytes=MAX_FILE,
                    types={"image/png", "image/jpeg"},
                    suffixes=(".png", ".jpg", ".jpeg"),
                )
                preview = await compute(preview_image, raw, original["image"])
            return {
                "imaging": adapted,
                "preview": preview,
                "warning": "JSON and preview do not establish patient identity or imaging/genomic linkage",
            }
        finally:
            await imaging_json.close()
            if image:
                await image.close()

    async def report_input(request):
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "Expected application/json")
        return strict_json(await request.body())

    @app.post("/api/report")
    async def report(request: Request):
        return await compute(combined_report, await report_input(request), catalog)

    @app.post("/api/report/download")
    async def download_report(
        request: Request, format: Literal["json", "html"] = "html"
    ):
        result = await compute(combined_report, await report_input(request), catalog)
        headers = {
            "Content-Disposition": f'attachment; filename="ankh-independent-report.{format}"'
        }
        if format == "json":
            return JSONResponse(result, headers=headers)
        return HTMLResponse(html_report(result), headers=headers)

    @app.get("/api/demo/imaging")
    def synthetic_imaging():
        original, provenance = imaging_fixture()
        return {
            "imaging": original,
            "imaging_provenance": provenance,
            "preview_url": "/api/demo/image.svg",
            "label": "Synthetic imaging fixture; no model inference",
        }

    @app.get("/api/demo/image.svg")
    def synthetic_image():
        return Response(IMAGE_SVG, media_type="image/svg+xml")

    @app.get("/api/demo")
    async def demo(source: Literal["clinvar", "maf-1", "maf-2"] = "clinvar"):
        if not directory:
            raise HTTPException(
                503,
                "Public demo unavailable: acquire verified examples and set ANKH_PUBLIC_DEMO_DIR before startup",
            )
        src = (
            MANIFEST["clinvar_subset"]
            if source == "clinvar"
            else MANIFEST["gdc_mafs"][int(source[-1]) - 1]
        )
        try:
            genomic = await compute(
                process_variants,
                directory / src["file_name"],
                src,
                file_format=src["file_format"],
                catalog=catalog,
                allow_unfiltered=True,
            )
        except OSError as exc:
            raise HTTPException(
                503,
                "Configured public demo file unavailable; reacquire verified examples",
            ) from exc
        original, prov = imaging_fixture()
        payload = {
            "case_id": "synthetic-imaging-unpaired-public-genomics",
            "imaging": original,
            "imaging_provenance": prov,
            "genomics": genomic,
        }
        result = await compute(combined_report, payload, catalog)
        return {
            "request": payload,
            "report": result,
            "preview_url": "/api/demo/image.svg",
            "demo_label": "Synthetic imaging + genuine public genomic examples; 5+5 are variant classifications, not patient diagnoses",
        }

    app.mount(
        "/static", StaticFiles(directory=ROOT / "dashboard/static"), name="static"
    )
    return app


app = create_app()
