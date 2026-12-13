"use strict";
const $ = (id) => document.getElementById(id);
const state = {
  segmentation: null,
  imaging: null,
  provenance: null,
  genomic: null,
  report: null,
  preview: null,
  busy: false,
};
const ns = "http://www.w3.org/2000/svg";
const readable = (value) => String(value ?? "Unavailable").replaceAll("_", " ");
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function safeLink(url, text) {
  try {
    const u = new URL(url);
    if (u.protocol !== "https:" || u.username || u.password)
      return el("span", text);
    const a = el("a", text, "record-link");
    a.href = u.href;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  } catch {
    return el("span", text);
  }
}
function status(text) {
  $("status").textContent = text;
}
function error(text) {
  $("error").hidden = !text;
  $("error").textContent = text || "";
}
async function request(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let msg = "Request failed";
    try {
      msg = (await response.json()).detail || msg;
    } catch {}
    throw Error(typeof msg === "string" ? msg : "Invalid request fields");
  }
  return response;
}
function body() {
  return {
    case_id: "unpaired-research-workspace",
    segmentation: state.segmentation,
    imaging: state.imaging,
    imaging_provenance: state.provenance,
    genomics: state.genomic,
  };
}
async function refresh() {
  if (!state.imaging && !state.genomic) {
    state.report = null;
    render();
    return;
  }
  state.report = await (
    await request("/api/report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body()),
    })
  ).json();
  render();
}
async function task(fn) {
  if (state.busy) return;
  state.busy = true;
  error(null);
  document.body.classList.add("busy");
  document
    .querySelectorAll("button,input,select")
    .forEach((e) => (e.disabled = true));
  try {
    await fn();
  } catch (e) {
    error(e.message);
    status("Input rejected. Correct the file or metadata and try again.");
  } finally {
    state.busy = false;
    document.body.classList.remove("busy");
    document
      .querySelectorAll("button,input,select")
      .forEach((e) => (e.disabled = false));
    $("download-html").disabled = $("download-json").disabled = !state.report;
  }
}
function dl(id, entries) {
  const node = $(id);
  node.replaceChildren();
  for (const [key, value] of entries) {
    node.append(el("dt", key));
    const dd = el("dd");
    dd.append(
      key === "Source URL"
        ? safeLink(value, value)
        : document.createTextNode(String(value ?? "Not provided")),
    );
    node.append(dd);
  }
}
function drawImage(image) {
  const svg = $("image-view");
  svg.replaceChildren();
  svg.toggleAttribute("hidden", !image);
  $("image-empty").hidden = !!image;
  if (!image) return;
  const info = image.original_output.image;
  svg.setAttribute("viewBox", `0 0 ${info.width} ${info.height}`);
  if (state.preview) {
    const preview = document.createElementNS(ns, "image");
    preview.setAttribute("href", state.preview);
    preview.setAttribute("width", info.width);
    preview.setAttribute("height", info.height);
    preview.setAttribute("preserveAspectRatio", "none");
    svg.append(preview);
  } else {
    const text = document.createElementNS(ns, "text");
    text.textContent = "No image preview supplied · Boxes only";
    text.setAttribute("x", info.width * 0.05);
    text.setAttribute("y", info.height * 0.08);
    text.setAttribute("fill", "#aec6c6");
    text.setAttribute("font-size", info.width * 0.028);
    svg.append(text);
  }
  for (const points of state.report?.integration?.segmentation?.polygons || []) {
    const polygon = document.createElementNS(ns, 'polygon');
    polygon.setAttribute('points', points.map(p => p.join(',')).join(' '));
    polygon.setAttribute('fill', 'rgba(96,200,185,0.15)');
    polygon.setAttribute('stroke', '#60c8b9');
    polygon.setAttribute('stroke-width', Math.max(2, info.width / 260));
    svg.append(polygon);
  }
  for (let i = 0; i < image.boxes.length; i++) {
    const b = image.boxes[i],
      box = document.createElementNS(ns, "rect");
    for (const [k, v] of Object.entries({
      x: b.x1,
      y: b.y1,
      width: b.x2 - b.x1,
      height: b.y2 - b.y1,
    }))
      box.setAttribute(k, v);
    box.setAttribute("class", "box");
    box.setAttribute("stroke-width", Math.max(2, info.width / 260));
    svg.append(box);
    const label = document.createElementNS(ns, "text");
    label.textContent = `${String(i + 1).padStart(2, "0")} · detection ${(b.confidence * 100).toFixed(1)}%`;
    label.setAttribute("x", b.x1);
    label.setAttribute(
      "y",
      Math.max(info.height * 0.03, b.y1 - info.height * 0.012),
    );
    label.setAttribute("class", "box-label");
    label.setAttribute("font-size", info.width * 0.023);
    svg.append(label);
  }
}
function render() {
  $('report-narrative').textContent = state.report?.narrative?.text || 'Load evidence to generate a report.';
  $('report-mode').textContent = readable(state.report?.narrative?.mode || 'No report');
  $('segmentation-status').textContent = 'Segmentation: ' + readable(state.report?.integration?.segmentation?.status || 'unavailable');
  const image = state.report?.imaging || null,
    g = state.report?.genomics || null;
  drawImage(image);
  $("image-kind").textContent = image
    ? image.data_kind === "synthetic_fixture"
      ? "Synthetic fixture"
      : "Imported model output"
    : "No input";
  $("image-kind").className =
    "chip" + (image?.data_kind === "synthetic_fixture" ? " synthetic" : "");
  $("probability").textContent = image
    ? "malignancy_probability" in image
      ? (image.malignancy_probability * 100).toFixed(1) + "%"
      : "N/A"
    : "—";
  $("lesion-count").textContent = image ? image.boxes.length : "—";
  $("detection-label").textContent =
    image?.data_kind === "synthetic_fixture"
      ? "Illustrative boxes · No model inference"
      : "Existing model outputs only";
  $("probability-label").textContent =
    image?.data_kind === "synthetic_fixture"
      ? "Illustrative probability · Not a model result"
      : "Maximum detected-lesion model probability";
  $("image-warning").textContent =
    (image?.provenance?.input_kind === "synthetic_fixture" ? "Synthetic input / real model inference. Not a patient mammogram." : null) || image?.warning ||
    "Model output is not a clinical diagnosis. No patient linkage is established.";
  dl(
    "image-source",
    image
      ? [
          ["Model", image.model],
          ["Input kind", image.provenance.input_kind],
          ["Model version", image.provenance.model_version],
          ["Output source", image.provenance.source_accession],
          ["Checkpoint SHA256", image.provenance.checkpoint_sha256],
          ["Verification", image.provenance_status],
        ]
      : [],
  );
  $("genome-kind").textContent = g
    ? g.sample_type === "reference_catalog"
      ? "Reference variant catalog"
      : readable(g.sample_type)
    : "No input";
  $("genome-empty").hidden = !!g;
  $("variant-scroll").hidden = !g;
  const rows = $("variant-rows");
  rows.replaceChildren();
  const variants = g?.variants || [];
  const count = (states) =>
    variants.filter((v) => states.includes(v.clinical_significance)).length;
  $("benign-count").textContent = g ? count(["benign", "likely_benign"]) : "—";
  $("pathogenic-count").textContent = g
    ? count(["pathogenic", "likely_pathogenic"])
    : "—";
  $("uncertain-count").textContent = g
    ? count(["uncertain_significance", "conflicting", "unavailable"])
    : "—";
  for (const v of variants) {
    const tr = el("tr");
    const a = el("td");
    const genes = (v.gene || "Unknown gene")
      .split("|")
      .map((x) => x.split(":")[0]);
    const gene = el(
      "span",
      genes[0] + (genes.length > 1 ? ` +${genes.length - 1}` : ""),
      "gene",
    );
    gene.title = genes.join(", ");
    a.append(
      gene,
      el("span", `${v.chromosome}:${v.position} ${v.ref}›${v.alt}`, "allele"),
    );
    const b = el("td");
    b.append(
      el(
        "span",
        readable(v.clinical_significance),
        "classification " + v.clinical_significance,
      ),
      el("span", readable(v.interpretation_status), "condition"),
    );
    if (v.somatic_consequence)
      b.append(
        el(
          "span",
          "Somatic consequence: " + readable(v.somatic_consequence),
          "condition",
        ),
      );
    const c = el("td");
    c.append(
      v.evidence_source
        ? safeLink(
            v.evidence_source,
            v.evidence_accession || "ClinVar evidence",
          )
        : el("span", "No allele-exact local evidence", "review"),
      el("span", readable(v.condition), "condition"),
      el("span", readable(v.review_status), "review"),
    );
    if (v.somatic_oncogenicity?.classification_raw)
      c.append(
        el(
          "span",
          "Separate somatic oncogenicity: " +
            readable(v.somatic_oncogenicity.classification_raw),
          "onc",
        ),
      );
    if (v.warnings?.length) {
      const d = el("details", undefined, "variant-warnings");
      d.append(
        el("summary", "Uncertainty & processing notes"),
        el("p", v.warnings.join(" ")),
      );
      c.append(d);
    }
    tr.append(a, b, c);
    rows.append(tr);
  }
  if (g && !variants.length) {
    const tr = el("tr");
    const cell = el(
      "td",
      "No variants retained by the selected filter policy. This is not a negative genetic diagnosis.",
    );
    cell.colSpan = 3;
    tr.append(cell);
    rows.append(tr);
  }
  $("genomic-footnote").textContent = g
    ? `${g.counts.retained} of ${g.counts.input} records retained. Classification is variant-level evidence; unknown or excluded findings do not establish benignity.`
    : "Unavailable, uncertain and conflicting evidence remains unresolved.";
  dl(
    "genome-source",
    g
      ? [
          ["Provider", g.source.provider],
          ["Accession", g.source_accession],
          ["Assembly", g.reference_build],
          ["Version", g.source.version],
          ["Source URL", g.source.download_url],
          ["Input SHA256 (attributed)", g.source.sha256],
          ["Sample context", g.sample_type],
          [
            "Reference assertions",
            readable(g.verification?.reference_assertions),
          ],
          ["Input bytes", readable(g.verification?.original_input_bytes)],
        ]
      : [],
  );
  $("download-html").disabled = $("download-json").disabled = !state.report;
}
$("load-demo").addEventListener("click", () =>
  task(async () => {
    status("Loading verified public examples…");
    const value = await (
      await request(
        "/api/demo?source=" + encodeURIComponent($("demo-source").value),
      )
    ).json();
    state.segmentation = null;
    state.imaging = value.request.imaging;
    state.provenance = value.request.imaging_provenance;
    state.genomic = value.request.genomics;
    state.report = value.report;
    state.preview = value.preview_url;
    render();
    status(value.demo_label);
  }),
);
$("imaging-form").addEventListener("submit", (event) => {
  event.preventDefault();
  task(async () => {
    state.imaging = null;
    state.provenance = null;
    state.preview = null;
    state.report = null;
    render();
    const form = new FormData();
    form.append("imaging_json", $("imaging-json").files[0]);
    if ($("image-file").files[0])
      form.append("image", $("image-file").files[0]);
    form.append(
      "provenance",
      JSON.stringify({
        model: $("model-name").value,
        model_version: $("model-version").value,
        source_accession: $("imaging-accession").value,
        data_kind: $("data-kind").value,
        checkpoint_sha256: $("checkpoint-hash").value || null,
      }),
    );
    status("Validating existing imaging output…");
    const v = await (
      await request("/api/imaging", { method: "POST", body: form })
    ).json();
    const segmentFile = $('segmentation-json').files[0];
    if (segmentFile && segmentFile.size > 4000000) throw Error('Segmentation JSON exceeds 4 MB');
    state.segmentation = segmentFile ? JSON.parse(await segmentFile.text()) : null;
    state.imaging = v.imaging.original_output;
    state.provenance = v.imaging.provenance;
    state.preview = v.preview;
    await refresh();
    status(v.warning);
  });
});
$("genomic-form").addEventListener("submit", (event) => {
  event.preventDefault();
  task(async () => {
    state.genomic = null;
    state.report = null;
    render();
    const p = $("genomic-provenance-file").files[0];
    if (p.size > 100000) throw Error("Provenance JSON exceeds 100 KB");
    const form = new FormData();
    form.append("file", $("genomic-file").files[0]);
    form.append("provenance", await p.text());
    form.append("file_format", $("genomic-format").value);
    form.append("allow_unfiltered", $("allow-unfiltered").checked);
    form.append("allow_complex", "true");
    status("Checking provenance, input hash and variant evidence…");
    state.genomic = await (
      await request("/api/parse-variants", { method: "POST", body: form })
    ).json();
    await refresh();
    status(
      "Genomic file parsed and SHA256 checked. Reference assertions verified against the available local catalog.",
    );
  });
});
$("import-genomic-json").addEventListener("click", () =>
  task(async () => {
    state.genomic = null;
    state.report = null;
    render();
    const f = $("genomic-json").files[0];
    if (!f) throw Error("Select an existing genomic JSON report");
    if (f.size > 4000000) throw Error("Genomic JSON exceeds 4 MB");
    const next = JSON.parse(await f.text());
    const requestBody = { ...body(), genomics: next };
    const result = await (
      await request("/api/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody),
      })
    ).json();
    state.genomic = next;
    state.report = result;
    render();
    status(
      "Reference assertions checked. Original genomic input bytes cannot be reverified from JSON alone.",
    );
  }),
);
for (const format of ["html", "json"])
  $("download-" + format).addEventListener("click", () =>
    task(async () => {
      const response = await request("/api/report/download?format=" + format, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body()),
      });
      const url = URL.createObjectURL(await response.blob());
      const a = el("a");
      a.href = url;
      a.download = "ankh-independent-report." + format;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      status(
        "Downloaded independent research report. No patient-specific confirmation is asserted.",
      );
    }),
  );
