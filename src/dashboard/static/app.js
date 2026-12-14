"use strict";
const $ = (id) => document.getElementById(id);
const UPLOAD = "__upload__";
const ns = "http://www.w3.org/2000/svg";
const state = {
  imaging: null,
  provenance: null,
  genomic: null,
  report: null,
  preview: null,
  busy: false,
  health: null,
  samples: { mammograms: [], vcf: [], results: [] },
  saved: {}, // sample image name -> saved result JSON (with its known diagnosis)
  profiles: {},
  selected: "", // "sample:<name>" or UPLOAD
  caseInfo: null, // known diagnosis of the open sample case
  sampleResult: null, // {date} when the result shown is a saved one
  explain: null, // per spot: AI's type, size and class split, aligned with the lesions
  genomicSample: false,
};
const readable = (value) => String(value ?? "Unavailable").replaceAll("_", " ");
const pct = (p) => (p * 100).toFixed(1) + "%";
const stem = (name) => name.replace(/\.(jpe?g|png|vcf|json)$/i, "");

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function safeLink(url, text) {
  try {
    const u = new URL(url);
    if (u.protocol !== "https:" || u.username || u.password || u.hostname === "localhost") return el("span", text);
    const a = el("a", text);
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
    segmentation: null,
    imaging: state.imaging,
    imaging_provenance: state.provenance,
    genomics: state.genomic,
  };
}

