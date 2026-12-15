"""ANKH-branded report for the doctor: plain words, marked areas, model facts.

Self-contained, script-free HTML. Every value that came from a user or a file is escaped.
No pixel data is embedded: the marked areas are drawn as boxes on an outline of the
mammogram frame, using only the box coordinates already in the report.
"""
import json
from html import escape

# Test-set results of the frozen imaging system (release imaging-v1.0, 676 mammograms,
# run once on 10 Dec 2026). Source: README.md "Current results" and experiments/runs.csv
# row phase5_test_frozen_merged_3class. tests/dashboard/test_doctor_report.py checks that
# these numbers still match the README, so they cannot drift silently.
MODEL_FACTS = {
    "test_mammograms": 676,
    "test_malignant": 282,
    "recall": 0.734,
    "precision": 0.551,
    "specificity": 0.571,
    "auc": 0.730,
    "threshold": 0.1976,
}

STATES = {
    "malignant_suspected": ("likely", "Likely cancer", "One or more areas look like cancer.", "Show a doctor soon."),
    "benign": ("unsure", "Unsure: doctor must check", "Areas were found, but none looked clearly like cancer.", "A doctor must check."),
    "no_lesion_detected": ("clear", "No suspicious area found", "Nothing was marked on the scan. This does not rule out cancer.", "Keep routine screening."),
}

GENE_GROUPS = (
    ("Raises risk", "tri", ("pathogenic", "likely_pathogenic")),
    ("Unknown", "dia", ("uncertain_significance", "conflicting", "unavailable")),
    ("Harmless", "ring", ("benign", "likely_benign")),
)

ANKH_MARK = (
    '<svg class="mark" viewBox="0 0 24 24" aria-hidden="true"><ellipse cx="12" cy="7.2" rx="4.4" ry="5.2"/>'
    '<path d="M12 12.4V22.5M6.4 15.2h11.2"/></svg>'
)
SHAPES = {
    "tri": '<svg class="sh" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5 21 19.5H3z"/></svg>',
    "dia": '<svg class="sh" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8 21.2 12 12 21.2 2.8 12z"/></svg>',
    "ring": '<svg class="sh" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8"/></svg>',
}

CSS = """
:root{--bg:#EDE8DD;--surf:#F7F3EA;--ink:#0B0F1A;--ink2:#464B58;--line:rgba(11,15,26,.16);--blue:#2650F0;--frame:#0A0E17;--likely:#C01A34;--unsure:#F5B83D;--unsure-t:#8A5A00}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Hanken Grotesk",system-ui,sans-serif}
.page{max-width:980px;margin:0 auto;padding:32px 28px 48px}
header{display:flex;align-items:center;gap:12px;padding-bottom:18px;border-bottom:1px solid var(--line)}
.mark{width:30px;height:30px;fill:none;stroke:var(--blue);stroke-width:2;stroke-linecap:round}
.word{font-weight:700;letter-spacing:.2em;font-size:19px}
.tag{margin-inline-start:auto;border:1px solid var(--line);border-radius:999px;padding:6px 14px;font-weight:600;font-size:14px}
.eyebrow{font:500 12px/1 "Geist Mono",ui-monospace,monospace;letter-spacing:.14em;text-transform:uppercase;color:var(--ink2);margin:30px 0 10px}
h1{font:400 clamp(40px,7vw,68px)/1 "Instrument Serif",Georgia,serif;letter-spacing:-.02em;margin:0}
h2{font:400 30px/1.1 "Instrument Serif",Georgia,serif;margin:38px 0 12px}
.lead{font-size:19px;color:var(--ink2);margin:14px 0 0;max-width:44ch}
.verdict{display:flex;align-items:center;gap:20px}
.badge{width:68px;height:68px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;background:var(--st);color:var(--on)}
.badge svg{width:34px;height:34px;fill:none;stroke:currentColor;stroke-width:2;stroke-linejoin:round}
.v-likely{--st:var(--likely);--on:#fff}.v-unsure{--st:var(--unsure);--on:var(--ink)}
.v-clear .badge{background:transparent;border:4px solid var(--ink);color:var(--ink)}
.next{margin-top:22px;padding:16px 20px;background:var(--blue);color:#fff;border-radius:18px;font:400 26px/1.1 "Instrument Serif",Georgia,serif}
.next small{display:block;font:500 11px/1 "Geist Mono",ui-monospace,monospace;letter-spacing:.14em;text-transform:uppercase;margin-bottom:8px;opacity:.9}
.card{background:var(--surf);border:1px solid var(--line);border-radius:22px;padding:20px 22px}
.scan{display:grid;grid-template-columns:minmax(220px,300px) 1fr;gap:24px;align-items:start}
.frame{background:var(--frame);border-radius:22px;padding:0;overflow:hidden}
.frame svg{display:block;width:100%;height:auto}
.box{fill:none;stroke-width:5}
.lab{font:700 34px "Geist Mono",ui-monospace,monospace;fill:#fff}
.hint{font:500 24px "Geist Mono",ui-monospace,monospace;fill:#9AA1B4}
table{border-collapse:collapse;width:100%}
th,td{text-align:start;padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}
td:first-child{white-space:nowrap}
th{font:500 12px/1.2 "Geist Mono",ui-monospace,monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--ink2)}
.sh{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2;vertical-align:-3px;margin-inline-end:6px}
.gene td:first-child{font-weight:600;white-space:nowrap}
.mono{font-family:"Geist Mono",ui-monospace,monospace;font-size:14px}
.specs{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin-top:14px}
.spec{border:1px solid var(--line);border-radius:16px;padding:14px 16px;background:var(--bg)}
.spec b{display:block;font:400 40px/1 "Instrument Serif",Georgia,serif}
.spec span{color:var(--ink2);font-size:15px}
.note{margin-top:16px;padding:16px 20px;border:1px dashed var(--line);border-radius:16px;color:var(--ink2)}
details{margin-top:26px;color:var(--ink2);font-size:14px}
summary{cursor:pointer;font-weight:600}
.rec td,.rec th{font-size:13px}
.foot{margin-top:30px;padding-top:16px;border-top:1px solid var(--line);font-weight:600}
@media (max-width:640px){.scan{grid-template-columns:1fr}.specs{grid-template-columns:1fr}}
@media print{body{background:#fff}.page{padding:0}.card,.spec{break-inside:avoid}}
"""


