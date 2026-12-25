"""FastAPI application: mammogram and variant uploads, combined report, sample cases. Uploads are not kept."""

from __future__ import annotations

import os

# Ultralytics otherwise tries to pip-install packages at run time (for example when an
# upload is not a readable image). A demo must never change its own environment.
os.environ.setdefault("YOLO_AUTOINSTALL", "False")
os.environ.setdefault("YOLO_OFFLINE", "True")

import asyncio
import base64
import gzip
import hashlib
import json
import math
import re
import secrets
import tempfile
import warnings
from datetime import datetime, timezone
from contextlib import asynccontextmanager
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

from .inference import LocalInference
from .demo import IMAGE_SVG, imaging_fixture
from .integration import ROOT, adapt_imaging, combined_report, html_report
from .branded import clean_view
from .pdf_report import pdf_report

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
            if isinstance(node, float) and not math.isfinite(node):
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
        self.ingress = asyncio.Semaphore(4)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        try:
            await asyncio.wait_for(self.ingress.acquire(), timeout=1)
        except TimeoutError:
            return await JSONResponse({'detail': 'Upload capacity reached'}, status_code=429)(scope, receive, send)
        try:
            return await self._call(scope, receive, send)
        finally:
            self.ingress.release()

    async def _call(self, scope, receive, send):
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
        token = os.environ.get('ANKH_ACCESS_TOKEN')
        if token and scope['path'] != '/health':
            auth = headers.get(b'authorization', b'').decode('latin1')
            supplied = auth.removeprefix('Bearer ') if auth.startswith('Bearer ') else ''
            if auth.startswith('Basic '):
                try:
                    supplied = base64.b64decode(auth[6:], validate=True).decode().split(':', 1)[1]
                except (ValueError, UnicodeError, IndexError):
                    supplied = ''
            if not secrets.compare_digest(supplied.encode(), token.encode()):
                return await JSONResponse({'detail': 'Authentication required'}, status_code=401,
                    headers={'WWW-Authenticate': 'Basic realm="ANKH research"', 'Cache-Control': 'no-store'})(scope, receive, send)
        origin = headers.get(b"origin")
        host = headers.get(b"host", b"")
        if (
            scope["method"] == "POST"
            and origin
            and origin not in (b"http://" + host, b"https://" + host)
        ):
            return await reject(403, "Cross-origin research uploads are not allowed")
        limit = (
            42_000_000
            if scope["path"] == "/api/analyze"
            else 21_000_000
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
                        b"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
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
    # Ignore parameters such as "; charset=utf-8" that some browsers add.
    if (file.content_type or "").split(";")[0].strip().lower() not in types:
        raise HTTPException(415, "Unsupported upload media type")
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, "File exceeds byte limit")
    if not data:
        raise HTTPException(422, "Empty upload")
    return data


# Full-field CBIS-DDSM scans reach about 25-35 MP; Pillow's decompression-bomb
# check (about 89 MP) still applies on top of this limit.
MAX_IMAGE_PIXELS = 40_000_000


def is_png_or_jpeg(data):
    return data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"))


def to_8bit_rgb(image):
    """RGB copy for the models. 16-bit and float scans are scaled to 0-255 instead of clipped
    (a plain convert('RGB') turns a 16-bit mammogram almost white)."""
    if image.mode in ("I;16", "I;16B", "I;16L", "I", "F"):
        image = image.convert("F")
        low, high = image.getextrema()
        scale = 255.0 / (high - low) if high > low else 0.0
        image = image.point(lambda v: (v - low) * scale).convert("L")
    return image.convert("RGB")


def local_upload_provenance(data, filename):
    """Provenance for a VCF uploaded without a provenance JSON (the usual case for a user).

    Everything is read from the file itself; nothing is invented about where it came from:
    the record says it is a local upload with no source URL."""
    text = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
    header = {}
    for line in text[:2_000_000].decode("utf-8", "replace").splitlines():
        if not line.startswith("##"):
            break
        key, _, value = line[2:].partition("=")
        header.setdefault(key.strip(), value.strip())
    version = header.get("fileformat", "")
    if not re.fullmatch(r"VCFv4\.[0-3]", version):
        raise ValueError("This does not look like a VCF file: the first line must be ##fileformat=VCFv4.x")
    build = header.get("reference", "")
    if build not in ("GRCh37", "GRCh38"):
        raise ValueError(
            "The VCF header must contain the line ##reference=GRCh38 (or GRCh37) so variants can be "
            "matched to ClinVar. Add that line near the top of the file and upload again."
        )
    return {
        "source_accession": "local-upload-" + hashlib.sha256(data).hexdigest()[:12],
        "provider": "Local file uploaded in the dashboard (no source provenance supplied)",
        # The schema needs an HTTPS URL; this placeholder says plainly that there is none.
        "download_url": "https://localhost/no-source-url-local-upload",
        "version": "local-upload",
        "format_version": version,
        "reference_build": build,
        "sha256": hashlib.sha256(data).hexdigest(),
        "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "access": "user_authorized",
        "file_format": "VCF",
        "sample_type": "unknown",
    }


