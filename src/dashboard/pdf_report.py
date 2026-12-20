"""The downloadable report as a real PDF file (A4), in the ANKH design system v2.

Same content as the HTML report: the plain-language first page comes from the dashboard's
``view`` (already checked by ``branded.clean_view``), the technical pages only from the
server's own report. Nothing here computes or rewords a result. The bundled fonts (OFL) are
embedded, and HarfBuzz shapes the text, so Arabic joins and runs right to left.
"""

from __future__ import annotations

import base64
import re
from datetime import datetime, timezone
from io import BytesIO

from fpdf import FPDF
from PIL import Image

from .branded import FONTS

# Design tokens (light theme), as RGB.
INK = (11, 15, 26)
INK2 = (70, 75, 88)
INK3 = (92, 96, 109)
LINE = (214, 213, 209)
SURF = (247, 243, 234)
SURF2 = (227, 221, 207)
BLUE = (38, 80, 240)
LIKELY = (192, 26, 52)
UNSURE = (245, 184, 61)
UNSURE_TEXT = (138, 90, 0)
FRAME = (10, 14, 23)
WHITE = (255, 255, 255)
LOOK_COLOR = {"likely": LIKELY, "unsure": UNSURE, "clear": INK}
LOOK_TEXT = {"likely": LIKELY, "unsure": UNSURE_TEXT, "clear": INK}

PAGE_W, MARGIN = 210, 16
CONTENT_W = PAGE_W - 2 * MARGIN
PT = 0.3528  # mm per point
# Dates and numbers such as 2026-12-20 or 3/4 stay one left-to-right run inside Arabic text
# (the PDF library's bidi step skips that rule, so the run is isolated explicitly).
NUMBER_RUN = re.compile(r"\d+(?:[-/:.,]\d+)+")