def _pct(value):
    return f"{value * 100:.0f}%"


def _position(box, width, height):
    """Where the area sits, in words a doctor reads on a standard view."""
    cx, cy = (box[0] + box[2]) / 2 / width, (box[1] + box[3]) / 2 / height
    across = "left" if cx < 0.4 else "right" if cx > 0.6 else "middle"
    down = "upper" if cy < 0.4 else "lower" if cy > 0.6 else "central"
    if down == "central" and across == "middle":
        return "center of the image"
    return f"{down} {across} of the image"


def _scan_section(imaging, e):
    width, height = imaging["original_output"]["image"]["width"], imaging["original_output"]["image"]["height"]
    lesions = imaging["original_output"]["lesions"]
    colour = {"malignant": "#FF5468", "benign": "#F5B83D"}
    rects = "".join(
        f'<rect class="box" x="{b[0]:.0f}" y="{b[1]:.0f}" width="{b[2] - b[0]:.0f}" height="{b[3] - b[1]:.0f}" rx="12" stroke="{colour[v["label"]]}"/>'
        f'<text class="lab" x="{b[0]:.0f}" y="{max(b[1] - 14, 40):.0f}">{v["id"]}</text>'
        for v in lesions
        for b in [v["bbox_xyxy"]]
    )
    frame = (
        f'<div class="frame"><svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Outline of the mammogram with the marked areas">'
        f'<rect width="{width}" height="{height}" fill="#0A0E17"/>'
        f'<path d="M0 {height * .06:.0f}C{width * .25:.0f} {height * .04:.0f} {width * .55:.0f} {height * .12:.0f} {width * .75:.0f} {height * .3:.0f}'
        f'C{width * .92:.0f} {height * .46:.0f} {width * .94:.0f} {height * .66:.0f} {width * .82:.0f} {height * .8:.0f}'
        f'C{width * .62:.0f} {height * .96:.0f} {width * .3:.0f} {height * .98:.0f} 0 {height * .94:.0f}Z" fill="#1B2130" stroke="#3A4256" stroke-width="4"/>'
        f"{rects}"
        f'<text class="hint" x="24" y="{height - 24}">Map of marked areas, not the scan</text></svg></div>'
    )
    if not lesions:
        body = "<p>No area was marked on this scan.</p>"
    else:
        rows = "".join(
            "<tr><td>"
            + (SHAPES["tri"] if v["label"] == "malignant" else SHAPES["dia"])
            + f'Area {v["id"]}</td><td>{e(_position(v["bbox_xyxy"], width, height))}</td>'
            f'<td>{_pct(v["malignancy_probability"])}</td><td>{e("Looks like cancer" if v["label"] == "malignant" else "Not clearly cancer")}</td></tr>'
            for v in lesions
        )
        body = (
            "<table><thead><tr><th>Area</th><th>Where</th><th>Chance of cancer</th><th>Reading</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>"
            '<p class="note">The chance is the model\'s estimate for that area, not a certainty. '
            "A doctor must look at the real image.</p>"
        )
    return frame, body


def _gene_section(genome, e):
    if not genome:
        return "<p>No gene file was supplied.</p>"
    variants = genome["variants"]
    rows = []
    for title, shape, keys in GENE_GROUPS:
        for v in variants:
            if v["clinical_significance"] in keys:
                rows.append(
                    f"<tr><td>{SHAPES[shape]}{e(title)}</td><td>{e(v['gene'] or 'Unknown gene')}</td>"
                    f'<td class="mono">{e(v["chromosome"])}:{e(v["position"])} {e(v["ref"])}&gt;{e(v["alt"])}</td>'
                    f"<td>{e(v['condition'] or 'No condition listed')}</td></tr>"
                )
    table = (
        "<table class=\"gene\"><thead><tr><th>Group</th><th>Gene</th><th>Change</th><th>Linked condition</th></tr></thead>"
        f"<tbody>{''.join(rows) or '<tr><td colspan=4>No gene changes were listed.</td></tr>'}</tbody></table>"
    )
    return (
        table
        + "<p class=\"note\">Inherited susceptibility does not establish current malignancy. "
        "A gene change that raises risk does not mean the person has cancer. "
        "Variant pathogenicity is not subtype confirmation.</p>"
    )


