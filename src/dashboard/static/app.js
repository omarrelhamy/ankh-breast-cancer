"use strict";
const $ = (id) => document.getElementById(id);
const UPLOAD = "__upload__";
const state = {
  segmentation: null,
  imaging: null,
  provenance: null,
  genomic: null,
  report: null,
  preview: null,
  busy: false,
  health: null,
};
const ns = "http://www.w3.org/2000/svg";
const readable = (value) => String(value ?? "Unavailable").replaceAll("_", " ");
const pct = (p) => (p * 100).toFixed(1) + "%";

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function safeLink(url, text) {
  try {
    const u = new URL(url);
    if (u.protocol !== "https:" || u.username || u.password || u.hostname === "localhost")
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
  $("error").textContent = text ? "Problem: " + text : "";
}
async function request(url, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw Error(
      "Cannot reach the dashboard server. Is the PowerShell window still running?",
    );
  }
  if (!response.ok) {
    let msg = `Request failed (HTTP ${response.status})`;
    try {
      msg = (await response.json()).detail || msg;
    } catch {}
    if (response.status === 413) msg = "The file is too large (limit 20 MB).";
    if (response.status === 429)
      msg = "The server is busy with another analysis. Wait a few seconds and try again.";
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

// ---------- progress indicator ----------
let progressTimer = null;
function progress(title, detail) {
  const box = $("progress");
  if (!title) {
    box.hidden = true;
    clearInterval(progressTimer);
    progressTimer = null;
    return;
  }
  $("progress-title").textContent = title;
  $("progress-detail").textContent = detail || "";
  if (box.hidden) {
    const start = Date.now();
    $("progress-time").textContent = "0 s";
    progressTimer = setInterval(() => {
      $("progress-time").textContent = Math.round((Date.now() - start) / 1000) + " s";
    }, 500);
  }
  box.hidden = false;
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
    status("Nothing was changed. Fix the problem above and try again.");
  } finally {
    progress(null);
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

// ---------- imaging panel ----------
function lesionList(image) {
  return image?.original_output?.lesions || [];
}
function drawImage(image) {
  const svg = $("image-view");
  svg.replaceChildren();
  svg.toggleAttribute("hidden", !image);
  $("image-empty").hidden = !!image;
  $("image-legend").hidden = !image || !image.boxes.length;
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
    const polygon = document.createElementNS(ns, "polygon");
    polygon.setAttribute("points", points.map((p) => p.join(",")).join(" "));
    polygon.setAttribute("fill", "rgba(96,200,185,0.15)");
    polygon.setAttribute("stroke", "#60c8b9");
    polygon.setAttribute("stroke-width", Math.max(2, info.width / 260));
    svg.append(polygon);
  }
  const lesions = lesionList(image);
  const scale = Math.max(info.width, info.height / 2);
  for (let i = 0; i < image.boxes.length; i++) {
    const b = image.boxes[i],
      lesion = lesions[i],
      box = document.createElementNS(ns, "rect");
    for (const [k, v] of Object.entries({
      x: b.x1,
      y: b.y1,
      width: b.x2 - b.x1,
      height: b.y2 - b.y1,
    }))
      box.setAttribute(k, v);
    box.setAttribute("class", "box " + (lesion?.label || ""));
    box.setAttribute("stroke-width", Math.max(3, scale / 200));
    svg.append(box);
    const label = document.createElementNS(ns, "text");
    // Short number tag on the image; the full numbers are in the table below it.
    label.textContent = lesion ? `#${i + 1}` : `#${i + 1} ${pct(b.confidence)}`;
    label.setAttribute("x", Math.max(0, b.x1 - scale * 0.075));
    label.setAttribute("y", Math.max(scale * 0.05, b.y1 + scale * 0.045));
    label.setAttribute("class", "box-label " + (lesion?.label || ""));
    label.setAttribute("font-size", scale * 0.05);
    const tip = document.createElementNS(ns, "title");
    tip.textContent = lesion
      ? `Finding #${i + 1}: ${lesion.label}, malignancy score ${pct(lesion.malignancy_probability)}`
      : `Finding #${i + 1}`;
    box.append(tip);
    svg.append(label);
  }
}
function imagingVerdict(image) {
  const s = image.original_output.summary;
  const threshold = s.classifier_threshold;
  if (s.overall_label === "malignant_suspected")
    return ["bad", `Suspicious: the model flags ${lesionList(image).filter((l) => l.label === "malignant").length} finding(s) as possibly malignant (score at or above ${pct(threshold)}).`];
  if (s.overall_label === "benign")
    return ["good", `No finding above the malignancy threshold (${pct(threshold)}). Findings were classed benign.`];
  return ["good", "The detectors found no lesion. A missed lesion is possible; this does not prove the breast is healthy."];
}
function renderImaging(image) {
  drawImage(image);
  const synthetic = image?.data_kind === "synthetic_fixture";
  $("image-kind").textContent = image
    ? synthetic
      ? "Synthetic demo (no AI run)"
      : image.provenance?.input_kind === "synthetic_fixture"
        ? "AI on synthetic image"
        : "AI result"
    : "No input";
  $("image-kind").className = "chip" + (synthetic ? " synthetic" : image ? " live" : "");
  const verdict = $("image-verdict");
  verdict.hidden = !image;
  if (image) {
    const [tone, text] = imagingVerdict(image);
    verdict.className = "verdict " + tone;
    verdict.textContent = (synthetic ? "Illustration only. " : "") + text;
  }
  $("probability").textContent = image
    ? "malignancy_probability" in image
      ? pct(image.malignancy_probability)
      : "N/A"
    : "—";
  const threshold = image?.original_output?.summary?.classifier_threshold;
  $("probability-label").textContent = image
    ? synthetic
      ? "Illustrative number, not a model result"
      : `Decision threshold ${pct(threshold)} (frozen on validation)`
    : "Decision threshold —";
  $("lesion-count").textContent = image ? image.boxes.length : "—";
  $("detection-label").textContent = synthetic
    ? "Illustrative boxes, no AI run"
    : "Boxes found by the mass and calcification detectors";
  const rows = $("lesion-rows");
  rows.replaceChildren();
  const lesions = lesionList(image);
  $("lesion-scroll").hidden = !lesions.length;
  lesions.forEach((l, i) => {
    const tr = el("tr");
    tr.append(
      el("td", "#" + (i + 1)),
      el("td", pct(l.malignancy_probability)),
      el("td"),
      el("td", pct(l.detection_confidence)),
    );
    tr.children[2].append(el("span", l.label, "classification " + (l.label === "malignant" ? "pathogenic" : "benign")));
    rows.append(tr);
  });
  $("image-warning").textContent =
    (image?.provenance?.input_kind === "synthetic_fixture"
      ? "Synthetic input image with real model inference. Not a patient mammogram. "
      : "") +
    (image?.warning ||
      "Research model output, not a diagnosis. Scores are per finding; the highest one decides the call.");
  dl(
    "image-source",
    image
      ? [
          ["Model", image.model],
          ["Model version", image.provenance.model_version],
          ["Input kind", readable(image.provenance.input_kind || image.data_kind)],
          ["Classifier checkpoint SHA256", image.provenance.checkpoint_sha256],
          ["Detector checkpoint SHA256", image.provenance.detector_sha256],
          ["Verification", readable(image.provenance_status)],
        ]
      : [],
  );
}

// ---------- genomic panel ----------
function renderGenomics(g) {
  $("genome-kind").textContent = g
    ? g.sample_type === "reference_catalog"
      ? "Reference catalog"
      : g.source?.version === "local-upload"
        ? "Your VCF"
        : readable(g.sample_type)
    : "No input";
  $("genome-kind").className = "chip" + (g ? " live" : "");
  $("genome-empty").hidden = !!g;
  $("variant-scroll").hidden = !g;
  const rows = $("variant-rows");
  rows.replaceChildren();
  const variants = g?.variants || [];
  const count = (states) =>
    variants.filter((v) => states.includes(v.clinical_significance)).length;
  const pathogenic = count(["pathogenic", "likely_pathogenic"]);
  const benign = count(["benign", "likely_benign"]);
  const other = variants.length - pathogenic - benign;
  $("benign-count").textContent = g ? benign : "—";
  $("pathogenic-count").textContent = g ? pathogenic : "—";
  $("uncertain-count").textContent = g ? other : "—";
  const verdict = $("genome-verdict");
  verdict.hidden = !g;
  if (g) {
    const genes = [
      ...new Set(
        variants
          .filter((v) => ["pathogenic", "likely_pathogenic"].includes(v.clinical_significance))
          .map((v) => (v.gene || "unknown gene").split("|")[0].split(":")[0]),
      ),
    ];
    if (!variants.length) {
      verdict.className = "verdict neutral";
      verdict.textContent =
        g.counts.input > 0
          ? `No variants kept: ${g.counts.input} record(s) read, none passed the FILTER rule. Tick "Keep VCF records whose FILTER is empty" under Options if your file has no FILTER values.`
          : "The file contains no variant records.";
    } else if (pathogenic) {
      verdict.className = "verdict bad";
      verdict.textContent = `${pathogenic} pathogenic / likely pathogenic variant(s) in ClinVar: ${genes.join(", ")}. This means inherited risk, not a current cancer.`;
    } else if (benign && !other) {
      verdict.className = "verdict good";
      verdict.textContent = `All ${benign} variant(s) are benign / likely benign in ClinVar.`;
    } else {
      verdict.className = "verdict neutral";
      verdict.textContent = `No pathogenic variant found. ${other} variant(s) are uncertain or not in the local ClinVar catalog, so nothing can be said about them.`;
    }
  }
  for (const v of variants) {
    const tr = el("tr");
    const a = el("td");
    const genes = (v.gene || "Unknown gene").split("|").map((x) => x.split(":")[0]);
    const gene = el("span", genes[0] + (genes.length > 1 ? ` +${genes.length - 1}` : ""), "gene");
    gene.title = genes.join(", ");
    a.append(gene, el("span", `chr${v.chromosome}:${v.position} ${v.ref}›${v.alt}`, "allele"));
    const b = el("td");
    b.append(
      el(
        "span",
        v.clinical_significance === "unavailable" ? "not in local ClinVar" : readable(v.clinical_significance),
        "classification " + v.clinical_significance,
      ),
    );
    if (v.somatic_consequence)
      b.append(el("span", "Somatic consequence: " + readable(v.somatic_consequence), "condition"));
    const c = el("td");
    c.append(
      v.evidence_source
        ? safeLink(v.evidence_source, v.evidence_accession || "ClinVar record")
        : el("span", "No exact match in the local catalog", "review"),
    );
    for (const [value, cls] of [[v.condition, "condition"], [v.review_status, "review"]])
      if (value && value !== "unavailable") c.append(el("span", readable(value), cls));
    if (v.somatic_oncogenicity?.classification_raw)
      c.append(el("span", "Separate somatic oncogenicity: " + readable(v.somatic_oncogenicity.classification_raw), "onc"));
    if (v.warnings?.length) {
      const d = el("details", undefined, "variant-warnings");
      d.append(el("summary", "Notes"), el("p", v.warnings.join(" ")));
      c.append(d);
    }
    tr.append(a, b, c);
    rows.append(tr);
  }
  if (g && !variants.length) {
    const tr = el("tr");
    const cell = el("td", "No variants kept. This is not a negative genetic result.");
    cell.colSpan = 3;
    tr.append(cell);
    rows.append(tr);
  }
  $("genomic-footnote").textContent = g
    ? `${g.counts.retained} of ${g.counts.input} records retained. Classification is per variant; unknown or excluded variants do not mean "benign".`
    : "A pathogenic variant means inherited risk, not a current cancer.";
  dl(
    "genome-source",
    g
      ? [
          ["Provider", g.source.provider],
          ["Accession", g.source_accession],
          ["Assembly", g.reference_build],
          ["Version", g.source.version],
          ["Source URL", g.source.download_url],
          ["Input SHA256", g.source.sha256],
          ["Sample context", g.sample_type],
          ["ClinVar check", readable(g.verification?.reference_assertions)],
        ]
      : [],
  );
}

function render() {
  $("report-narrative").textContent =
    state.report?.narrative?.text || "Analyze a case to see the summary.";
  $("report-mode").textContent = state.report
    ? "Written by fixed rules (" + readable(state.report?.narrative?.mode) + "), no AI text generation."
    : "";
  const seg = state.report?.integration?.segmentation?.status;
  $("segmentation-status").textContent =
    seg && seg !== "unavailable" ? "Segmentation: " + readable(seg) : "";
  renderImaging(state.report?.imaging || null);
  renderGenomics(state.report?.genomics || null);
  $("download-html").disabled = $("download-json").disabled = !state.report;
}

// ---------- server status ----------
function setPill(id, textId, tone, text) {
  $(id).className = "pill " + tone;
  $(textId).textContent = text;
}
function showHealth(h) {
  state.health = h;
  const m = {
    ready: ["ok", "Imaging models: ready"],
    loading: ["wait", "Imaging models: loading…"],
    idle: ["wait", "Imaging models: load on first run"],
    failed: ["bad", "Imaging models: failed to load"],
    off: ["bad", "Imaging models: not set up"],
  }[h.imaging_state || (h.imaging_ready ? "ready" : "off")];
  setPill("models-pill", "models-text", m[0], m[1]);
  $("models-pill").title = h.imaging_error || "Imaging AI models";
  setPill(
    "catalog-pill",
    "catalog-text",
    h.catalog_ready ? "ok" : "bad",
    h.catalog_ready ? "ClinVar: ready" : "ClinVar: not available",
  );
}
async function checkHealth() {
  try {
    const h = await (await request("/health")).json();
    showHealth(h);
    return h;
  } catch (e) {
    setPill("models-pill", "models-text", "bad", "Server not reachable");
    return null;
  }
}
async function startup() {
  const h = await checkHealth();
  if (!h) {
    error("Cannot reach the dashboard server. Start it with scripts\\run_demo.ps1.");
    return;
  }
  const notes = [];
  if (h.imaging_state === "off") notes.push("imaging models are not set up (run scripts\\run_demo.ps1)");
  if (h.imaging_state === "failed") notes.push("the imaging models failed to load: " + (h.imaging_error || "see the server window"));
  if (!h.catalog_ready) notes.push("the ClinVar catalog is missing, so variants are read but not classified");
  status(
    notes.length
      ? "Ready, with limits: " + notes.join("; ") + "."
      : "Ready. Choose a mammogram and (optionally) a VCF, then press Analyze case.",
  );
  // Keep the model pill current while the models load in the background.
  if (["loading", "idle"].includes(h.imaging_state)) {
    const poll = setInterval(async () => {
      const next = await checkHealth();
      if (!next || !["loading"].includes(next.imaging_state)) clearInterval(poll);
    }, 3000);
  }
}

// ---------- the main flow ----------
function friendlySample(name, info) {
  const base = name.replace(/\.(jpe?g|png|vcf)$/i, "").replaceAll("_", " ");
  if (!info) return base;
  return `${base} · ${info.gene} (ClinVar: ${readable(info.clinvar_significance)})`;
}
async function loadSamples() {
  const imageChoice = $("image-choice"),
    vcfChoice = $("vcf-choice");
  imageChoice.replaceChildren(new Option("No mammogram", ""));
  vcfChoice.replaceChildren(new Option("No genome file", ""));
  let list = { mammograms: [], vcf: [] };
  try {
    list = await (await fetch("/api/samples")).json();
  } catch {}
  let profiles = {};
  if ((list.vcf || []).includes("profiles.json")) {
    try {
      const p = await (await fetch("/api/samples/vcf/profiles.json")).json();
      for (const item of p.profiles || []) profiles[item.file] = item;
    } catch {}
  }
  const imgGroup = document.createElement("optgroup");
  imgGroup.label = "Sample mammograms (CBIS-DDSM test set)";
  for (const name of list.mammograms || [])
    imgGroup.append(new Option(friendlySample(name), "sample:" + name));
  if (imgGroup.children.length) imageChoice.append(imgGroup);
  imageChoice.append(new Option("Upload my own file…", UPLOAD));
  const vcfGroup = document.createElement("optgroup");
  vcfGroup.label = "Sample VCFs (simulated, one real ClinVar variant each)";
  for (const name of (list.vcf || []).filter((n) => n.endsWith(".vcf")))
    vcfGroup.append(new Option(friendlySample(name, profiles[name]), "sample:" + name));
  if (vcfGroup.children.length) vcfChoice.append(vcfGroup);
  vcfChoice.append(new Option("Upload my own file…", UPLOAD));
  if ((list.mammograms || []).length) imageChoice.value = "sample:" + list.mammograms[0];
}
function syncUploadInputs() {
  for (const [choice, upload] of [
    ["image-choice", "image-upload"],
    ["vcf-choice", "vcf-upload"],
  ]) {
    const wanted = $(choice).value === UPLOAD;
    $(upload).hidden = !wanted;
    if (!wanted) $(upload).value = "";
  }
}
async function sampleFile(kind, name) {
  const blob = await (await request("/api/samples/" + kind + "/" + encodeURIComponent(name))).blob();
  // Set the type from the extension: the server's guess for .vcf differs between systems
  // (vCard types, "; charset=..." suffixes) and the upload check is strict.
  const type = /\.png$/i.test(name) ? "image/png" : /\.jpe?g$/i.test(name) ? "image/jpeg"
    : /\.json$/i.test(name) ? "application/json" : "text/plain";
  return new File([blob], name, { type });
}
async function pickedFile(choiceId, uploadId, kind, label) {
  const value = $(choiceId).value;
  if (!value) return null;
  if (value === UPLOAD) {
    const f = $(uploadId).files[0];
    if (!f) throw Error(`Choose the ${label} file to upload, or pick a sample from the list.`);
    return { file: f, sample: false };
  }
  return { file: await sampleFile(kind, value.slice("sample:".length)), sample: true, name: value.slice(7) };
}

async function analyze(image, genomic, provenanceText, extra = {}) {
  Object.assign(state, { segmentation: null, imaging: null, provenance: null, genomic: null, report: null, preview: null });
  render();
  if (!image && !genomic) throw Error("Choose a mammogram, a VCF, or both.");
  if (image && image.size > 20_000_000) throw Error("The mammogram is larger than 20 MB.");
  if (genomic && genomic.size > 20_000_000) throw Error("The VCF is larger than 20 MB.");
  if (image && !/\.(png|jpe?g)$/i.test(image.name))
    throw Error("The mammogram must be a .png, .jpg or .jpeg file.");
  if (genomic && !/\.(vcf|vcf\.gz|maf|maf\.gz)$/i.test(genomic.name))
    throw Error("The genome file must be a .vcf or .vcf.gz file.");
  const form = new FormData();
  if (image) {
    form.append("mammogram", image);
    form.append("input_kind", extra.synthetic ? "synthetic_fixture" : "research_image");
  }
  if (genomic) {
    form.append("file", genomic);
    if (provenanceText) form.append("provenance", provenanceText);
    form.append("file_format", /\.maf(\.gz)?$/i.test(genomic.name) ? "MAF" : "VCF");
    form.append("allow_unfiltered", Boolean(extra.unfiltered));
  }
  const h = image ? await checkHealth() : null;
  const firstLoad = h && h.imaging_state !== "ready";
  progress(
    image ? (firstLoad ? "Loading the AI models, then analyzing…" : "Analyzing the mammogram…") : "Checking the variants…",
    image
      ? (firstLoad
          ? "First run after start-up: loading three models takes about a minute. "
          : "Three models run on the CPU: about 10 to 25 seconds. ") +
          (genomic ? "The VCF is checked against ClinVar at the same time." : "")
      : "Matching each variant to the local ClinVar catalog.",
  );
  const value = await (await request("/api/analyze", { method: "POST", body: form })).json();
  state.segmentation = null;
  state.imaging = value.request.imaging;
  state.provenance = value.request.imaging_provenance;
  state.genomic = value.request.genomics;
  state.report = value.report;
  state.preview = value.preview;
  render();
  checkHealth();
  status(
    "Done. " +
      [image && "Mammogram analyzed", genomic && "VCF checked"].filter(Boolean).join(" and ") +
      ". The two results are separate evidence (not the same patient).",
  );
  document.querySelector(".evidence-grid").scrollIntoView({ behavior: "smooth", block: "start" });
}

$("image-choice").addEventListener("change", syncUploadInputs);
$("vcf-choice").addEventListener("change", syncUploadInputs);
$("analyze").addEventListener("click", () =>
  task(async () => {
    const image = await pickedFile("image-choice", "image-upload", "mammograms", "mammogram");
    const vcf = await pickedFile("vcf-choice", "vcf-upload", "vcf", "VCF");
    let provenance = null;
    if (vcf?.sample) {
      // Sample VCFs ship with their provenance record.
      provenance = await (await sampleFile("vcf", vcf.name.replace(/\.vcf$/, ".provenance.json"))).text();
    }
    await analyze(image?.file, vcf?.file, provenance, {
      synthetic: $("synthetic-image").checked,
      unfiltered: $("keep-unfiltered").checked,
    });
  }),
);

// ---------- advanced tools (unchanged behaviour) ----------
$("load-demo").addEventListener("click", () =>
  task(async () => {
    status("Loading verified public examples…");
    const value = await (
      await request("/api/demo?source=" + encodeURIComponent($("demo-source").value))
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
    if ($("image-file").files[0]) form.append("image", $("image-file").files[0]);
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
    const v = await (await request("/api/imaging", { method: "POST", body: form })).json();
    const segmentFile = $("segmentation-json").files[0];
    if (segmentFile && segmentFile.size > 4000000) throw Error("Segmentation JSON exceeds 4 MB");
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
    state.genomic = await (await request("/api/parse-variants", { method: "POST", body: form })).json();
    await refresh();
    status("Genomic file parsed and SHA256 checked. Reference assertions verified against the available local catalog.");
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
    const result = await (
      await request("/api/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...body(), genomics: next }),
      })
    ).json();
    state.genomic = next;
    state.report = result;
    render();
    status("Reference assertions checked. Original genomic input bytes cannot be reverified from JSON alone.");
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
      status("Report downloaded (check your Downloads folder).");
    }),
  );
$("reset").addEventListener("click", () => {
  Object.assign(state, { imaging: null, segmentation: null, provenance: null, genomic: null, report: null, preview: null });
  document.querySelectorAll("form").forEach((f) => f.reset());
  $("image-upload").value = $("vcf-upload").value = "";
  error(null);
  render();
  status("Cleared. Nothing you uploaded is kept by the server.");
  window.scrollTo({ top: 0, behavior: "smooth" });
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

render();
loadSamples().then(syncUploadInputs);
startup();