class Doc(FPDF):
    def __init__(self, lang):
        super().__init__(format="A4", unit="mm")
        self.lang = lang
        self.rtl = lang == "ar"
        self.set_margins(MARGIN, MARGIN, MARGIN)
        self.set_auto_page_break(True, margin=20)
        self.note, self.note_rtl = "", self.rtl
        self.set_title("ANKH research report")
        self.set_creator("ANKH dashboard")
        f = FONTS
        self.add_font("body", "", f / "hanken-grotesk.woff2", variations={"wght": 400})
        self.add_font("body", "B", f / "hanken-grotesk.woff2", variations={"wght": 650})
        self.add_font("display", "", f / "instrument-serif.woff2")
        self.add_font("mono", "", f / "geist-mono.woff2", variations={"wght": 450})
        if self.rtl:
            self.add_font("ar", "", f / "plex-sans-arabic-400.woff2")
            self.add_font("ar", "B", f / "plex-sans-arabic-600.woff2")
            self.add_font("ardisplay", "", f / "noto-naskh-arabic.woff2", variations={"wght": 700})
        # Latin letters and digits inside Arabic text come from the Latin face.
        self.set_fallback_fonts(["body"], exact_match=False)
        self.direction("rtl" if self.rtl else "ltr")

    # ---- helpers -------------------------------------------------------------------------
    def direction(self, value):
        self.set_text_shaping(True, direction=value)

    def x_at(self, x, w):
        """A box x position measured from the reading start; mirrored for Arabic."""
        return PAGE_W - x - w if self.rtl else x

    def align(self):
        return "R" if self.rtl else "L"

    def face(self, role, size, bold=False):
        if self.rtl:
            family = {"body": "ar", "display": "ardisplay", "mono": "ar"}[role]
        else:
            family = role
        style = "B" if bold and family in ("body", "ar") else ""
        self.set_font(family, style, size)

    def fix(self, text):
        return NUMBER_RUN.sub(lambda m: "\u2066" + m.group(0) + "\u2069", text) if self.rtl else text

    def text_height(self, w, text, size, role="body", bold=False, lh=1.45):
        text = self.fix(text)
        self.face(role, size, bold)
        lines = self.multi_cell(w, size * PT * lh, text=text, dry_run=True, output="LINES", align=self.align())
        return len(lines) * size * PT * lh

    def para(self, x, y, w, text, size, role="body", bold=False, color=INK, lh=1.45, align=None):
        """Write a paragraph in a box that starts at (reading-start x, y); returns its height."""
        if not text:
            return 0
        text = self.fix(text)
        self.face(role, size, bold)
        self.set_text_color(*color)
        self.set_xy(self.x_at(x, w), y)
        self.multi_cell(w, size * PT * lh, text=text, align=align or self.align(), new_x="LMARGIN", new_y="NEXT")
        return self.get_y() - y

    def card(self, x, y, w, h, fill=SURF, border=LINE, r=4):
        self.set_fill_color(*fill)
        self.set_draw_color(*border)
        self.set_line_width(0.25)
        self.rect(self.x_at(x, w), y, w, h, style="DF", round_corners=True, corner_radius=r)

    def shape(self, look, x, y, s):
        """Result shape: red triangle, amber diamond, ink ring. Never green."""
        x = self.x_at(x, s)
        color = LOOK_COLOR[look]
        self.set_fill_color(*color)
        self.set_draw_color(*color)
        if look == "likely":
            self.polygon([(x + s / 2, y + s * 0.08), (x + s * 0.96, y + s * 0.9), (x + s * 0.04, y + s * 0.9)], style="F")
        elif look == "unsure":
            self.polygon([(x + s / 2, y), (x + s, y + s / 2), (x + s / 2, y + s), (x, y + s / 2)], style="F")
        else:
            self.set_line_width(s * 0.1)
            self.ellipse(x + s * 0.12, y + s * 0.12, s * 0.76, s * 0.76, style="D")

    def ankh(self, x, y, s):
        """The ankh mark (ring above a cross), in blue."""
        self.set_draw_color(*BLUE)
        self.set_line_width(s * 0.085)
        self.ellipse(x + s * 0.32, y + s * 0.08, s * 0.36, s * 0.44, style="D")
        self.line(x + s / 2, y + s * 0.52, x + s / 2, y + s * 0.96)
        self.line(x + s * 0.27, y + s * 0.64, x + s * 0.73, y + s * 0.64)

    def footer(self):
        """Every page ends with the disclaimer and the page number."""
        note, lang_rtl = self.note, self.rtl
        if not note:
            return
        self.rtl = self.note_rtl
        self.direction("rtl" if self.rtl else "ltr")
        y = 297 - 15
        self.set_draw_color(*LINE)
        self.set_line_width(0.25)
        self.line(MARGIN, y, PAGE_W - MARGIN, y)
        self.ankh(self.x_at(MARGIN, 4), y + 2.2, 4)
        self.para(MARGIN + 6, y + 2.2, CONTENT_W - 18, note, 7.5, color=INK3, lh=1.3)
        self.direction("ltr")
        self.set_font("mono", "", 7.5)
        self.set_text_color(*INK3)
        self.set_xy(self.x_at(PAGE_W - MARGIN - 10, 10), y + 2.4)
        self.cell(10, 3, f"{self.page_no()}/{{nb}}", align="L" if self.rtl else "R")
        self.rtl = lang_rtl
        self.direction("rtl" if self.rtl else "ltr")

    def ensure(self, h):
        if self.get_y() + h > self.page_break_trigger:
            self.add_page()
            return True
        return False


def _figure(data_url):
    raw = base64.b64decode(data_url.partition(",")[2])
    with Image.open(BytesIO(raw)) as img:
        return BytesIO(raw), img.width, img.height