def preview_image(data, expected):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if (
                    image.format not in ("PNG", "JPEG")
                    or image.width * image.height > MAX_IMAGE_PIXELS
                ):
                    raise ValueError("Preview supports PNG/JPEG up to 40 megapixels")
                if image.size != (expected["width"], expected["height"]):
                    raise ValueError("Image dimensions do not match imaging JSON")
                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError("Animated/multiframe images unsupported")
                image.load()
                image = to_8bit_rgb(image)
                image.thumbnail((1200, 1200))  # keeps responses well under 4.5 MB (Vercel limit)
                out = BytesIO()
                image.save(
                    out, format="PNG"
                )  # strip uploaded metadata; no persistent image file
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode(
            "ascii"
        )
    # ImportError: once ultralytics is loaded, its patched Image.open answers an unreadable
    # file by importing pi_heif, which is not installed.
    except (
        UnidentifiedImageError,
        ImportError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
    ) as exc:
        raise ValueError("Invalid or oversized PNG/JPEG preview") from exc


class CatalogSet:
    """Look an allele up in several ClinVar catalogs; conflicting answers are an error."""

    def __init__(self, catalogs):
        self.catalogs = catalogs
        self.source = catalogs[0].source

    def lookup(self, *args):
        matches = [c.lookup(*args) for c in self.catalogs]
        matches = [v for v in matches if v is not None]
        if len(matches) > 1 and any(v != matches[0] for v in matches[1:]):
            raise ValueError('Conflicting local catalog evidence requires curation')
        return matches[0] if matches else None