// ---------- progress (shown over the viewer) ----------
let progressTimer = null;
function progress(title, detail) {
  const box = $("progress");
  clearInterval(progressTimer);
  progressTimer = null;
  if (!title) {
    box.hidden = true;
    return;
  }
  $("progress-title").textContent = title;
  $("progress-detail").textContent = detail || "";
  const start = Date.now();
  $("progress-time").textContent = "0 s";
  progressTimer = setInterval(() => ($("progress-time").textContent = Math.round((Date.now() - start) / 1000) + " s"), 500);
  box.hidden = false;
}
async function task(fn) {
  if (state.busy) return;
  state.busy = true;
  error(null);
  document.body.classList.add("busy");
  const controls = document.querySelectorAll(".cases button, .cases input, .cases select, #download-html");
  controls.forEach((e) => (e.disabled = true));
  try {
    await fn();
  } catch (e) {
    error(e.message);
    status("");
  } finally {
    progress(null);
    $("image-stage").classList.remove("scanning");
    state.busy = false;
    document.body.classList.remove("busy");
    controls.forEach((e) => (e.disabled = false));
    $("download-html").disabled = !state.report;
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

// ---------- viewer ----------
function lesionList(image) {
  return image?.original_output?.lesions || [];
}
function svgNode(tag, attrs) {
  const node = document.createElementNS(ns, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}
function drawViewer() {
  const svg = $("image-view");
  const image = state.report?.imaging || null;
  const size = image?.original_output?.image || state.previewSize;
  const href = state.preview;
  svg.replaceChildren();
  const show = Boolean(size && (href || image));
  svg.toggleAttribute("hidden", !show);
  $("image-empty").hidden = show;
  $("layers").hidden = !image;
  $("truth-layer").hidden = !(image && state.caseInfo);
  if (!show) return;
  svg.setAttribute("viewBox", `0 0 ${size.width} ${size.height}`);
  if (href) svg.append(svgNode("image", { href, width: size.width, height: size.height, preserveAspectRatio: "none" }));
  if (!image) return;
  const scale = Math.max(size.width, size.height / 2);
  const stroke = Math.max(3, scale / 220);
  const lesions = lesionList(image);
  image.boxes.forEach((b, i) => {
    const lesion = lesions[i];
    const label = spotState(lesion, state.explain?.[i]);
    const g = svgNode("g", { class: "finding " + label, "data-i": i });
    g.style.animationDelay = 120 + i * 90 + "ms";
    g.append(svgNode("rect", { x: b.x1, y: b.y1, width: b.x2 - b.x1, height: b.y2 - b.y1, "stroke-width": stroke }));
    const tag = scale * 0.045;
    const tx = Math.max(0, b.x1 - tag * 1.1);
    const ty = Math.max(0, b.y1 - tag * 0.1);
    g.append(svgNode("rect", { x: tx, y: ty, width: tag, height: tag, rx: tag * 0.18, class: "tag" }));
    const num = svgNode("text", { x: tx + tag / 2, y: ty + tag * 0.72, "font-size": tag * 0.62, "text-anchor": "middle", direction: "ltr" });
    num.textContent = String(i + 1);
    g.append(num);
    const tip = svgNode("title", {});
    tip.textContent = `${i + 1}: ${t("s_" + label)}`;
    g.append(tip);
    svg.append(g);
  });
  if (state.caseInfo?.lesion_box_xyxy) {
    // The biopsy-confirmed lesion: a dashed cyan ring with a text label, so it never
    // looks like one of the AI's numbered boxes.
    const [x1, y1, x2, y2] = state.caseInfo.lesion_box_xyxy;
    const pad = scale * 0.03;
    const g = svgNode("g", { class: "truth-mark-group" });
    const ring = svgNode("ellipse", {
      cx: (x1 + x2) / 2,
      cy: (y1 + y2) / 2,
      rx: (x2 - x1) / 2 + pad,
      ry: (y2 - y1) / 2 + pad,
      class: "truth-mark",
      fill: "none",
      "stroke-width": stroke,
      "stroke-dasharray": `${stroke * 3} ${stroke * 2.5}`,
    });
    const label = svgNode("text", {
      x: (x1 + x2) / 2,
      y: y2 + pad + scale * 0.05,
      "font-size": scale * 0.035,
      "text-anchor": "middle",
      class: "truth-tag",
    });
    label.textContent = t("layer_truth");
    g.append(ring, label);
    svg.append(g);
  }
  svg.classList.toggle("hide-ai", !$("show-ai").checked);
  svg.classList.toggle("hide-truth", !$("show-truth").checked);
}
function highlight(i, on) {
  for (const node of document.querySelectorAll(`#image-view .finding[data-i="${i}"], #finding-list li[data-i="${i}"]`))
    node.classList.toggle("hot", on);
}

// ---------- mammogram report ----------
// A spot is flagged when its cancer score reaches the frozen alert line (unchanged).
// Among flagged spots, "unsure" means the AI's own top guess for that spot is benign or
// normal tissue; "likely" means cancer is its top guess. No new threshold is involved.
function spotState(lesion, x) {
  if (!lesion || lesion.label !== "malignant") return "clear";
  const p = x?.probabilities;
  if (!p) return "flagged";
  return p.malignant >= Math.max(p.benign, p.normal) ? "likely" : "unsure";
}
const whole = (p) => Math.round(p * 100) + "%";
function sizeWord(x, image) {
  if (!x?.size_px) return "";
  const share = Math.max(...x.size_px) / Math.min(image.width, image.height);
  return t(share < 0.12 ? "size_small" : share < 0.3 ? "size_medium" : "size_large");
}
function topGuess(p) {
  return ["malignant", "benign", "normal"].reduce((a, b) => (p[b] > p[a] ? b : a));
}
function reason(stateName, lesion, x, line) {
  const p = x?.probabilities;
  const score = whole(lesion.malignancy_probability);
  if (!p) return t(stateName === "clear" ? "r_clear_simple" : "r_flag_simple", { score, line });
  const top = topGuess(p);
  const vars = { score, line, top: t("g_" + top), topp: whole(p[top]) };
  if (stateName === "likely") return t("r_likely", vars);
  if (stateName === "unsure") return t("r_unsure", vars);
  return t(top === "malignant" ? "r_clear_simple" : "r_clear", vars);
}
function splitBar(x, lesion, line) {
  const bar = el("div", undefined, "split");
  const p = x?.probabilities || { malignant: lesion.malignancy_probability };
  for (const [key, cls] of [["malignant", "c-cancer"], ["benign", "c-benign"], ["normal", "c-normal"]]) {
    if (p[key] == null) continue;
    const part = el("i", undefined, cls);
    part.style.width = (p[key] * 100).toFixed(1) + "%";
    part.title = t("k_" + (key === "malignant" ? "cancer" : key)) + " " + whole(p[key]);
    bar.append(part);
  }
  const tick = el("b", undefined, "line");
  tick.style.insetInlineStart = (line * 100).toFixed(1) + "%";
  tick.title = t("line_title");
  bar.append(tick);
  return bar;
}
function renderImaging() {
  const image = state.report?.imaging || null;
  $("image-placeholder").hidden = !!image;
  $("how").classList.toggle("compact", !!image);
  $("image-result").hidden = !image;
  if (!image) return;
  const synthetic = image.data_kind === "synthetic_fixture";
  const s = image.original_output.summary;
  const size = image.original_output.image;
  const line = s.classifier_threshold ?? 0.2;
  const lesions = lesionList(image);
  const states = lesions.map((l, i) => spotState(l, state.explain?.[i]));
  const flagged = states.filter((v) => v !== "clear").length;
  const verdict = !lesions.length
    ? "none"
    : states.includes("likely")
      ? "likely"
      : states.includes("flagged")
        ? "flagged"
        : states.includes("unsure")
          ? "unsure"
          : "clear";
  const tone = { likely: "bad", flagged: "bad", unsure: "warn", clear: "good", none: "good" }[verdict];
  $("image-verdict").className = "assessment " + tone;
  $("verdict-path").setAttribute("d", {
    bad: "M12 4l9 16H3zM12 10v4M12 17v.5",
    warn: "M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6M12 17v.5",
    good: "M5 12.5l4.5 4.5L19 7.5",
  }[tone]);
  $("tile-checked").textContent = lesions.length;
  $("tile-flagged").textContent = flagged;
  $("tile-flagged").parentElement.classList.toggle("zero", !flagged);
  $("assessment-word").textContent = t("w_" + verdict);
  $("assessment-text").textContent = t("v_" + verdict, { n: flagged, total: lesions.length });

  const info = state.caseInfo;
  $("truth-box").hidden = !info;
  if (info) {
    $("truth-text").textContent = t("truth_text", {
      pathology: t("pathology_" + info.pathology),
      abnormality: t("abnormality_" + info.abnormality),
    });
    const suspicious = s.overall_label === "malignant_suspected";
    const cancer = info.pathology === "malignant";
    const key = cancer ? (suspicious ? "o_correct" : "o_missed") : suspicious ? "o_false_alarm" : "o_correct";
    $("truth-outcome").textContent = t(key);
    $("truth-outcome").className = "outcome " + (key === "o_correct" ? "good" : "bad");
  }

  const list = $("finding-list");
  list.replaceChildren();
  lesions.forEach((l, i) => {
    const x = state.explain?.[i];
    const st = states[i];
    const li = el("li", undefined, "finding-row " + st);
    li.dataset.i = i;
    li.tabIndex = 0;
    const kind = x?.type ? t("type_" + x.type) : "";
    const head = el("div", undefined, "spot-head");
    head.append(el("span", String(i + 1), "n"), el("span", t("s_" + st), "label"), el("span", [kind, sizeWord(x, size)].filter(Boolean).join(" · "), "meta"));
    li.append(head, splitBar(x, l, line), el("p", reason(st, l, x, whole(line)), "why"));
    for (const [ev, on] of [["mouseenter", true], ["mouseleave", false], ["focus", true], ["blur", false]])
      li.addEventListener(ev, () => highlight(i, on));
    list.append(li);
  });
  if (!lesions.length) list.append(el("li", t("no_findings"), "finding-row none"));

  $("image-kind").textContent = synthetic ? t("chip_synth") : state.sampleResult ? t("chip_saved", { date: state.sampleResult.date }) : t("chip_live");
  $("image-warning").textContent = (state.sampleResult ? t("saved_note", { date: state.sampleResult.date }) + " " : "") + t("img_note");
  dl("image-source", [
    ["Model", image.model],
    ["Model version", image.provenance.model_version],
    ["Input kind", readable(image.provenance.input_kind || image.data_kind)],
    ["Classifier checkpoint SHA256", image.provenance.checkpoint_sha256],
    ["Detector checkpoint SHA256", image.provenance.detector_sha256],
    ["Verification", readable(image.provenance_status)],
  ]);
}

// ---------- genetics report ----------
const RISKY = ["pathogenic", "likely_pathogenic"];
const SAFE = ["benign", "likely_benign"];
function geneName(v) {
  return (v.gene || t("unknown_gene")).split("|")[0].split(":")[0];
}
function renderGenomics() {
  const g = state.report?.genomics || null;
  $("genome-empty").hidden = !!g;
  $("genome-result").hidden = !g;
  $("genetics-dot").hidden = !g;
  if (!g) return;
  $("genome-kind").textContent =
    g.sample_type === "reference_catalog"
      ? t("chip_catalog")
      : g.source?.version === "local-upload"
        ? t("chip_vcf_own")
        : state.genomicSample
          ? t("chip_vcf_sample")
          : readable(g.sample_type);
  const variants = g.variants || [];
  const count = (states) => variants.filter((v) => states.includes(v.clinical_significance)).length;
  const pathogenic = count(RISKY);
  const benign = count(SAFE);
  const other = variants.length - pathogenic - benign;
  $("pathogenic-count").textContent = pathogenic;
  $("benign-count").textContent = benign;
  $("uncertain-count").textContent = other;
  const genes = [...new Set(variants.filter((v) => RISKY.includes(v.clinical_significance)).map(geneName))];
  let tone = "neutral",
    word = t("g_w_unknown"),
    text;
  if (!variants.length) text = g.counts.input > 0 ? t("g_v_none_kept", { n: g.counts.input }) : t("g_v_empty");
  else if (pathogenic) [tone, word, text] = ["bad", t("g_w_risk"), t("g_v_bad", { n: pathogenic, genes: genes.join(", ") })];
  else if (benign && !other) [tone, word, text] = ["good", t("g_w_ok"), t("g_v_ok", { n: benign })];
  else [word, text] = [t(benign ? "g_w_ok" : "g_w_unknown"), t("g_v_unknown", { n: other })];
  $("genome-verdict").className = "assessment " + tone;
  $("genome-word").textContent = word;
  $("genome-text").textContent = text;
  $("genetics-dot").className = "tab-dot " + tone;

  const rows = $("variant-rows");
  rows.replaceChildren();
  for (const v of variants) {
    const tr = el("tr");
    const genesOf = (v.gene || t("unknown_gene")).split("|").map((x) => x.split(":")[0]);
    const a = el("td");
    const gene = el("span", genesOf[0] + (genesOf.length > 1 ? ` +${genesOf.length - 1}` : ""), "gene");
    gene.title = genesOf.join(", ");
    a.append(gene);
    const key = v.clinical_significance;
    const b = el("td");
    b.append(
      el("span", I18N.en["mean_" + key] ? t("mean_" + key) : readable(key), "classification " + key),
      el("span", I18N.en["why_" + key] ? t("why_" + key) : "", "sub"),
    );
    const c = el("td");
    c.append(
      v.evidence_source ? safeLink(v.evidence_source, v.evidence_accession || "ClinVar") : el("span", t("no_match"), "sub"),
      el("span", `chr${v.chromosome}:${v.position} ${v.ref}>${v.alt}`, "sub allele"),
    );
    if (v.condition && v.condition !== "unavailable") c.append(el("span", readable(v.condition), "sub"));
    tr.append(a, b, c);
    rows.append(tr);
  }
  if (!variants.length) {
    const tr = el("tr");
    const cell = el("td", t("no_kept_row"));
    cell.colSpan = 3;
    tr.append(cell);
    rows.append(tr);
  }
  $("genomic-footnote").textContent = t("footnote", { kept: g.counts.retained, total: g.counts.input });
  dl("genome-source", [
    ["Provider", g.source.provider],
    ["Accession", g.source_accession],
    ["Assembly", g.reference_build],
    ["Version", g.source.version],
    ["Source URL", g.source.download_url],
    ["Input SHA256", g.source.sha256],
    ["ClinVar check", readable(g.verification?.reference_assertions)],
  ]);
}

function renderSummary() {
  const image = state.report?.imaging || null;
  const g = state.report?.genomics || null;
  const both = Boolean(image || g);
  $("report-empty").hidden = both;
  $("report-result").hidden = !both;
  if (!both) return;
  const tile = (id, verdict, word, has) => {
    const tone = has ? ["bad", "warn", "good"].find((c) => $(verdict).classList.contains(c)) || "" : "empty";
    $(id).className = "sum-tile " + tone;
    $(id + "-word").textContent = has ? $(word).textContent : t("sum_none");
  };
  tile("sum-image", "image-verdict", "assessment-word", Boolean(image));
  tile("sum-gen", "genome-verdict", "genome-word", Boolean(g));
  // Rule-based reading of both results together. It never merges them into one score.
  const imageTone = image ? ["bad", "warn", "good"].find((c) => $("image-verdict").classList.contains(c)) : null;
  const variants = g?.variants || [];
  const risky = variants.filter((v) => RISKY.includes(v.clinical_significance));
  const genes = [...new Set(risky.map(geneName))].join(", ");
  const unclear = variants.length - risky.length - variants.filter((v) => SAFE.includes(v.clinical_significance)).length;
  let key;
  if (!imageTone) key = "c_no_image";
  else if (!g) key = "c_no_vcf";
  else key = { bad: "c_flag", warn: "c_unsure", good: "c_clear" }[imageTone] + (risky.length ? "_risk" : "_norisk");
  $("conclusion-text").textContent = t(key, { genes });
  const flags = $("flag-list");
  flags.replaceChildren();
  const spots = image ? lesionList(image).filter((l) => l.label === "malignant").length : 0;
  if (image) flags.append(el("li", t("f_spots", { n: spots }), spots ? "bad" : "good"));
  for (const v of risky) flags.append(el("li", geneName(v) + " · " + t("mean_" + v.clinical_significance), "bad"));
  if (g && !risky.length) flags.append(el("li", t("f_no_gene"), "good"));
  $("conclusion-extra").textContent = [unclear > 0 ? t("c_unclear", { n: unclear }) : "", risky.length ? t("c_subtype") : ""].filter(Boolean).join(" ");
}
$("sum-image").addEventListener("click", () => selectTab("mammogram"));
$("sum-gen").addEventListener("click", () => selectTab("genetics"));

// ---------- "how the AI works" steps, played as a short motion on each analysis ----------
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((r) => setTimeout(r, calm ? 0 : ms));
function step(n) {
  document.querySelectorAll("#how li").forEach((li, i) => {
    li.classList.toggle("on", i + 1 === n);
    li.classList.toggle("done", n > 0 && i + 1 < n);
  });
  $("image-stage").classList.toggle("scanning", n === 1 && !calm);
}

// Intro: a short guided demo over the open mammogram, on first load and on "How it works".
let introRun = 0;
async function intro() {
  const run = ++introRun;
  const svg = $("image-view");
  const size = state.previewSize;
  const live = () => run === introRun && !state.busy && !state.report;
  const ghosts = [];
  const ghost = (fx, fy, f, cls) => {
    if (!size || svg.hidden) return;
    const w = Math.min(size.width, size.height) * f;
    const g = svgNode("rect", { x: size.width * fx, y: size.height * fy, width: w, height: w, rx: w * 0.1, class: "ghost " + cls, "stroke-width": Math.max(4, size.width / 260) });
    svg.append(g);
    ghosts.push(g);
  };
  $("intro").hidden = false;
  for (const [n, action] of [[1, null], [2, () => { ghost(0.58, 0.4, 0.16, ""); ghost(0.55, 0.66, 0.13, ""); }], [3, () => { ghosts[1]?.classList.add("flag"); }], [4, null]]) {
    if (!live()) break;
    step(n === 4 ? 0 : n);
    action?.();
    $("intro-n").textContent = n === 4 ? "✓" : n;
    $("intro-title").textContent = t("i" + n);
    $("intro-text").textContent = " " + t("i" + n + "_p");
    $("intro").style.animation = "none";
    void $("intro").offsetWidth;
    $("intro").style.animation = "";
    await new Promise((r) => setTimeout(r, n === 4 ? 2600 : calm ? 1800 : 2200));
  }
  ghosts.forEach((g) => g.remove());
  if (run === introRun) {
    $("intro").hidden = true;
    if (!state.busy) step(0);
  }
}
$("replay").addEventListener("click", () => {
  if (state.report) {
    clearResult();
    render();
  }
  intro();
});

function render() {
  drawViewer();
  renderImaging();
  renderGenomics();
  renderSummary();
  $("download-html").disabled = !state.report;
}

// ---------- tabs ----------
function selectTab(name) {
  for (const tab of TABS) {
    const on = tab === name;
    $("tab-" + tab).setAttribute("aria-selected", on);
    $("tab-" + tab).tabIndex = on ? 0 : -1;
    $("panel-" + tab).hidden = !on;
  }
}
const TABS = ["report", "mammogram", "genetics"];
for (const tab of TABS) $("tab-" + tab).addEventListener("click", () => selectTab(tab));
document.querySelector(".tabs").addEventListener("keydown", (e) => {
  if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
  const now = TABS.findIndex((tab) => $("tab-" + tab).getAttribute("aria-selected") === "true");
  const rtl = document.documentElement.dir === "rtl";
  const next = TABS[(now + ((e.key === "ArrowRight") !== rtl ? 1 : TABS.length - 1)) % TABS.length];
  selectTab(next);
  $("tab-" + next).focus();
});

// ---------- server status ----------
function setState(id, textId, tone, text) {
  $(id).className = "state " + tone;
  $(textId).textContent = text;
}
function showHealth(h) {
  state.health = h;
  const m = { ready: "ok", loading: "wait", idle: "ok", failed: "bad", off: "bad" };
  const key = h.imaging_state || (h.imaging_ready ? "ready" : "off");
  setState("models-pill", "models-text", m[key], t("ai_" + key));
  $("models-pill").title = h.imaging_error || "";
  setState("catalog-pill", "catalog-text", h.catalog_ready ? "ok" : "bad", h.catalog_ready ? t("gen_ready") : t("gen_missing"));
  const limit = h.upload_limit_bytes;
  $("image-hint").textContent = state.uploadName || (limit && limit < 20_000_000 ? t("image_hint_limit", { mb: (limit / 1e6).toFixed(1) }) : t("image_hint"));
}
async function checkHealth() {
  try {
    const h = await (await request("/health")).json();
    showHealth(h);
    return h;
  } catch {
    setState("models-pill", "models-text", "bad", t("server_down"));
    return null;
  }
}
function readyText(h) {
  const notes = [];
  if (h.imaging_state === "off") notes.push(t("note_ai_off"));
  if (h.imaging_state === "failed") notes.push(t("note_ai_failed", { error: h.imaging_error || "" }));
  if (!h.catalog_ready) notes.push(t("note_no_catalog"));
  return notes.length ? t("ready_limits", { notes: notes.join("; ") }) : "";
}
async function startup() {
  const h = await checkHealth();
  if (!h) return error(t("err_server"));
  status(readyText(h));
  if (h.imaging_state === "loading") {
    const poll = setInterval(async () => {
      const next = await checkHealth();
      if (!next || next.imaging_state !== "loading") clearInterval(poll);
    }, 3000);
  }
}

// ---------- cases and files ----------
const CASE_ORDER = ["malignant_mass.jpg", "malignant_calc.jpg", "benign_mass.jpg"];
function fillCases() {
  const list = $("case-list");
  list.replaceChildren();
  const names = [...(state.samples.mammograms || [])].sort((a, b) => (CASE_ORDER.indexOf(a) + 99) % 99 - (CASE_ORDER.indexOf(b) + 99) % 99);
  for (const name of names) {
    const info = state.saved[name]?.case;
    const label = el("label", undefined, "case-item");
    const input = el("input");
    input.type = "radio";
    input.name = "case";
    input.value = "sample:" + name;
    label.append(
      input,
      el("span", info ? t("case_name", { id: info.patient }) : stem(name).replaceAll("_", " "), "case-name"),
      el("span", info ? t("case_meta_" + info.abnormality) : "", "case-meta"),
    );
    list.append(label);
  }
  for (const r of document.querySelectorAll('input[name="case"]')) r.checked = r.value === state.selected;
}
function fillVcf() {
  const choice = $("vcf-choice");
  const keep = choice.value;
  choice.replaceChildren();
  const group = document.createElement("optgroup");
  group.label = t("group_vcf");
  for (const name of (state.samples.vcf || []).filter((n) => n.endsWith(".vcf"))) {
    const info = state.profiles[name];
    const n = Number((name.match(/(\d+)\.vcf$/) || [])[1] || 0);
    const text = info ? t(info.group === "pathogenic" ? "s_vcf_risk" : "s_vcf_safe", { n, gene: info.gene }) : stem(name);
    group.append(new Option(text, "sample:" + name));
  }
  if (group.children.length) choice.append(group);
  choice.append(new Option(t("upload_vcf"), UPLOAD));
  const first = group.querySelector("option")?.value;
  choice.value = keep || first || UPLOAD;
}
async function loadSamples() {
  try {
    state.samples = await (await fetch("/api/samples")).json();
  } catch {}
  await Promise.all(
    (state.samples.results || []).map(async (name) => {
      try {
        state.saved[stem(name) + ".jpg"] = await (await fetch("/api/samples/results/" + encodeURIComponent(name))).json();
      } catch {}
    }),
  );
  if ((state.samples.vcf || []).includes("profiles.json")) {
    try {
      const p = await (await fetch("/api/samples/vcf/profiles.json")).json();
      for (const item of p.profiles || []) state.profiles[item.file] = item;
    } catch {}
  }
  fillCases();
  fillVcf();
}
function showPreview(href) {
  state.preview = href;
  state.previewSize = null;
  const img = new Image();
  img.onload = () => {
    if (state.preview !== href) return;
    state.previewSize = { width: img.naturalWidth, height: img.naturalHeight };
    drawViewer();
  };
  img.src = href;
}
function clearResult() {
  Object.assign(state, { imaging: null, provenance: null, genomic: null, report: null, sampleResult: null, explain: null });
  error(null);
}
function openCase(value) {
  state.selected = value;
  clearResult();
  state.caseInfo = null;
  state.preview = null;
  state.previewSize = null;
  if (value.startsWith("sample:")) {
    const name = value.slice(7);
    const info = state.saved[name]?.case || null;
    $("viewer-title").textContent = info ? t("case_name", { id: info.patient }) : stem(name);
    showPreview("/api/samples/mammograms/" + encodeURIComponent(name));
  } else {
    $("viewer-title").textContent = state.uploadName || t("upload_own");
    const f = $("image-upload").files[0];
    if (f) showPreview(URL.createObjectURL(f));
  }
  render();
}
$("case-list").addEventListener("change", (e) => openCase(e.target.value));
document.querySelector(".upload-item input").addEventListener("change", () => {
  openCase(UPLOAD);
  $("image-upload").click();
});
document.querySelector(".upload-item").addEventListener("click", (e) => {
  if (e.target.tagName !== "INPUT" && state.selected === UPLOAD) $("image-upload").click();
});
$("image-upload").addEventListener("change", () => {
  const f = $("image-upload").files[0];
  state.uploadName = f?.name || "";
  $("image-hint").textContent = state.uploadName || t("image_hint");
  $("viewer-title").textContent = state.uploadName || t("upload_own");
  clearResult();
  if (f) showPreview(URL.createObjectURL(f));
  render();
});
$("vcf-choice").addEventListener("change", () => {
  const upload = $("vcf-choice").value === UPLOAD;
  // Visible as a fallback where the browser blocks the automatic file dialog.
  $("vcf-upload").hidden = !upload;
  if (upload) $("vcf-upload").click();
});
for (const id of ["show-ai", "show-truth"]) $(id).addEventListener("change", drawViewer);

async function sampleFile(kind, name) {
  const blob = await (await request("/api/samples/" + kind + "/" + encodeURIComponent(name))).blob();
  // Set the type from the extension: the server's guess for .vcf differs between systems.
  const type = /\.png$/i.test(name) ? "image/png" : /\.jpe?g$/i.test(name) ? "image/jpeg" : "text/plain";
  return new File([blob], name, { type });
}

// ---------- analysis ----------
async function analyze() {
  const imageChoice = state.selected;
  const vcfChoice = $("vcf-choice").value;
  let image = null,
    genomic = null,
    provenance = null,
    saved = null;
  if (imageChoice === UPLOAD) {
    image = $("image-upload").files[0];
    if (!image) throw Error(t("err_pick", { what: t("what_mammogram") }));
  } else if (imageChoice) {
    const name = imageChoice.slice(7);
    saved = !$("live-samples").checked ? state.saved[name] : null;
    if (!saved) image = await sampleFile("mammograms", name);
  }
  if (vcfChoice === UPLOAD) {
    genomic = $("vcf-upload").files[0];
    if (!genomic) throw Error(t("err_pick", { what: t("what_vcf") }));
  } else if (vcfChoice) {
    const name = vcfChoice.slice(7);
    genomic = await sampleFile("vcf", name);
    provenance = await (await sampleFile("vcf", name.replace(/\.vcf$/, ".provenance.json"))).text();
  }
  state.genomicSample = vcfChoice.startsWith("sample:");
  if (!image && !saved) throw Error(t("err_need_image"));
  if (!genomic) throw Error(t("err_need_vcf"));
  if (image && !/\.(png|jpe?g)$/i.test(image.name)) throw Error(t("err_img_type"));
  if (genomic && !/\.(vcf|vcf\.gz)$/i.test(genomic.name)) throw Error(t("err_vcf_type"));
  const limit = state.health?.upload_limit_bytes || 20_000_000;
  const size = (image?.size || 0) + (genomic?.size || 0);
  if (size > limit) throw Error(t("err_big", { size: (size / 1e6).toFixed(1), mb: (limit / 1e6).toFixed(1) }));

  const keepPreview = state.preview;
  clearResult();
  render();
  introRun++;
  $("intro").hidden = true;
  document.querySelectorAll("#image-view .ghost").forEach((g) => g.remove());
  if (image || saved) step(1);
  const started = Date.now();
  let value = null;
  if (image || genomic) {
    const form = new FormData();
    if (image) {
      form.append("mammogram", image);
      form.append("input_kind", "research_image");
    }
    if (genomic) {
      form.append("file", genomic);
      if (provenance) form.append("provenance", provenance);
      form.append("file_format", "VCF");
      form.append("allow_unfiltered", $("keep-unfiltered").checked);
    }
    const h = image ? await checkHealth() : null;
    const firstLoad = h && h.imaging_state !== "ready";
    if (image) progress(t(firstLoad ? "p_loading" : "p_running"), t(firstLoad ? "p_loading_d" : "p_running_d"));
    else progress(t("p_vcf"), t("p_vcf_d"));
    value = await (await request("/api/analyze", { method: "POST", body: form })).json();
  }
  if (saved) {
    await wait(1400 - (Date.now() - started));
    state.imaging = saved.imaging;
    state.provenance = saved.imaging_provenance;
    state.genomic = value?.request?.genomics || null;
    state.report = await (
      await request("/api/report", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body()) })
    ).json();
    state.sampleResult = { date: saved.computed_on || "" };
    state.explain = saved.explain || null;
    state.preview = keepPreview;
  } else {
    state.imaging = value.request.imaging;
    state.provenance = value.request.imaging_provenance;
    state.genomic = value.request.genomics;
    state.report = value.report;
    state.explain = value.explain || null;
    state.preview = value.preview || keepPreview;
  }
  const name = imageChoice.startsWith("sample:") ? imageChoice.slice(7) : null;
  state.caseInfo = state.imaging && name ? state.saved[name]?.case || null : null;
  progress(null);
  if (state.imaging) {
    step(2);
    $("image-result").classList.remove("reveal");
    $("image-verdict").style.visibility = "hidden";
  }
  render();
  if (state.imaging) {
    await wait(300 + lesionList(state.report?.imaging).length * 90);
    step(3);
    $("image-verdict").style.visibility = "";
    $("image-result").classList.add("reveal");
    await wait(900);
    step(4);
  }
  // Keep the tab the user is on when it has a result; otherwise open the combined report.
  const onTab = TABS.find((tab) => $("tab-" + tab).getAttribute("aria-selected") === "true");
  const hasResult = { report: true, mammogram: Boolean(state.imaging), genetics: Boolean(state.genomic) };
  if (!hasResult[onTab]) selectTab("report");
  checkHealth();
  status(t("done"));
}
$("analyze").addEventListener("click", () => task(analyze));

$("download-html").addEventListener("click", () =>
  task(async () => {
    const response = await request("/api/report/download?format=html", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body()),
    });
    const url = URL.createObjectURL(await response.blob());
    const a = el("a");
    a.href = url;
    a.download = "ankh-report.html";
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status(t("downloaded"));
  }),
);