$("reset").addEventListener("click", () => {
  Object.assign(state, {
    imaging: null,
    segmentation: null,
    provenance: null,
    genomic: null,
    report: null,
    preview: null,
  });
  document.querySelectorAll("form").forEach((f) => f.reset());
  error(null);
  render();
  status("Workspace cleared. No uploaded files are retained by the server.");
});
// Invalidate a stream when its inputs change, so stale predictions cannot be exported.
for (const [form, key] of [
  ["imaging-form", "imaging"],
  ["genomic-form", "genomic"],
])
  $(form).addEventListener("change", () => {
    state[key] = null;
    if (key === "imaging") {
      state.segmentation = null;
      state.provenance = null;
      state.preview = null;
    }
    state.report = null;
    render();
    status("Inputs changed. Validate the selected files before exporting.");
  });
request("/health")
  .then((r) => r.json())
  .then((h) =>
    status(
      h.catalog_ready
        ? "Verified local ClinVar catalog ready. Load the demonstration or import research outputs."
        : "Local catalog unavailable. Parsing remains available; clinical reference evidence requires the verified public files.",
    ),
  )
  .catch((e) => error(e.message));
render();


async function analyze(image, genomic, provenanceText, extra = {}) {
  Object.assign(state, {segmentation: null, imaging: null, provenance: null, genomic: null, report: null, preview: null});
  render();
  if (!image && !genomic) throw Error('Choose a mammogram, a VCF/MAF, or both');
  if (genomic && !provenanceText) throw Error('A VCF/MAF needs its provenance JSON');
  const form = new FormData();
  if (image) {
    form.append('mammogram', image);
    form.append('input_kind', extra.synthetic ? 'synthetic_fixture' : 'research_image');
  }
  if (genomic) {
    form.append('file', genomic);
    form.append('provenance', provenanceText);
    form.append('file_format', extra.format || 'VCF');
    form.append('allow_unfiltered', Boolean(extra.unfiltered));
  }
  status(image ? 'Running the imaging models (first run about a minute)…' : 'Processing genomic evidence…');
  const value = await (await request('/api/analyze', {method: 'POST', body: form})).json();
  state.segmentation = null;
  state.imaging = value.request.imaging;
  state.provenance = value.request.imaging_provenance;
  state.genomic = value.request.genomics;
  state.report = value.report;
  state.preview = value.preview;
  render();
  status(value.warning);
}