def _front(pdf, view):
    L, v = view["labels"], view["verdict"]
    made = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    pdf.add_page()
    y = MARGIN

    # Header: mark + word, "Not a diagnosis" chip at the far end.
    pdf.ankh(pdf.x_at(0 + MARGIN, 7), y, 7)
    pdf.direction("ltr")
    pdf.set_font("body", "B", 11)
    pdf.set_char_spacing(2.2)
    pdf.set_text_color(*INK)
    word_w = 22
    pdf.set_xy(pdf.x_at(MARGIN + 9, word_w), y + 1.6)
    pdf.cell(word_w, 4, "ANKH", align="R" if pdf.rtl else "L")
    pdf.set_char_spacing(0)
    pdf.direction("rtl" if pdf.rtl else "ltr")
    pdf.face("body", 9, bold=True)
    chip_w = pdf.get_string_width(L["notdx"]) + 8
    cx = pdf.x_at(PAGE_W - MARGIN - chip_w, chip_w)
    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.3)
    pdf.rect(cx, y, chip_w, 7, style="D", round_corners=True, corner_radius=3.5)
    pdf.set_xy(cx, y + 0.6)
    pdf.set_text_color(*INK2)
    pdf.cell(chip_w, 6, L["notdx"], align="C")
    y += 10
    pdf.set_draw_color(*LINE)
    pdf.line(MARGIN, y, PAGE_W - MARGIN, y)
    y += 4

    # Small mono line: report kind · case · date.
    meta = " · ".join(x for x in (L["kicker"], view["case"], L["made"].replace("{date}", made)) if x)
    if not pdf.rtl:
        pdf.set_char_spacing(0.5)
        meta = meta.upper()
    y += pdf.para(MARGIN, y, CONTENT_W, meta, 8, role="mono", color=INK3)
    pdf.set_char_spacing(0)
    y += 4

    # Verdict: shape + big word, then the plain sentence.
    s = 13
    pdf.shape(v["look"], MARGIN, y + 1.5, s)
    head_size = 30 if pdf.rtl else 36
    h = pdf.para(MARGIN + s + 5, y, CONTENT_W - s - 5, v["word"], head_size, role="display", lh=1.15 if pdf.rtl else 1.0)
    y += max(h, s + 3) + 2
    y += pdf.para(MARGIN, y, CONTENT_W * 0.8, v["text"], 11.5, color=INK2, lh=1.4) + 3

    if view["truth"]:
        text = L["truth"] + " " + view["truth"]
        th = pdf.text_height(CONTENT_W - 10, text, 10) + 6
        pdf.set_draw_color(*INK3)
        pdf.set_line_width(0.25)
        pdf.set_dash_pattern(dash=1.2, gap=1)
        pdf.rect(MARGIN, y, CONTENT_W, th, style="D", round_corners=True, corner_radius=3)
        pdf.set_dash_pattern()
        pdf.para(MARGIN + 5, y + 3, CONTENT_W - 10, text, 10, color=INK2)
        y += th + 5
    else:
        y += 3

    # Scan picture (start side) beside the findings.
    top = y
    fx_w = 0
    if view.get("figure"):
        stream, w, h = _figure(view["figure"])
        fx_w = 62
        img_h = fx_w * h / w
        if img_h > 115:
            img_h = 115
            img_w = img_h * w / h
        else:
            img_w = fx_w
        cap_h = pdf.text_height(fx_w - 6, L["scan"], 7.5, role="mono") + 4 if L["scan"] else 0
        x0 = pdf.x_at(MARGIN, fx_w)
        pdf.set_fill_color(*FRAME)
        pdf.rect(x0, y, fx_w, img_h + cap_h, style="F", round_corners=True, corner_radius=4)
        pdf.image(stream, x=x0 + (fx_w - img_w) / 2, y=y, w=img_w, h=img_h)
        if cap_h:
            pdf.para(MARGIN + 3, y + img_h + 2, fx_w - 6, L["scan"], 7.5, role="mono", color=(242, 238, 228))
        fig_bottom = y + img_h + cap_h
        fx_w += 6
    else:
        fig_bottom = y

    col_x, col_w = MARGIN + fx_w, CONTENT_W - fx_w
    pdf.para(col_x, y, col_w, L["findings"], 9, bold=True, color=INK2)
    y += 6
    for f in view["findings"]:
        y = _finding(pdf, f, col_x, col_w, y)
    y = max(y, fig_bottom) + 4
    pdf.set_y(y)

    # Genes and next step, side by side.
    blocks = []
    g = view.get("genes")
    if g:
        blocks.append(("genes", g))
    if view["next"]["head"] or view["next"]["text"]:
        blocks.append(("next", view["next"]))
    if blocks:
        w = (CONTENT_W - 6) / 2 if len(blocks) == 2 else CONTENT_W
        heights = [_block(pdf, kind, data, L, 0, w, 0, dry=True) for kind, data in blocks]
        h = max(heights)
        if pdf.ensure(h):
            y = pdf.get_y()
        for i, (kind, data) in enumerate(blocks):
            _block(pdf, kind, data, L, MARGIN + i * (w + 6), w, y, height=h)
        y += h + 6