def _model_section(imaging, e):
    f = MODEL_FACTS
    cards = [
        (_pct(f["recall"]), f"of cancers were found on the test set ({f['test_malignant']} cancers)"),
        (_pct(1 - f["specificity"]), "of healthy scans were still flagged (false alarms)"),
        (_pct(f["precision"]), "of flagged scans really had cancer"),
        (f"{f['auc']:.2f}", "overall ranking score (1.00 is perfect, 0.50 is a coin flip)"),
    ]
    spec = "".join(f"<div class=\"spec\"><b>{e(a)}</b><span>{e(b)}</span></div>" for a, b in cards)
    fixture = imaging["data_kind"] == "synthetic_fixture"
    ran = (
        "<p><strong>Demonstration data: no real model ran for this report.</strong></p>"
        if fixture
        else f"<p>Model used for this report: {e(imaging['model'])}, version {e(imaging['provenance']['model_version'])}.</p>"
    )
    return (
        ran
        + "<p>Two detectors look for masses and calcium specks. A classifier then scores each marked area. "
        f"A scan is flagged when any area scores {f['threshold']:.2f} or higher.</p>"
        f'<div class="specs">{spec}</div>'
        f"<p class=\"note\">Measured once on {f['test_mammograms']} test mammograms. This is a research prototype. "
        "It has not been checked on patients in a clinic.</p>"
    )


def doctor_report(report):
    e = lambda x: escape(str(x), quote=True)
    imaging, genome = report["imaging"], report["genomics"]
    label = imaging["original_output"]["summary"]["overall_label"] if imaging else None
    state = STATES.get(label)
    parts = [
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>ANKH report for the doctor</title>'
        f"<style>{CSS}</style><body><div class=\"page\">",
        f'<header>{ANKH_MARK}<span class="word">ANKH</span><span class="tag">Not a diagnosis</span></header>',
    ]
    if state:
        key, title, sub, nxt = state
        shape = {"likely": "tri", "unsure": "dia", "clear": "ring"}[key]
        parts.append(
            f'<div class="eyebrow">Combined result</div><div class="verdict v-{key}"><div class="badge">'
            f'{SHAPES[shape]}</div><h1>{e(title)}</h1></div>'
            f'<p class="lead">{e(sub)}</p><div class="next"><small>Next step</small>{e(nxt)}</div>'
        )
    else:
        parts.append(
            '<div class="eyebrow">Combined result</div><div class="verdict v-unsure"><h1>No scan supplied</h1></div>'
            '<p class="lead">Add a mammogram to get a scan result.</p>'
        )
    parts.append("<h2>What the scan shows</h2>")
    if imaging:
        frame, body = _scan_section(imaging, e)
        parts.append(f'<div class="scan">{frame}<div class="card">{body}</div></div>')
    else:
        parts.append('<div class="card"><p>No imaging evidence supplied.</p></div>')
    parts.append(f'<h2>What the genes show</h2><div class="card">{_gene_section(genome, e)}</div>')
    if imaging:
        parts.append(f'<h2>About the model</h2><div class="card">{_model_section(imaging, e)}</div>')
    parts.append(
        '<div class="note">The scan and the gene file are two separate checks. They are not matched to one patient, '
        "so no combined chance is given.</div>"
    )
    parts.append(
        '<p class="foot">Not a diagnosis. A doctor must review every result. '
        + e(report["conclusion"]["disclaimer"])
        + "</p>"
    )
    parts.append(
        "<details><summary>Technical record</summary>"
        f"<p>Research reference: {e(report['case_id'])} · linkage_status: {e(report.get('linkage_status', 'unpaired_demo'))} · "
        "patient_specific_confirmation: false</p>"
    )
    if imaging:
        p = imaging["provenance"]
        parts.append(
            f"<p>Source: {e(p['source_accession'])} · Data kind: {e(imaging['data_kind'])} · "
            f"Checkpoint SHA256: {e(p['checkpoint_sha256'] or 'not provided / not reverified')}</p>"
            f"<pre>{e(json.dumps(imaging['boxes'], indent=2))}</pre>"
        )
    if genome:
        src = genome["source"]
        parts.append(
            f"<p>Gene file: {e(src['provider'])} / {e(src['source_accession'])} · version {e(src['version'])} · "
            f"assembly {e(genome['reference_build'])} · input SHA256 (attributed) {e(src['sha256'])}</p>"
            f"<p>{'<br>'.join(e(w) for w in genome['warnings'])}</p>"
        )
    parts.append(f"<p>{e(report.get('narrative', {}).get('text', ''))}</p></details></div></body></html>")
    return "".join(parts)