def create_app(data_dir=None, *, imaging_runner=None):
    @asynccontextmanager
    async def lifespan(app):
        # Opt-in (the demo server sets ANKH_WARMUP=1): start loading the models at once
        # so the first upload does not wait about a minute.
        if os.environ.get("ANKH_WARMUP") == "1" and hasattr(app.state.imaging_runner, "warm_up"):
            app.state.imaging_runner.warm_up()
        yield

    app = FastAPI(
        title="ANKH independent research evidence",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    hosts = os.getenv('ANKH_ALLOWED_HOSTS', 'localhost,127.0.0.1,[::1],testserver').split(',')
    # ANKH_HOSTED=1 is the deliberate public demo (Vercel): anyone may try it, uploads are
    # processed in memory/temp files and never kept. Otherwise remote hosts need a token.
    hosted = os.getenv('ANKH_HOSTED') == '1'
    if not hosted and any(h not in ('localhost', '127.0.0.1', '[::1]', 'testserver') for h in hosts) and not os.getenv('ANKH_ACCESS_TOKEN'):
        raise ValueError('Nonlocal hosts require ANKH_ACCESS_TOKEN')
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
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
    runner = imaging_runner or LocalInference()
    app.state.imaging_runner = runner
    if catalog:
        catalogs = [catalog]
        for source in MANIFEST.get('additional_catalogs', []):
            path = directory / source['file_name']
            if path.exists():
                catalogs.append(ClinVarCatalog(path, source))
        catalog = CatalogSet(catalogs)
    app.state.catalog = catalog
    app.state.data_dir = directory
    samples_root = (
        Path(os.environ["ANKH_SAMPLES_DIR"]).resolve()
        if os.environ.get("ANKH_SAMPLES_DIR")
        else directory / "samples" if directory else None
    )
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
            "imaging_ready": bool(imaging_runner or getattr(runner, "configured", False)),
            # off | idle | loading | ready | failed (a test stub runner counts as ready)
            "imaging_state": getattr(runner, "state", "ready" if imaging_runner else "off"),
            "imaging_error": getattr(runner, "error", None),
            "demo_ready": directory is not None,
            "hosted": hosted,
            "upload_limit_bytes": int(os.getenv("ANKH_MAX_UPLOAD_BYTES", "20000000")),
            "linkage_status": "unpaired_demo",
            "patient_specific_confirmation": False,
        }

    # results/ holds saved outputs of the frozen models for the sample mammograms (instant demo).
    sample_types = {'mammograms': ('.jpg', '.png'), 'vcf': ('.vcf', '.json'), 'results': ('.json',)}

    def sample_files(kind):
        folder = samples_root / kind if samples_root else None
        if not folder or not folder.is_dir():
            return []
        return sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in sample_types[kind])

    @app.get('/api/samples')
    def samples():
        """Sample mammograms and VCF profiles prepared for the demo (empty lists if none)."""
        return {kind: sample_files(kind) for kind in sample_types}

    @app.get('/api/samples/{kind}/{name}')
    def sample(kind: str, name: str, download: bool = False):
        # Only names that the listing returns are served: no path is built from user text.
        if kind not in sample_types or name not in sample_files(kind):
            raise HTTPException(404, 'Unknown sample')
        if download:
            # An attachment header makes every browser save the file (Safari ignores the
            # link's download attribute for text it can show).
            return FileResponse(samples_root / kind / name, filename=name, media_type='application/octet-stream')
        return FileResponse(samples_root / kind / name)

    @app.get('/api/example-vcf')
    def example_vcf():
        """The one-line example layout shown in "What a VCF looks like", as a download."""
        return FileResponse(
            ROOT / 'dashboard/static/example.vcf', filename='example.vcf', media_type='application/octet-stream'
        )

    @app.get("/")
    def index():
        return FileResponse(ROOT / "dashboard/static/index.html")

    @app.post("/api/parse-variants")
    async def parse_variants(
        file: Annotated[UploadFile, File()],
        provenance: Annotated[str, Form(max_length=MAX_PROVENANCE)],
        file_format: Annotated[Literal["VCF", "MAF"], Form()],
        allow_unfiltered: Annotated[bool, Form()] = False,
        allow_complex: Annotated[bool, Form()] = False,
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
                        allow_complex=allow_complex,
                    )
                    if len(result["variants"]) > 2000:
                        raise ValueError("Dashboard limit is 2000 retained variants")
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

    @app.get('/api/schema')
    def contract():
        return JSONResponse(json.loads((ROOT / 'dashboard/schemas/multimodal.v1.schema.json').read_text()))

    @app.post('/api/analyze')
    async def analyze(
        mammogram: Annotated[UploadFile | None, File()] = None,
        file: Annotated[UploadFile | None, File()] = None,
        provenance: Annotated[str | None, Form(max_length=MAX_PROVENANCE)] = None,
        file_format: Annotated[Literal['VCF', 'MAF'], Form()] = 'VCF',
        allow_unfiltered: Annotated[bool, Form()] = False,
        input_kind: Annotated[Literal['research_image', 'synthetic_fixture'], Form()] = 'research_image',
    ):
        try:
            if not mammogram and not file:
                raise HTTPException(422, 'Supply a mammogram and/or VCF/MAF')
            if mammogram and not (imaging_runner or getattr(runner, 'configured', False)):
                raise HTTPException(503, 'Imaging models are not set up on this server. Start it with scripts\\run_demo.ps1 so the weights are downloaded and checked.')
            if file and not provenance:
                name = (file.filename or '').lower()
                if not name.endswith(('.vcf', '.vcf.gz')):
                    raise HTTPException(422, 'A MAF file needs its provenance JSON (Advanced tools). Plain VCF files work without one.')
                data = await file.read(MAX_FILE + 1)
                if not data:
                    raise HTTPException(422, 'The VCF file is empty')
                if len(data) > MAX_FILE:
                    raise HTTPException(413, 'The VCF file is larger than 20 MB')
                provenance = json.dumps(local_upload_provenance(data, file.filename))
                file_format = 'VCF'
                await file.seek(0)
            raw = await upload_bytes(mammogram, max_bytes=MAX_FILE, types={'image/png', 'image/jpeg'}, suffixes=('.png', '.jpg', '.jpeg')) if mammogram else None

            if raw is not None and not is_png_or_jpeg(raw):
                raise HTTPException(422, 'The mammogram file is not a PNG or JPEG image (it may be damaged or renamed)')

            def infer():
                # Decode and strip metadata before any model sees the image.
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter('error', Image.DecompressionBombWarning)
                        with Image.open(BytesIO(raw)) as image:
                            expected = {'width': image.width, 'height': image.height}
                except Exception as exc:
                    raise ValueError('The mammogram could not be read as a PNG/JPEG image (damaged file or more than 40 megapixels)') from exc
                if expected['width'] * expected['height'] > MAX_IMAGE_PIXELS:
                    raise ValueError(f"The mammogram is {expected['width']}x{expected['height']} pixels; the limit is 40 megapixels. Resize it and try again")
                preview = preview_image(raw, expected)
                with tempfile.TemporaryDirectory(prefix='ankh-image-') as tmp:
                    path = Path(tmp) / 'input.png'
                    path.write_bytes(base64.b64decode(preview.split(',', 1)[1]))
                    # Retain original pixel dimensions for model coordinate accuracy.
                    with Image.open(BytesIO(raw)) as original:
                        to_8bit_rgb(original).save(path, format='PNG')
                    original, source = runner(path)
                    source = dict(source, input_kind=input_kind)
                    explain = source.pop('explain', None)
                    segmentation = source.pop('segmentation', None)
                    if (original['image']['width'], original['image']['height']) != (expected['width'], expected['height']):
                        raise ValueError('Imaging processor returned inconsistent dimensions')
                    original['image']['path'] = 'temporary-upload'
                    adapt_imaging(original, source)
                return original, source, preview, explain, segmentation

            genomic_task = parse_variants(file, provenance, file_format, allow_unfiltered, True) if file else asyncio.sleep(0, result=None)
            image_task = compute(infer) if raw else asyncio.sleep(0, result=None)
            outcomes = await asyncio.gather(genomic_task, image_task, return_exceptions=True)
            # Wait for both jobs (and temporary cleanup) before returning failures.
            for result in outcomes:
                if isinstance(result, Exception):
                    if isinstance(result, (HTTPException, ValueError)):
                        raise result
                    raise HTTPException(503, 'The imaging models failed to run (' + type(result).__name__ + '). Check the server window for details.')
            genomic, image_result = outcomes
            payload = {'genomics': genomic}
            preview = explain = None
            if image_result:
                payload['imaging'], payload['imaging_provenance'], preview, explain, segmentation = image_result
                if segmentation:
                    payload['segmentation'] = segmentation
            result = await compute(combined_report, payload, catalog)
            return {'request': payload, 'report': result, 'preview': preview, 'explain': explain,
                    'warning': 'Unverified patient pairing; no clinical diagnosis or subtype confirmation'}
        finally:
            if mammogram:
                await mammogram.close()
            if file:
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
        request: Request, format: Literal["json", "html", "pdf"] = "html"
    ):
        payload = await report_input(request)
        # Optional: the dashboard's own plain-language page (+ scan picture) for the HTML file.
        view = payload.pop("view", None) if isinstance(payload, dict) else None
        if view is not None:
            try:
                view = clean_view(view)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
        result = await compute(combined_report, payload, catalog)
        headers = {
            "Content-Disposition": f'attachment; filename="ankh-independent-report.{format}"'
        }
        if format == "json":
            return JSONResponse(result, headers=headers)
        if format == "pdf":
            pdf = await compute(pdf_report, result, view)
            return Response(pdf, media_type="application/pdf", headers=headers)
        return HTMLResponse(html_report(result, view), headers=headers)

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
    async def demo(source: Literal["clinvar", "maf-1", "maf-2", "archived-clinvar"] = "clinvar"):
        if not directory:
            raise HTTPException(
                503,
                "Public demo unavailable: acquire verified examples and set ANKH_PUBLIC_DEMO_DIR before startup",
            )
        src = (
            MANIFEST["clinvar_subset"]
            if source in ("clinvar", "archived-clinvar")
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
        preview = '/api/demo/image.svg'
        label = 'Synthetic imaging + genuine public genomic examples; 5+5 are variant classifications, not patient diagnoses'
        if source == 'archived-clinvar':
            try:
                folder = directory / 'archived-imaging'
                def read_bounded(name, limit):
                    path = folder/name
                    if path.stat().st_size > limit:
                        raise ValueError('Archived demonstration exceeds byte limit')
                    return path.read_bytes()
                original = strict_json(read_bounded('imaging.json', MAX_JSON))
                prov = strict_json(read_bounded('imaging-provenance.json', MAX_PROVENANCE))
                adapt_imaging(original, prov)
                preview = await compute(preview_image, read_bounded('preview.jpg', MAX_FILE), original['image'])
                label = 'Archived development mammogram presentation adapter + genuine ClinVar; unpaired demonstration, no new imaging inference or clinical validation'
            except OSError as exc:
                raise HTTPException(503, 'Prepare the archived demonstration inputs before selecting this option') from exc
        payload = {
            "case_id": "archived-development-unpaired-clinvar" if source == "archived-clinvar" else "synthetic-imaging-unpaired-public-genomics",
            "imaging": original,
            "imaging_provenance": prov,
            "genomics": genomic,
        }
        result = await compute(combined_report, payload, catalog)
        return {
            "request": payload,
            "report": result,
            "preview_url": preview,
            "demo_label": label,
        }

    app.mount(
        "/static", StaticFiles(directory=ROOT / "dashboard/static"), name="static"
    )
    return app


app = create_app()