def _finding(pdf, f, x, w, y):
    pad, n = 3, 7
    inner = w - 2 * pad - n - 4 - 20
    h = pad * 2 + max(n, pdf.text_height(inner, f["label"], 11, bold=True))
    if f["meta"]:
        h += pdf.text_height(inner, f["meta"], 9)
    if f["why"]:
        h += 1 + pdf.text_height(inner, f["why"], 9.5, lh=1.35)
    if y + h > pdf.page_break_trigger:
        pdf.add_page()
        y = MARGIN
    pdf.card(x, y, w, h, fill=SURF)
    # Number chip.
    nx = pdf.x_at(x + pad, n)
    color = LOOK_COLOR[f["look"]]
    if f["look"] == "clear":
        pdf.set_draw_color(*INK)
        pdf.set_line_width(0.35)
        pdf.rect(nx, y + pad, n, n, style="D", round_corners=True, corner_radius=2)
        pdf.set_text_color(*INK)
    else:
        pdf.set_fill_color(*color)
        pdf.rect(nx, y + pad, n, n, style="F", round_corners=True, corner_radius=2)
        pdf.set_text_color(*(INK if f["look"] == "unsure" else WHITE))
    pdf.direction("ltr")
    pdf.set_font("mono", "", 9)
    pdf.set_xy(nx, y + pad + 0.9)
    pdf.cell(n, 5, f["n"], align="C")
    # Score at the far end: serif number + mono "/100".
    sx = pdf.x_at(x + w - pad - 20, 20)
    pdf.set_font("display", "", 22)
    pdf.set_text_color(*INK)
    num_w = pdf.get_string_width(f["score"])
    pdf.set_font("mono", "", 7)
    tail_w = pdf.get_string_width("/100")
    start = sx + 20 - num_w - tail_w - 0.6
    pdf.set_xy(start, y + pad - 1)
    pdf.set_font("display", "", 22)
    pdf.cell(num_w, 9, f["score"])
    pdf.set_font("mono", "", 7)
    pdf.set_text_color(*INK3)
    pdf.set_xy(start + num_w + 0.6, y + pad + 3.8)
    pdf.cell(tail_w, 4, "/100")
    pdf.direction("rtl" if pdf.rtl else "ltr")
    # Label, meta, reason.
    tx = x + pad + n + 4
    ty = y + pad
    ty += pdf.para(tx, ty, inner, f["label"], 11, bold=True, color=LOOK_TEXT[f["look"]])
    if f["meta"]:
        ty += pdf.para(tx, ty, inner, f["meta"], 9, color=INK2)
    if f["why"]:
        pdf.para(tx, ty + 1, inner, f["why"], 9.5, color=INK2, lh=1.35)
    return y + h + 2


