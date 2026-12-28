"""Branded front page for the downloadable report (ANKH design system v2).

The dashboard sends the plain-language text it already shows on the Report screen
(``view``), plus an optional picture of the scan with the AI's boxes (``figure``).
Everything here is escaped and re-checked: the file stays script-free and
self-contained (fonts and the picture are inlined), so it opens offline and prints.
The technical evidence below the front page still comes only from the server's own
report, never from ``view``.
"""

import base64
import binascii
from datetime import datetime, timezone
from html import escape
from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError

FONTS = Path(__file__).parent / "static" / "fonts"
LOOKS = ("likely", "unsure", "clear")
MAX_TEXT = 600
MAX_FINDINGS = 20
MAX_FIGURE_BYTES = 1_500_000
LABEL_KEYS = (
    "kicker", "title", "scan", "findings", "score", "genes", "risk", "unknown", "ok",
    "next", "tech", "tech_note", "made", "notdx", "disclaimer", "truth",
)

# Same shapes as the dashboard: red triangle, amber diamond, ink ring. Never green.
SHAPES = {
    "likely": '<path d="M12 3.5 21 19.5H3z"/>',
    "unsure": '<path d="M12 2.8 21.2 12 12 21.2 2.8 12z"/>',
    "clear": '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2.4"/>',
}
ANKH = (
    '<svg class="mark" viewBox="0 0 24 24" aria-hidden="true"><ellipse cx="12" cy="7.2" rx="4.4" ry="5.2"/>'
    '<path d="M12 12.4V22.5M6.4 15.2h11.2"/><circle cx="12" cy="7.2" r="1.3" fill="currentColor" stroke="none"/></svg>'
)


def e(value):
    return escape(str(value), quote=True)


def _text(value, limit=MAX_TEXT):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError("Report view text must be a string")
    value = str(value).strip()
    if len(value) > limit:
        raise ValueError("Report view text too long")
    return value


def _look(value):
    if value not in LOOKS:
        raise ValueError("Unknown result look")
    return value


