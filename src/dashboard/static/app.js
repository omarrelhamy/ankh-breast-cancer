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
  samples: { mammograms: [], vcf: [], results: [] },
  profiles: {},
  sampleResult: null, // {date} when the imaging panel shows a saved sample result
  genomicSample: false,
};
const ns = "http://www.w3.org/2000/svg";
const readable = (value) => String(value ?? "Unavailable").replaceAll("_", " ");
const pct = (p) => (p * 100).toFixed(1) + "%";
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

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
  $("error").textContent = text ? t("err_prefix") + text : "";
}
async function request(url, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw Error(t("err_server"));
  }
  if (!response.ok) {
    let msg = `HTTP ${response.status}`;
    try {
      msg = (await response.json()).detail || msg;
    } catch {}
    if (response.status === 413) msg = t("err_413");
    if (response.status === 429) msg = t("err_busy");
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
  document.querySelectorAll("button,input,select").forEach((e) => (e.disabled = true));
  try {
    await fn();
  } catch (e) {
    error(e.message);
    status(t("nothing_changed"));
  } finally {
    progress(null);
    state.busy = false;
    document.body.classList.remove("busy");
    document.querySelectorAll("button,input,select").forEach((e) => (e.disabled = false));
    $("download-html").disabled = $("download-json").disabled = !state.report;
  }
}
function dl(id, entries) {
  const node = $(id);
  node.replaceChildren();
  for (const [key, value] of entries) {
    node.append(el("dt", key));
    const dd = el("dd");
    dd.append(key === "Source URL" ? safeLink(value, value) : document.createTextNode(String(value ?? "Not provided")));
    node.append(dd);
  }
}
function animateIn(node) {
  if (reduceMotion || !node) return;
  node.classList.remove("enter");
  void node.offsetWidth;
  node.classList.add("enter");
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
    for (const [k, v] of Object.entries({ x: b.x1, y: b.y1, width: b.x2 - b.x1, height: b.y2 - b.y1 }))
      box.setAttribute(k, v);
    box.setAttribute("class", "box " + (lesion?.label || ""));
    box.setAttribute("stroke-width", Math.max(3, scale / 200));
    box.style.animationDelay = 250 + i * 120 + "ms";
    const tip = document.createElementNS(ns, "title");
    tip.textContent = lesion ? `#${i + 1}: ${pct(lesion.malignancy_probability)}` : `#${i + 1}`;
    box.append(tip);
    svg.append(box);
    const label = document.createElementNS(ns, "text");
    label.textContent = `#${i + 1}`;
    label.setAttribute("x", Math.max(0, b.x1 - scale * 0.075));
    label.setAttribute("y", Math.max(scale * 0.05, b.y1 + scale * 0.045));
    label.setAttribute("class", "box-label " + (lesion?.label || ""));
    label.setAttribute("font-size", scale * 0.05);
    label.setAttribute("direction", "ltr");
    svg.append(label);
  }
}
function imagingVerdict(image) {
  const s = image.original_output.summary;
  const lesions = lesionList(image);
  const n = lesions.filter((l) => l.label === "malignant").length;
  const score = pct(s.max_malignancy_probability);
  if (s.overall_label === "malignant_suspected") return ["bad", t("v_bad", { n, score })];
  if (s.overall_label === "benign") return ["good", t("v_benign", { n: lesions.length, score })];
  return ["good", t("v_none")];
}
function renderImaging(image) {
  drawImage(image);
  const synthetic = image?.data_kind === "synthetic_fixture";
  $("image-kind").textContent = !image
    ? "—"
    : synthetic
      ? t("chip_synth")
      : image.provenance?.input_kind === "synthetic_fixture"
        ? t("chip_synth_input")
        : state.sampleResult
          ? t("chip_saved")
          : t("chip_live");
  $("image-kind").className = "chip" + (synthetic ? " synthetic" : image ? " live" : "");
  const verdict = $("image-verdict");
  verdict.hidden = !image;
  if (image) {
    const [tone, text] = imagingVerdict(image);
    verdict.className = "verdict " + tone;
    verdict.textContent = (synthetic ? t("illustration") : "") + text;
  }
  $("probability").textContent = image
    ? "malignancy_probability" in image
      ? pct(image.malignancy_probability)
      : "N/A"
    : "—";
  const threshold = image?.original_output?.summary?.classifier_threshold;
  $("probability-label").textContent = image ? (synthetic ? t("illustrative") : t("alert_line", { score: pct(threshold) })) : "";
  $("lesion-count").textContent = image ? image.boxes.length : "—";
  $("detection-label").textContent = image ? (synthetic ? t("illustrative_boxes") : t("areas")) : "";
  const rows = $("lesion-rows");
  rows.replaceChildren();
  const lesions = lesionList(image);
  $("lesion-scroll").hidden = !lesions.length;
  lesions.forEach((l, i) => {
    const tr = el("tr");
    tr.append(el("td", "#" + (i + 1)), el("td", pct(l.malignancy_probability)), el("td"), el("td", pct(l.detection_confidence)));
    tr.children[2].append(
      el("span", l.label === "malignant" ? t("call_bad") : t("call_ok"), "classification " + (l.label === "malignant" ? "pathogenic" : "benign")),
    );
    rows.append(tr);
  });
  $("image-warning").textContent = image
    ? (image.provenance?.input_kind === "synthetic_fixture" ? t("img_note_synth") : "") +
      (state.sampleResult ? t("saved_note", { date: state.sampleResult.date }) + " " : "") +
      t("img_note")
    : "";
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
const RISKY = ["pathogenic", "likely_pathogenic"];
const SAFE = ["benign", "likely_benign"];
function geneName(v) {
  return (v.gene || t("unknown_gene")).split("|")[0].split(":")[0];
}
function renderGenomics(g) {
  $("genome-kind").textContent = !g
    ? "—"
    : g.sample_type === "reference_catalog"
      ? t("chip_catalog")
      : g.source?.version === "local-upload"
        ? t("chip_vcf_own")
        : state.genomicSample
          ? t("chip_vcf_sample")
          : readable(g.sample_type);
  $("genome-kind").className = "chip" + (g ? " live" : "");
  $("genome-empty").hidden = !!g;
  $("variant-scroll").hidden = !g;
  const rows = $("variant-rows");
  rows.replaceChildren();
  const variants = g?.variants || [];
  const count = (states) => variants.filter((v) => states.includes(v.clinical_significance)).length;
  const pathogenic = count(RISKY);
  const benign = count(SAFE);
  const other = variants.length - pathogenic - benign;
  $("benign-count").textContent = g ? benign : "—";
  $("pathogenic-count").textContent = g ? pathogenic : "—";
  $("uncertain-count").textContent = g ? other : "—";
  const verdict = $("genome-verdict");
  verdict.hidden = !g;
  if (g) {
    const genes = [...new Set(variants.filter((v) => RISKY.includes(v.clinical_significance)).map(geneName))];
    if (!variants.length) {
      verdict.className = "verdict neutral";
      verdict.textContent = g.counts.input > 0 ? t("g_v_none_kept", { n: g.counts.input }) : t("g_v_empty");
    } else if (pathogenic) {
      verdict.className = "verdict bad";
      verdict.textContent = t("g_v_bad", { n: pathogenic, genes: genes.join(", ") });
    } else if (benign && !other) {
      verdict.className = "verdict good";
      verdict.textContent = t("g_v_ok", { n: benign });
    } else {
      verdict.className = "verdict neutral";
      verdict.textContent = t("g_v_unknown", { n: other });
    }
  }
  for (const v of variants) {
    const tr = el("tr");
    const a = el("td");
    const genes = (v.gene || t("unknown_gene")).split("|").map((x) => x.split(":")[0]);
    const gene = el("span", genes[0] + (genes.length > 1 ? ` +${genes.length - 1}` : ""), "gene");
    gene.title = genes.join(", ");
    a.append(gene);
    const b = el("td");
    const key = v.clinical_significance;
    b.append(
      el("span", I18N.en["mean_" + key] ? t("mean_" + key) : readable(key), "classification " + key),
      el("span", I18N.en["why_" + key] ? t("why_" + key) : "", "condition"),
    );
    if (v.somatic_consequence) b.append(el("span", "Somatic consequence: " + readable(v.somatic_consequence), "condition"));
    const c = el("td");
    c.append(
      v.evidence_source ? safeLink(v.evidence_source, v.evidence_accession || "ClinVar") : el("span", t("no_match"), "review"),
      el("span", `chr${v.chromosome}:${v.position} ${v.ref}›${v.alt}`, "allele"),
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
    const cell = el("td", t("no_kept_row"));
    cell.colSpan = 3;
    tr.append(cell);
    rows.append(tr);
  }
  $("genomic-footnote").textContent = g ? t("footnote", { kept: g.counts.retained, total: g.counts.input }) : "";
  // The legacy check expects this wording in English.
  if (g) $("genomic-footnote").dataset.en = `${g.counts.retained} of ${g.counts.input} records retained.`;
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

function renderTakeaway() {
  const items = [];
  if (!$("image-verdict").hidden) items.push([t("tk_mammogram"), $("image-verdict").textContent, $("image-verdict").className]);
  if (!$("genome-verdict").hidden) items.push([t("tk_genetic"), $("genome-verdict").textContent, $("genome-verdict").className]);
  $("takeaway").hidden = !items.length;
  const list = $("takeaway-list");
  list.replaceChildren();
  items.forEach(([title, text, cls], i) => {
    const li = el("li", undefined, cls.replace("verdict", "tone"));
    li.style.animationDelay = i * 90 + "ms";
    li.append(el("b", title + ": "), document.createTextNode(text));
    list.append(li);
  });
}

function render() {
  $("report-narrative").textContent = state.report?.narrative?.text || "";
  $("report-mode").textContent = state.report ? t("rule_text", { mode: readable(state.report?.narrative?.mode) }) : "";
  const seg = state.report?.integration?.segmentation?.status;
  $("segmentation-status").textContent = seg && seg !== "unavailable" ? "Segmentation: " + readable(seg) : "";
  renderImaging(state.report?.imaging || null);
  renderGenomics(state.report?.genomics || null);
  renderTakeaway();
  $("download-html").disabled = $("download-json").disabled = !state.report;
}

// ---------- server status ----------
function setPill(id, textId, tone, text) {
  $(id).className = "pill " + tone;
  $(textId).textContent = text;
}
function showHealth(h) {
  state.health = h;
  const m = { ready: "ok", loading: "wait", idle: "wait", failed: "bad", off: "bad" };
  const key = h.imaging_state || (h.imaging_ready ? "ready" : "off");
  setPill("models-pill", "models-text", m[key], t("ai_" + key));
  $("models-pill").title = h.imaging_error || "";
  setPill("catalog-pill", "catalog-text", h.catalog_ready ? "ok" : "bad", h.catalog_ready ? t("gen_ready") : t("gen_missing"));
  const limit = h.upload_limit_bytes;
  $("image-hint").textContent = limit && limit < 20_000_000 ? t("image_hint_limit", { mb: (limit / 1e6).toFixed(1) }) : t("image_hint");
}
async function checkHealth() {
  try {
    const h = await (await request("/health")).json();
    showHealth(h);
    return h;
  } catch {
    setPill("models-pill", "models-text", "bad", t("server_down"));
    return null;
  }
}
function readyText(h) {
  const notes = [];
  if (h.imaging_state === "off") notes.push(t("note_ai_off"));
  if (h.imaging_state === "failed") notes.push(t("note_ai_failed", { error: h.imaging_error || "" }));
  if (!h.catalog_ready) notes.push(t("note_no_catalog"));
  return notes.length ? t("ready_limits", { notes: notes.join("; ") }) : t("ready");
}
async function startup() {
  const h = await checkHealth();
  if (!h) {
    error(t("err_server"));
    return;
  }
  status(readyText(h));
  if (h.imaging_state === "loading") {
    const poll = setInterval(async () => {
      const next = await checkHealth();
      if (!next || next.imaging_state !== "loading") clearInterval(poll);
    }, 3000);
  }
}

// ---------- samples ----------
function friendlySample(name, info) {
  const stem = name.replace(/\.(jpe?g|png|vcf)$/i, "");
  if (I18N.en["s_" + stem]) return t("s_" + stem);
  if (!info) return stem.replaceAll("_", " ");
  const n = Number((name.match(/(\d+)\.vcf$/) || [])[1] || 0);
  return t(info.group === "pathogenic" ? "s_vcf_risk" : "s_vcf_safe", { n, gene: info.gene });
}
function fillSampleLists() {
  const imageChoice = $("image-choice"),
    vcfChoice = $("vcf-choice");
  const keep = [imageChoice.value, vcfChoice.value];
  imageChoice.replaceChildren(new Option(t("no_image"), ""));
  vcfChoice.replaceChildren(new Option(t("no_vcf"), ""));
  const imgGroup = document.createElement("optgroup");
  imgGroup.label = t("group_images");
  for (const name of state.samples.mammograms || []) imgGroup.append(new Option(friendlySample(name), "sample:" + name));
  if (imgGroup.children.length) imageChoice.append(imgGroup);
  imageChoice.append(new Option(t("upload_own"), UPLOAD));
  const vcfGroup = document.createElement("optgroup");
  vcfGroup.label = t("group_vcf");
  for (const name of (state.samples.vcf || []).filter((n) => n.endsWith(".vcf")))
    vcfGroup.append(new Option(friendlySample(name, state.profiles[name]), "sample:" + name));
  if (vcfGroup.children.length) vcfChoice.append(vcfGroup);
  vcfChoice.append(new Option(t("upload_own"), UPLOAD));
  imageChoice.value = keep[0] || "";
  vcfChoice.value = keep[1] || "";
}
async function loadSamples() {
  try {
    state.samples = await (await fetch("/api/samples")).json();
  } catch {}
  if ((state.samples.vcf || []).includes("profiles.json")) {
    try {
      const p = await (await fetch("/api/samples/vcf/profiles.json")).json();
      for (const item of p.profiles || []) state.profiles[item.file] = item;
    } catch {}
  }
  fillSampleLists();
  const first = (state.samples.mammograms || []).includes("malignant_mass.jpg") ? "malignant_mass.jpg" : (state.samples.mammograms || [])[0];
  if (first) $("image-choice").value = "sample:" + first;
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
  const type = /\.png$/i.test(name) ? "image/png" : /\.jpe?g$/i.test(name) ? "image/jpeg" : /\.json$/i.test(name) ? "application/json" : "text/plain";
  return new File([blob], name, { type });
}
async function pickedFile(choiceId, uploadId, kind, what) {
  const value = $(choiceId).value;
  if (!value) return null;
  if (value === UPLOAD) {
    const f = $(uploadId).files[0];
    if (!f) throw Error(t("err_pick", { what: t(what) }));
    return { file: f, sample: false };
  }
  const name = value.slice("sample:".length);
  return { name, sample: true, file: null, kind };
}

// ---------- the main flow ----------
async function analyze(image, genomic, provenanceText, extra = {}) {
  Object.assign(state, { segmentation: null, imaging: null, provenance: null, genomic: null, report: null, preview: null });
  render();
  if (!image && !genomic && !extra.saved) throw Error(t("err_none"));
  if (image && !/\.(png|jpe?g)$/i.test(image.name)) throw Error(t("err_img_type"));
  if (genomic && !/\.(vcf|vcf\.gz|maf|maf\.gz)$/i.test(genomic.name)) throw Error(t("err_vcf_type"));
  const limit = state.health?.upload_limit_bytes || 20_000_000;
  const size = (image?.size || 0) + (genomic?.size || 0);
  if (size > limit) throw Error(t("err_big", { size: (size / 1e6).toFixed(1), mb: (limit / 1e6).toFixed(1) }));
  let value = null;
  if (image || genomic) {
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
    if (image) progress(t(firstLoad ? "p_loading" : "p_running"), t(firstLoad ? "p_loading_d" : "p_running_d") + (genomic ? t("p_also_vcf") : ""));
    else progress(t("p_vcf"), t("p_vcf_d"));
    value = await (await request("/api/analyze", { method: "POST", body: form })).json();
  }
  if (extra.saved) {
    // Saved output of the same frozen system for a sample mammogram: combine it with the
    // genetic result (if any) through the normal report endpoint.
    if (!value) progress(t("p_saved"), t("p_saved_d"));
    state.imaging = extra.saved.imaging;
    state.provenance = extra.saved.imaging_provenance;
    state.genomic = value?.request?.genomics || null;
    state.preview = extra.savedPreview;
    state.report = await (
      await request("/api/report", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body()) })
    ).json();
    state.sampleResult = { date: extra.saved.computed_on || "" };
  } else {
    state.sampleResult = null;
    state.imaging = value.request.imaging;
    state.provenance = value.request.imaging_provenance;
    state.genomic = value.request.genomics;
    state.report = value.report;
    state.preview = value.preview;
  }
  state.segmentation = null;
  render();
  checkHealth();
  const parts = [state.imaging && (extra.saved ? t("done_saved") : t("done_img")), genomic && t("done_vcf")].filter(Boolean);
  status(t("done", { parts: parts.join(" · ") }));
  for (const node of [$("takeaway"), ...document.querySelectorAll(".evidence-grid .panel")]) animateIn(node);
  $("takeaway").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
}

$("image-choice").addEventListener("change", syncUploadInputs);
$("vcf-choice").addEventListener("change", syncUploadInputs);
$("analyze").addEventListener("click", () =>
  task(async () => {
    const image = await pickedFile("image-choice", "image-upload", "mammograms", "what_mammogram");
    const vcf = await pickedFile("vcf-choice", "vcf-upload", "vcf", "what_vcf");
    let provenance = null,
      vcfFile = vcf?.file || null;
    state.genomicSample = Boolean(vcf?.sample);
    if (vcf?.sample) {
      vcfFile = await sampleFile("vcf", vcf.name);
      // Sample VCFs ship with their provenance record.
      provenance = await (await sampleFile("vcf", vcf.name.replace(/\.vcf$/, ".provenance.json"))).text();
    }
    let imageFile = image?.file || null,
      saved = null,
      savedPreview = null;
    if (image?.sample) {
      const resultName = image.name.replace(/\.(jpe?g|png)$/i, ".json");
      if (!$("live-samples").checked && (state.samples.results || []).includes(resultName)) {
        saved = await (await request("/api/samples/results/" + encodeURIComponent(resultName))).json();
        savedPreview = "/api/samples/mammograms/" + encodeURIComponent(image.name);
      } else {
        imageFile = await sampleFile("mammograms", image.name);
      }
    }
    await analyze(imageFile, vcfFile, provenance, {
      synthetic: $("synthetic-image").checked,
      unfiltered: $("keep-unfiltered").checked,
      saved,
      savedPreview,
    });
  }),
);
$("lang").addEventListener("click", () => {
  LANG = LANG === "ar" ? "en" : "ar";
  const url = new URL(location.href);
  if (LANG === "ar") url.searchParams.set("lang", "ar");
  else url.searchParams.delete("lang");
  history.replaceState(null, "", url);
  applyLanguage();
  fillSampleLists();
  render();
  if (state.health) {
    showHealth(state.health);
    if (!state.report) status(readyText(state.health));
  }
});

// Count-up for the headline numbers, once, when they scroll into view.
function countUp() {
  const nodes = document.querySelectorAll(".count");
  if (reduceMotion || !("IntersectionObserver" in window)) return;
  const seen = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      seen.unobserve(entry.target);
      const node = entry.target,
        to = Number(node.dataset.to),
        start = performance.now();
      const step = (now) => {
        const k = Math.min(1, (now - start) / 900);
        node.textContent = Math.round(to * (1 - Math.pow(1 - k, 3)));
        if (k < 1) requestAnimationFrame(step);
      };
      node.textContent = "0";
      requestAnimationFrame(step);
    }
  });
  nodes.forEach((n) => seen.observe(n));
}
for (const node of document.querySelectorAll(".reveal")) node.classList.add("enter");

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
      status(t("downloaded"));
    }),
  );
$("reset").addEventListener("click", () => {
  Object.assign(state, { imaging: null, segmentation: null, provenance: null, genomic: null, report: null, preview: null });
  document.querySelectorAll("form").forEach((f) => f.reset());
  $("image-upload").value = $("vcf-upload").value = "";
  error(null);
  render();
  status(t("cleared"));
  state.sampleResult = null;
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

applyLanguage();
render();
loadSamples().then(syncUploadInputs);
startup();
countUp();