def _block(pdf, kind, data, L, x, w, y, dry=False, height=None):
    pad = 4.5
    inner = w - 2 * pad
    if kind == "genes":
        cw = (inner - 6) / 3
        counts_h = 3 + max(pdf.text_height(cw - 5, L[k], 7.5, lh=1.2) for k in ("risk", "unknown", "ok")) + 1 + 16 * PT + 3
        h = pad * 2 + 6 + pdf.text_height(inner, data["word"], 16, role="display", lh=1.15)
        h += pdf.text_height(inner, data["text"], 9.5) + 3 + counts_h
        if dry:
            return h
        pdf.card(x, y, w, height or h)
        ty = y + pad
        ty += pdf.para(x + pad, ty, inner, L["genes"], 9, bold=True, color=INK2) + 1.5
        ty += pdf.para(x + pad, ty, inner, data["word"], 16, role="display", lh=1.15)
        ty += pdf.para(x + pad, ty, inner, data["text"], 9.5, color=INK2) + 3
        for i, (key, value) in enumerate((("risk", data["risk"]), ("unknown", data["unknown"]), ("ok", data["ok"]))):
            bx = x + pad + i * (cw + 3)
            pdf.card(bx, ty, cw, counts_h, fill=SURF2, border=SURF2, r=2.5)
            lh = pdf.para(bx + 2.5, ty + 2, cw - 5, L[key], 7.5, color=INK2, lh=1.2)
            pdf.para(bx + 2.5, ty + 2 + lh + 1, cw - 5, value, 16, role="display", lh=1.0)
        return h
    h = pad * 2 + 6 + pdf.text_height(inner, data["head"], 18, role="display", lh=1.15) + 1.5
    h += pdf.text_height(inner, data["text"], 9.5)
    if dry:
        return h
    pdf.card(x, y, w, height or h, fill=BLUE, border=BLUE)
    ty = y + pad
    ty += pdf.para(x + pad, ty, inner, L["next"], 9, bold=True, color=(200, 210, 252)) + 1.5
    ty += pdf.para(x + pad, ty, inner, data["head"], 18, role="display", color=WHITE, lh=1.15) + 1.5
    pdf.para(x + pad, ty, inner, data["text"], 9.5, color=(235, 239, 255))
    return h