$('simultaneous-form').addEventListener('submit', event => {
  event.preventDefault();
  task(async () => {
    const p = $('joint-provenance').files[0];
    if (p && p.size > 100000) throw Error('Provenance JSON exceeds 100 KB');
    await analyze($('joint-image').files[0], $('joint-genomic').files[0], p ? await p.text() : null, {
      synthetic: $('joint-synthetic').checked, format: $('joint-format').value, unfiltered: $('joint-unfiltered').checked});
  });
});

async function sampleFile(kind, name) {
  const blob = await (await request('/api/samples/' + kind + '/' + encodeURIComponent(name))).blob();
  return new File([blob], name, {type: blob.type});
}

$('sample-form').addEventListener('submit', event => {
  event.preventDefault();
  task(async () => {
    const imageName = $('sample-image').value, vcfName = $('sample-vcf').value;
    const image = imageName ? await sampleFile('mammograms', imageName) : null;
    let vcf = null, provenance = null;
    if (vcfName) {
      vcf = await sampleFile('vcf', vcfName);
      provenance = await (await sampleFile('vcf', vcfName.replace(/\.vcf$/, '.provenance.json'))).text();
    }
    await analyze(image, vcf, provenance);
  });
});

(async () => {
  try {
    const list = await (await fetch('/api/samples')).json();
    for (const name of list.mammograms || []) $('sample-image').add(new Option(name, name));
    for (const name of (list.vcf || []).filter(n => n.endsWith('.vcf'))) $('sample-vcf').add(new Option(name, name));
    if ((list.mammograms || []).length) $('sample-image').value = list.mammograms[0];
  } catch (error) { /* samples are optional */ }
})();
$('simultaneous-form').addEventListener('change', () => {
  Object.assign(state, {segmentation: null, imaging: null, provenance: null, genomic: null, report: null, preview: null});
  render();
  status('Inputs changed. Analyze before exporting.');
});