def clean_figure(value):
    """Accept a PNG/JPEG data URL, check it decodes, re-encode it (drops metadata)."""
    if not isinstance(value, str):
        raise ValueError("Figure must be a data URL")
    head, _, data = value.partition(",")
    if head not in ("data:image/jpeg;base64", "data:image/png;base64"):
        raise ValueError("Figure must be a PNG or JPEG data URL")
    try:
        raw = base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Figure is not valid base64") from exc
    if len(raw) > MAX_FIGURE_BYTES:
        raise ValueError("Figure too large")
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in ("PNG", "JPEG") or image.width > 2400 or image.height > 2400:
                raise ValueError("Figure must be PNG/JPEG up to 2400 px")
            image.load()
            image = image.convert("RGB")
            image.thumbnail((1400, 1400))
            out = BytesIO()
            image.save(out, format="JPEG", quality=86)
    # ImportError: see preview_image in app.py.
    except (UnidentifiedImageError, ImportError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Figure is not a readable image") from exc
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def clean_view(view):
    """Validate the dashboard's view. Unknown keys are refused, every string is capped."""
    if not isinstance(view, dict) or set(view) - {
        "lang", "labels", "case", "verdict", "truth", "findings", "genes", "next", "figure",
    }:
        raise ValueError("Unsupported report view fields")
    lang = view.get("lang", "en")
    if lang not in ("en", "ar"):
        raise ValueError("Unsupported report language")
    labels = view.get("labels") or {}
    if not isinstance(labels, dict) or set(labels) - set(LABEL_KEYS):
        raise ValueError("Unsupported report labels")
    out = {
        "lang": lang,
        "labels": {k: _text(labels.get(k, "")) for k in LABEL_KEYS},
        "case": _text(view.get("case", ""), 200),
        "truth": _text(view.get("truth", "")),
    }
    verdict = view.get("verdict")
    if not isinstance(verdict, dict):
        raise ValueError("Report view needs a verdict")
    out["verdict"] = {"look": _look(verdict.get("look")), "word": _text(verdict.get("word", ""), 120), "text": _text(verdict.get("text", ""))}
    findings = view.get("findings") or []
    if not isinstance(findings, list) or len(findings) > MAX_FINDINGS:
        raise ValueError("Too many findings")
    out["findings"] = []
    for f in findings:
        if not isinstance(f, dict):
            raise ValueError("Finding must be an object")
        out["findings"].append({
            "n": _text(f.get("n", ""), 8),
            "look": _look(f.get("look")),
            "label": _text(f.get("label", ""), 120),
            "meta": _text(f.get("meta", ""), 200),
            "score": _text(f.get("score", ""), 8),
            "why": _text(f.get("why", "")),
        })
    genes = view.get("genes")
    if genes is not None:
        if not isinstance(genes, dict):
            raise ValueError("Genes must be an object")
        out["genes"] = {k: _text(genes.get(k, ""), 120 if k != "text" else MAX_TEXT) for k in ("word", "text", "risk", "unknown", "ok")}
    nxt = view.get("next") or {}
    if not isinstance(nxt, dict):
        raise ValueError("Next step must be an object")
    out["next"] = {"head": _text(nxt.get("head", ""), 200), "text": _text(nxt.get("text", ""))}
    out["figure"] = clean_figure(view["figure"]) if view.get("figure") else None
    return out


def _font(family, file, weight, style="normal"):
    data = base64.b64encode((FONTS / file).read_bytes()).decode("ascii")
    return (
        f'@font-face{{font-family:"{family}";src:url(data:font/woff2;base64,{data}) format("woff2");'
        f"font-weight:{weight};font-style:{style}}}"
    )


def fonts(lang):
    faces = [
        _font("Instrument Serif", "instrument-serif.woff2", 400),
        _font("Hanken Grotesk", "hanken-grotesk.woff2", "400 700"),
        _font("Geist Mono", "geist-mono.woff2", "400 500"),
    ]
    if lang == "ar":
        faces += [
            _font("Noto Naskh Arabic", "noto-naskh-arabic.woff2", "500 700"),
            _font("IBM Plex Sans Arabic", "plex-sans-arabic-400.woff2", 400),
            _font("IBM Plex Sans Arabic", "plex-sans-arabic-600.woff2", 600),
        ]
    return "".join(faces)


CSS = """
:root{--bg:#ede8dd;--surf:#f7f3ea;--surf2:#e3ddcf;--ink:#0b0f1a;--ink2:#464b58;--ink3:#5c606d;
--line:rgba(11,15,26,.16);--line2:rgba(11,15,26,.08);--blue:#2650f0;--likely:#c01a34;--unsure:#f5b83d;
--unsure-text:#8a5a00;--frame:#0a0e17;
--display:"Instrument Serif","Noto Naskh Arabic",serif;--body:"Hanken Grotesk","IBM Plex Sans Arabic",system-ui,sans-serif;
--mono:"Geist Mono",ui-monospace,monospace}
*{box-sizing:border-box}
html{background:var(--bg);-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0 auto;max-width:1040px;padding:40px 32px 56px;font:15px/1.55 var(--body);color:var(--ink)}
:lang(ar) body,body:lang(ar){line-height:1.75}
.hd{display:flex;align-items:center;gap:12px;padding-block-end:20px;border-block-end:1px solid var(--line)}
.mark{width:28px;height:28px;color:var(--blue);fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round}
.word{font:600 15px/1 var(--body);letter-spacing:.22em}
.chip{margin-inline-start:auto;padding:5px 12px;border:1px solid var(--line);border-radius:999px;font:500 12px/1 var(--mono);letter-spacing:.04em;text-transform:uppercase;color:var(--ink2)}
:lang(ar) .chip{font-family:var(--body);text-transform:none;letter-spacing:0}
.meta{display:flex;flex-wrap:wrap;gap:6px 18px;margin-block:22px 4px;font:12.5px/1.4 var(--mono);color:var(--ink3);text-transform:uppercase;letter-spacing:.05em}
:lang(ar) .meta{font-family:var(--body);text-transform:none;letter-spacing:0}
h1{margin:0;font:400 64px/1 var(--display);letter-spacing:-.01em}
:lang(ar) h1{font-weight:600;font-size:46px;line-height:1.3}
h2{margin:0 0 14px;font:600 13px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--ink2)}
:lang(ar) h2{font-family:var(--body);text-transform:none;letter-spacing:0;font-size:15px}
.verdict{display:grid;grid-template-columns:auto 1fr;gap:6px 18px;align-items:center;margin-block:18px 26px}
.verdict .shape{width:46px;height:46px}
.verdict p{grid-column:2;margin:0;max-width:62ch;font-size:17px;color:var(--ink2)}
.likely .shape{color:var(--likely);fill:currentColor}.unsure .shape{color:var(--unsure);fill:currentColor}.clear .shape{color:var(--ink)}
.truth{margin:0 0 26px;padding:12px 16px;border:1px dashed var(--line);border-radius:12px;color:var(--ink2)}
.grid{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:22px;align-items:start}
.card{padding:22px;border:1px solid var(--line);border-radius:18px;background:var(--surf);break-inside:avoid}
.scan{margin:0;padding:0;overflow:hidden;background:var(--frame);border:0;direction:ltr}
.scan img{display:block;width:100%;height:auto}
.scan figcaption{padding:10px 14px;font:12px/1.4 var(--mono);color:#f2eee4;letter-spacing:.05em;text-transform:uppercase;unicode-bidi:plaintext;text-align:start}
:lang(ar) .scan figcaption{font:13px/1.5 var(--body);letter-spacing:0}
ol.f{list-style:none;margin:0;padding:0}
ol.f li{display:grid;grid-template-columns:28px 1fr auto;gap:4px 12px;padding-block:14px;border-block-start:1px solid var(--line2)}
ol.f li:first-child{border:0;padding-block-start:0}
.n{display:grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--ink);color:var(--surf);font:500 12px/1 var(--mono)}
.likely .n{background:var(--likely);color:#fff}.unsure .n{background:var(--unsure);color:var(--ink)}
.lab{font-weight:600}.lab small{margin-inline-start:8px;font-weight:400;color:var(--ink3)}
.why{grid-column:2/4;margin:0;color:var(--ink2)}
.sc{font:400 30px/1 var(--display);text-align:end}.sc small{font:12px var(--mono);color:var(--ink3)}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-block-start:22px}
.gword{display:block;margin-block-end:6px;font:400 30px/1.1 var(--display)}
:lang(ar) .gword{font-weight:600;font-size:24px}
.counts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:16px 0 0;padding:0}
.counts div{padding:10px 12px;border-radius:12px;background:var(--surf2)}
.counts dt{font-size:12.5px;color:var(--ink2)}.counts dd{margin:2px 0 0;font:400 28px/1 var(--display)}
.next{background:var(--blue);color:#fff;border-color:var(--blue)}
.next h2{color:rgba(255,255,255,.78)}.next .head{display:block;margin-block-end:8px;font:400 30px/1.12 var(--display)}
:lang(ar) .next .head{font-weight:600;font-size:24px}
.next p{margin:0;color:rgba(255,255,255,.9)}
.foot{display:flex;gap:10px;align-items:flex-start;margin-block-start:26px;padding-block-start:16px;border-block-start:1px solid var(--line);font-size:13px;color:var(--ink2)}
.foot .mark{width:18px;height:18px;flex:none}
.tech{margin-block-start:40px;padding-block-start:26px;border-block-start:2px solid var(--ink);break-before:page;font-size:13.5px}
.tech h2{margin-block-start:26px}.tech h3{font-size:14px;margin:18px 0 6px}
.tech-title{font:400 30px/1.1 var(--display);margin:6px 0 12px}
.tech p{margin:4px 0}.tech .note{color:var(--ink3)}
aside{margin:12px 0;padding:14px 16px;border-inline-start:4px solid var(--unsure);background:var(--surf);border-radius:0 12px 12px 0}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:8px 10px;text-align:start;border-block-end:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}
th{font:600 11.5px/1.3 var(--mono);text-transform:uppercase;letter-spacing:.05em;color:var(--ink2)}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 var(--mono);padding:12px;background:var(--surf);border-radius:12px}
a{color:var(--ink)}
small.schema{display:block;margin-block-start:16px;font:11.5px var(--mono);color:var(--ink3)}
@media (max-width:760px){body{padding:24px 18px}h1{font-size:44px}.grid,.row2{grid-template-columns:1fr}}
@media print{html{background:#fff}body{padding:0;max-width:none}.card{background:#fff}.next{background:var(--blue)}a{color:inherit}}
"""


def front(view):
    """Plain-language first page, in the visitor's language."""
    L, v = view["labels"], view["verdict"]
    made = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    parts = [
        '<header class="hd">' + ANKH + '<span class="word">ANKH</span><span class="chip">' + e(L["notdx"]) + "</span></header>",
        '<div class="meta"><span>' + e(L["kicker"]) + "</span>"
        + ("<span>" + e(view["case"]) + "</span>" if view["case"] else "")
        + "<span>" + e(L["made"].replace("{date}", made)) + "</span></div>",
        '<section class="verdict ' + v["look"] + '"><svg class="shape" viewBox="0 0 24 24" aria-hidden="true">'
        + SHAPES[v["look"]] + "</svg><h1>" + e(v["word"]) + "</h1><p>" + e(v["text"]) + "</p></section>",
    ]
    if view["truth"]:
        parts.append('<p class="truth"><strong>' + e(L["truth"]) + "</strong> " + e(view["truth"]) + "</p>")
    rows = "".join(
        '<li class="' + f["look"] + '"><span class="n">' + e(f["n"]) + '</span><span class="lab">' + e(f["label"])
        + ("<small>" + e(f["meta"]) + "</small>" if f["meta"] else "") + '</span><span class="sc">' + e(f["score"])
        + "<small>/100</small></span>" + ('<p class="why">' + e(f["why"]) + "</p>" if f["why"] else "") + "</li>"
        for f in view["findings"]
    )
    scan = (
        '<figure class="card scan"><img alt="" src="' + e(view["figure"]) + '"><figcaption dir="auto">' + e(L["scan"]) + "</figcaption></figure>"
        if view["figure"] else ""
    )
    findings = '<section class="card"><h2>' + e(L["findings"]) + '</h2><ol class="f">' + rows + "</ol></section>"
    parts.append('<div class="grid">' + scan + findings + "</div>" if scan else findings)
    row = []
    g = view.get("genes")
    if g:
        row.append(
            '<section class="card"><h2>' + e(L["genes"]) + '</h2><span class="gword">' + e(g["word"]) + "</span><p>" + e(g["text"])
            + '</p><dl class="counts"><div><dt>' + e(L["risk"]) + "</dt><dd>" + e(g["risk"]) + "</dd></div><div><dt>"
            + e(L["unknown"]) + "</dt><dd>" + e(g["unknown"]) + "</dd></div><div><dt>" + e(L["ok"]) + "</dt><dd>"
            + e(g["ok"]) + "</dd></div></dl></section>"
        )
    if view["next"]["head"] or view["next"]["text"]:
        row.append(
            '<section class="card next"><h2>' + e(L["next"]) + '</h2><span class="head">' + e(view["next"]["head"])
            + "</span><p>" + e(view["next"]["text"]) + "</p></section>"
        )
    if row:
        parts.append('<div class="row2">' + "".join(row) + "</div>")
    parts.append('<p class="foot">' + ANKH + "<span>" + e(L["disclaimer"]) + "</span></p>")
    return "".join(parts)