def _tech(pdf, report, view):
    """Technical evidence, in English (left to right), from the server's own report only."""
    from genomics.report_builder import DISCLAIMER

    from .integration import safe_url, segmentation_text

    pdf.rtl = False
    pdf.direction("ltr")
    pdf.add_page()
    w = CONTENT_W

    def h2(text):
        pdf.ensure(14)
        pdf.ln(3)
        pdf.set_font("mono", "", 8.5)
        pdf.set_char_spacing(0.6)
        pdf.set_text_color(*INK2)
        pdf.multi_cell(w, 5, text.upper(), new_x="LMARGIN", new_y="NEXT")
        pdf.set_char_spacing(0)
        pdf.ln(1)

    def p(text, size=9.5, color=INK, font="body"):
        pdf.set_font(font, "", size)
        pdf.set_text_color(*color)
        pdf.multi_cell(w, size * PT * 1.45, text, align="L", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    image, genome = report["imaging"], report["genomics"]
    labels = view["labels"] if view else {}
    pdf.set_font("display", "", 22)
    pdf.set_text_color(*INK)
    pdf.multi_cell(w, 9, "Independent research evidence", new_x="LMARGIN", new_y="NEXT")
    if labels.get("tech_note") and view["lang"] == "en":
        p(labels["tech_note"], color=INK3)
    y = pdf.get_y() + 2
    text = "Unpaired demonstration · Not a clinical diagnosis\n" + DISCLAIMER + "\npatient_specific_confirmation: false"
    pdf.set_font("body", "", 9.5)
    th = len(pdf.multi_cell(w - 10, 9.5 * PT * 1.45, text, dry_run=True, output="LINES")) * 9.5 * PT * 1.45 + 6
    pdf.set_fill_color(*SURF)
    pdf.rect(MARGIN, y, w, th, style="F", round_corners=True, corner_radius=3)
    pdf.set_fill_color(*UNSURE)
    pdf.rect(MARGIN, y, 1.4, th, style="F")
    pdf.set_xy(MARGIN + 5, y + 3)
    pdf.set_text_color(*INK)
    pdf.multi_cell(w - 10, 9.5 * PT * 1.45, text, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(y + th + 3)
    p("Research reference: " + str(report["case_id"]))

    h2("Imaging evidence")
    if image:
        prob = image.get("malignancy_probability")
        p("Data kind: " + str(image["data_kind"]) + " · Input kind: " + str(image["provenance"].get("input_kind", "research_image"))
          + " · Model output: " + (f"{prob:.1%}" if prob is not None else "No lesion detected; no benign probability inferred"))
        p("Model: " + str(image["model"]) + " · Version: " + str(image["provenance"]["model_version"]))
        p("Source: " + str(image["provenance"]["source_accession"]) + " · Checkpoint SHA256: "
          + str(image["provenance"]["checkpoint_sha256"] or "not provided / not reverified"))
        rows = [
            f"{i + 1}. x1={b['x1']:g} y1={b['y1']:g} x2={b['x2']:g} y2={b['y2']:g}"
            + "".join(f" {k}={b[k]}" for k in b if k not in ("x1", "y1", "x2", "y2"))
            for i, b in enumerate(image["boxes"])
        ]
        if rows:
            p("Boxes (pixels):\n" + "\n".join(rows), size=8, color=INK2, font="mono")
    else:
        p("No imaging evidence supplied.")

    h2("Genomic evidence")
    if genome:
        src = genome["source"]
        p("Variant classifications describe variants, not benign/malignant patients. Pathogenicity does not establish current cancer. Germline and somatic interpretations differ.")
        p("Assembly: " + str(genome["reference_build"]) + " · Sample context: " + str(genome["sample_type"]))
        p("Source: " + str(src["provider"]) + " / " + str(src["source_accession"]) + " · Version: " + str(src["version"]))
        p("Input SHA256 (attributed): " + str(src["sha256"]), size=8.5, font="mono", color=INK2)
        if safe_url(src["download_url"]):
            p("Source download: " + src["download_url"], size=8.5, color=INK2)
        _variants(pdf, genome["variants"], safe_url)
        if genome["warnings"]:
            h2("Warnings")
            p("\n".join(str(x) for x in genome["warnings"]), size=9, color=INK2)
    else:
        p("No genomic evidence supplied.")

    h2("Research synthesis")
    p(str(report.get("narrative", {}).get("text", "")))
    h2("Segmentation")
    p(segmentation_text(report.get("integration", {}).get("segmentation")))
    h2("Conclusion")
    p(str(report["conclusion"]["disclaimer"]))
    p("Schema: ankh.research.v0.1 · linkage_status: unpaired_demo", size=8, color=INK3, font="mono")


def _variants(pdf, variants, safe_url):
    if not variants:
        return
    pdf.ln(1)
    pdf.set_font("body", "", 8.5)
    pdf.set_text_color(*INK)
    pdf.set_fill_color(*WHITE)
    pdf.set_draw_color(*LINE)
    with pdf.table(
        col_widths=(28, 30, 50, 70),
        line_height=8.5 * PT * 1.4,
        text_align="LEFT",
        borders_layout="HORIZONTAL_LINES",
        headings_style=_heading_style(),
        padding=1.6,
        cell_fill_mode="NONE",
    ) as table:
        table.row(("Allele / gene", "Variant classification", "Condition / review", "Evidence / uncertainty"))
        for v in variants:
            onc = v.get("somatic_oncogenicity", {}).get("classification_raw")
            evidence = (str(v["evidence_source"]) if safe_url(v["evidence_source"]) else "No verified local reference evidence")
            evidence += ("\n" + "; ".join(v["warnings"]) if v["warnings"] else "")
            evidence += ("\nSeparate somatic oncogenicity: " + str(onc) if onc else "")
            table.row((
                f"{v['chromosome']}:{v['position']} {v['ref']}>{v['alt']}\n" + str(v["gene"] or "Unknown gene"),
                str(v["clinical_significance"]) + "\n" + str(v["interpretation_status"]),
                str(v["condition"] or "Unavailable") + "\n" + str(v["review_status"] or "Unavailable"),
                evidence,
            ))
    pdf.ln(2)


def _heading_style():
    from fpdf.fonts import FontFace

    return FontFace(family="mono", emphasis="", size_pt=7.5, color=INK2, fill_color=SURF)


def pdf_report(report, view=None) -> bytes:
    """A4 PDF: plain-language page in the visitor's language, then the English evidence."""
    pdf = Doc(view["lang"] if view else "en")
    pdf.note = view["labels"]["disclaimer"] if view else "Research prototype. Not a medical device: a doctor must review every result."
    if view:
        _front(pdf, view)
    _tech(pdf, report, view)
    return bytes(pdf.output())