$("open-performance").addEventListener("click", () => $("performance").showModal());
$("performance").addEventListener("click", (e) => {
  if (e.target === $("performance")) $("performance").close();
});
$("lang").addEventListener("click", () => {
  LANG = LANG === "ar" ? "en" : "ar";
  const url = new URL(location.href);
  if (LANG === "ar") url.searchParams.set("lang", "ar");
  else url.searchParams.delete("lang");
  history.replaceState(null, "", url);
  applyLanguage();
  fillCases();
  fillVcf();
  if (state.selected) $("viewer-title").textContent = state.selected === UPLOAD ? state.uploadName || t("upload_own") : $("viewer-title").textContent;
  if (state.selected.startsWith("sample:")) {
    const info = state.saved[state.selected.slice(7)]?.case;
    if (info) $("viewer-title").textContent = t("case_name", { id: info.patient });
  }
  render();
  if (state.health) {
    showHealth(state.health);
    if (!state.report) status(readyText(state.health));
  }
});

applyLanguage();
render();
loadSamples().then(() => {
  const first = (state.samples.mammograms || []).includes("malignant_mass.jpg") ? "malignant_mass.jpg" : (state.samples.mammograms || [])[0];
  if (first) {
    openCase("sample:" + first);
    fillCases();
    setTimeout(intro, 600);
  }
});
startup();
