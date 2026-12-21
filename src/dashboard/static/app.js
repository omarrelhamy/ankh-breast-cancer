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
  if (text) reveal($("error"), "center");
}
// Bring a node into view when part of it is off screen (phone layout stacks the scan
// under the controls, so pressing Analyze would otherwise run out of sight).
function reveal(node, block = "start") {
  if (!node || node.closest("[hidden]")) return;
  const r = node.getBoundingClientRect();
  const bar = document.querySelector(".tabbar");
  const bottom = innerHeight - (bar && getComputedStyle(bar).display !== "none" ? bar.offsetHeight : 0);
  if (r.top >= 0 && r.bottom <= bottom) return;
  const smooth = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  node.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block });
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
    segmentation: state.segmentation || null,
    imaging: state.imaging,
    imaging_provenance: state.provenance,
    genomics: state.genomic,
  };
}

// ---------- progress (shown over the viewer) ----------
// One request does all the work, so the bar follows the expected wait (measured on the
// demo machine) and the named step follows the bar. It never reaches 100% until the
// answer is back.
let progressTimer = null;
function progress(title, detail, expected = 15) {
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
  const tick = () => {
    const s = (Date.now() - start) / 1000;
    const share = Math.min(0.95, s / expected);
    $("progress-fill").style.width = (share * 100).toFixed(1) + "%";
    $("progress-time").textContent = Math.round(s) + " s";
    progressStep(share < 0.5 ? 1 : share < 0.85 ? 2 : 3);
  };
  tick();
  progressTimer = setInterval(tick, 250);
  const opening = box.hidden;
  box.hidden = false;
  drawHero();
  if (opening) reveal($("image-stage"));
}
function progressStep(n) {
  for (let i = 1; i <= 3; i++) {
    $("ps-" + i).classList.toggle("on", i === n);
    $("ps-" + i).classList.toggle("done", i < n);
  }
  coverScan($("progress"));
  $("image-stage").classList.toggle("scanning", n === 1 && !calm);
}
// Keep the scan line above whatever card sits at the bottom of the viewer.
function coverScan(card) {
  const h = card && !card.hidden ? card.offsetHeight + 24 : 0;
  $("image-stage").style.setProperty("--cover-h", h + "px");
}
async function task(fn) {
  if (state.busy) return;
  state.busy = true;
  error(null);
  document.body.classList.add("busy");
  const controls = document.querySelectorAll(".hero-text button, .hero-text input, .hero-text select, #download-pdf, #download-html");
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
    drawHero();
    controls.forEach((e) => (e.disabled = false));
    $("download-pdf").disabled = $("download-html").disabled = !state.report;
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
function imageSize() {
  return state.report?.imaging?.original_output?.image || state.previewSize;
}
// Report viewer: the mammogram with the AI's numbered boxes (and the biopsy ring for samples).
function drawViewer() {
  drawHero();
  const svg = $("image-view");
  const image = state.report?.imaging || null;
  const size = imageSize();
  const href = state.preview;
  svg.replaceChildren();
  $("truth-layer").hidden = !(image && state.caseInfo);
  // Outline layer: reserved for segmentation masks. Usable only when a finding carries one.
  const outlines = (state.explain || []).some((x) => Array.isArray(x?.outline) && x.outline.length > 2);
  $("show-outline").disabled = !(image && outlines);
  // The "Reserved" badge stays only while no outline model answered.
  $("outline-layer").querySelector("small").hidden = Boolean(image && outlines);
  if (!size) return;
  // The scan column and frame take the mammogram's own shape (see .rgrid in style.css).
  document.querySelector(".rgrid").style.setProperty("--ar", (size.width / size.height).toFixed(4));
  svg.setAttribute("viewBox", `0 0 ${size.width} ${size.height}`);
  if (href) svg.append(svgNode("image", { href, width: size.width, height: size.height, preserveAspectRatio: "none" }));
  if (!image) return;
  const scale = Math.max(size.width, size.height / 2);
  const stroke = Math.max(3, scale / 220);
  const lesions = lesionList(image);
  const placed = []; // number tags already drawn, so close boxes (calcification clusters) get readable tags
  image.boxes.forEach((b, i) => {
    const x = state.explain?.[i];
    const label = spotState(lesions[i], x);
    const g = svgNode("g", { class: "finding " + label, "data-i": i });
    g.style.animationDelay = 120 + i * 90 + "ms";
    const boxLayer = svgNode("g", { class: "layer-box" });
    boxLayer.append(svgNode("rect", { x: b.x1, y: b.y1, width: b.x2 - b.x1, height: b.y2 - b.y1, rx: stroke * 2, "stroke-width": stroke, class: "box" }));
    g.append(boxLayer);
    if (Array.isArray(x?.outline) && x.outline.length > 2) {
      g.classList.add("has-outline");
      const d = x.outline.map(([px, py], k) => (k ? "L" : "M") + px + " " + py).join(" ") + " Z";
      const outlineLayer = svgNode("g", { class: "layer-outline" });
      outlineLayer.append(svgNode("path", { d, "stroke-width": stroke, class: "outline" }));
      g.append(outlineLayer);
    }
    const tag = scale * 0.045;
    const tx = Math.max(0, b.x1 - tag * 1.1);
    let ty = Math.max(0, b.y1 - tag * 0.1);
    // Stack a tag below any earlier tag it would cover.
    for (let k = 0; k < placed.length; k++) {
      const [px, py] = placed[k];
      if (Math.abs(px - tx) < tag * 1.05 && Math.abs(py - ty) < tag * 1.05) {
        ty = py + tag * 1.1;
        k = -1;
      }
    }
    placed.push([tx, ty]);
    g.append(svgNode("rect", { x: tx, y: ty, width: tag, height: tag, rx: tag * 0.3, class: "tag" }));
    const num = svgNode("text", { x: tx + tag / 2, y: ty + tag * 0.72, "font-size": tag * 0.62, "text-anchor": "middle", direction: "ltr" });
    num.textContent = String(i + 1);
    g.append(num);
    const tip = svgNode("title", {});
    tip.textContent = `${i + 1}: ${t("s_" + label)}`;
    g.append(tip);
    svg.append(g);
  });
  if (state.caseInfo?.lesion_box_xyxy) {
    // The biopsy-confirmed lesion: a dashed ring with a text label, so it never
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
    // Keep the label inside the picture when the lesion is near its edge (narrow scans).
    const half = t("layer_truth").length * scale * 0.035 * 0.3;
    const label = svgNode("text", {
      x: Math.min(Math.max((x1 + x2) / 2, half), size.width - half),
      y: y2 + pad + scale * 0.05,
      "font-size": scale * 0.035,
      "text-anchor": "middle",
      class: "truth-tag",
      "stroke-width": scale * 0.006,
    });
    label.textContent = t("layer_truth");
    g.append(ring, label);
    svg.append(g);
  }
  svg.classList.toggle("hide-ai", !$("show-ai").checked);
  svg.classList.toggle("hide-truth", !$("show-truth").checked);
  svg.classList.toggle("show-outline", outlines && $("show-outline").checked);
}

// Opening viewer: the chosen mammogram. For a sample case it also shows the saved result's
// flagged areas with leader lines and labels (the opening view is the only place with them).
function heroSpots() {
  if (state.busy || state.intro || !state.selected.startsWith("sample:") || $("live-samples").checked) return [];
  const saved = state.saved[state.selected.slice(7)];
  const lesions = saved?.imaging?.lesions || [];
  return lesions
    .map((l, i) => {
      const [x1, y1, x2, y2] = l.bbox_xyxy;
      return { b: { x1, y1, x2, y2 }, i, l, st: spotState(l, saved.explain?.[i]) };
    })
    .filter((s) => s.st !== "clear")
    .sort((a, c) => c.l.malignancy_probability - a.l.malignancy_probability)
    .slice(0, 2);
}
function drawHero() {
  const svg = $("hero-view");
  const stage = $("image-stage");
  const size = state.previewSize;
  const href = state.preview;
  svg.replaceChildren();
  stage.querySelectorAll(".fl, svg.leaders").forEach((n) => n.remove());
  const show = Boolean(size && href);
  svg.toggleAttribute("hidden", !show);
  $("image-empty").hidden = show;
  const spots = show ? heroSpots() : [];
  $("hero-tag").hidden = !spots.length;
  if (!show) return;
  // Fill the 4:5 frame: a tall mammogram is cropped top and bottom, centred on the
  // flagged areas (or the middle). A wide one is shown whole.
  const cw = stage.clientWidth || 4, ch = stage.clientHeight || 5;
  let vb = [0, 0, size.width, size.height];
  if (size.width / size.height < cw / ch) {
    const h = (size.width * ch) / cw;
    const cy = spots.length ? spots.reduce((a, p) => a + (p.b.y1 + p.b.y2) / 2, 0) / spots.length : size.height / 2;
    vb = [0, Math.min(size.height - h, Math.max(0, cy - h / 2)), size.width, h];
  }
  svg.setAttribute("viewBox", vb.join(" "));
  svg.append(svgNode("image", { href, width: size.width, height: size.height, preserveAspectRatio: "none" }));
  if (!spots.length) return;
  // Pixel geometry of the visible part of the image inside the frame.
  const k = Math.min(cw / vb[2], ch / vb[3]);
  const ox = (cw - vb[2] * k) / 2 - vb[0] * k, oy = (ch - vb[3] * k) / 2 - vb[1] * k;
  const lead = svgNode("svg", { class: "leaders", viewBox: `0 0 ${cw} ${ch}`, width: cw, height: ch });
  const stroke = Math.max(3, size.width / 260);
  let lastY = -99;
  spots
    .sort((a, c) => a.b.y1 - c.b.y1)
    .forEach(({ b, i, l, st }) => {
      svg.append(svgNode("rect", { x: b.x1, y: b.y1, width: b.x2 - b.x1, height: b.y2 - b.y1, rx: stroke * 2, "stroke-width": stroke, class: "hero-box " + st }));
      // Label beside the box, on the side with more room; the leader runs from the box corner.
      const right = ox + ((b.x1 + b.x2) / 2) * k < cw / 2;
      const px = ox + (right ? b.x2 : b.x1) * k, py = oy + b.y1 * k;
      const ly = Math.max(lastY + 40, Math.min(ch - 60, Math.max(28, py - 30)));
      lastY = ly;
      const lx = right ? Math.min(cw - 150, px + 48) : Math.max(150, px - 48);
      lead.append(svgNode("path", { d: `M${px} ${py} L${(px + lx) / 2} ${ly} H${lx}`, class: "leader" }));
      lead.append(svgNode("circle", { cx: px, cy: py, r: 3, class: "leader-dot" }));
      const tag = el("span", undefined, "fl " + st);
      tag.dir = document.documentElement.dir;
      if (right) tag.style.left = lx + "px";
      else tag.style.right = cw - lx + "px";
      tag.style.top = ly - 14 + "px";
      tag.innerHTML = `<svg class="icon" aria-hidden="true"><use href="${SHAPE[st] || "#i-tri"}"/></svg>`;
      tag.append(t("area", { n: i + 1, score: whole(l.malignancy_probability) }));
      stage.append(tag);
    });
  stage.append(lead);
}
const SHAPE = { likely: "#i-tri", flagged: "#i-tri", unsure: "#i-dia", clear: "#i-ring" };
new ResizeObserver(() => drawHero()).observe($("image-stage"));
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
  const tone = { likely: "bad", flagged: "bad", unsure: "warn", clear: "clear", none: "clear" }[verdict];
  state.imageTone = tone;
  const look = { bad: "likely", warn: "unsure", clear: "clear" }[tone];
  $("image-verdict").className = "vhead " + look;
  $("view-report").dataset.state = look;
  $("verdict-use").setAttribute("href", SHAPE[look]);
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
    li.prepend(el("span", String(i + 1), "n"));
    head.append(el("span", t("s_" + st), "label"), el("span", [kind, sizeWord(x, size)].filter(Boolean).join(" · "), "meta"));
    const score = el("span", String(Math.round(l.malignancy_probability * 100)), "sc");
    score.append(el("small", "/100"));
    score.title = t("k_cancer");
    const main = el("div", undefined, "fbody");
    main.append(head, splitBar(x, l, line), el("p", reason(st, l, x, whole(line)), "why"));
    li.append(main, score);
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
  const total = Math.max(1, variants.length);
  $("gbar-risk").style.flexGrow = pathogenic / total;
  $("gbar-unk").style.flexGrow = other / total;
  $("gbar-ok").style.flexGrow = benign / total;
  const genes = [...new Set(variants.filter((v) => RISKY.includes(v.clinical_significance)).map(geneName))];
  let tone = "neutral",
    word = t("g_w_unknown"),
    text;
  if (!variants.length) text = g.counts.input > 0 ? t("g_v_none_kept", { n: g.counts.input }) : t("g_v_empty");
  else if (pathogenic) [tone, word, text] = ["bad", t("g_w_risk"), t("g_v_bad", { n: pathogenic, genes: genes.join(", ") })];
  else if (benign && !other) [tone, word, text] = ["clear", t("g_w_ok"), t("g_v_ok", { n: benign })];
  else [word, text] = [t(benign ? "g_w_ok" : "g_w_unknown"), t("g_v_unknown", { n: other })];
  $("genome-verdict").className = "gverdict " + tone;
  $("genome-word").textContent = word;
  $("genome-text").textContent = text;
  state.genomeTone = tone;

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
    // ClinVar lists conditions as "a|b|not provided": show them as a plain list.
    const conditions = String(v.condition || "").split("|").map((x) => readable(x).trim()).filter((x) => x && !/^(not provided|not specified|unavailable)$/i.test(x));
    if (conditions.length) c.append(el("span", conditions.join("; "), "sub"));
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
  const imageTone = image ? state.imageTone : null;
  // Rule-based reading of both results together. It never merges them into one score.
  const variants = g?.variants || [];
  const risky = variants.filter((v) => RISKY.includes(v.clinical_significance));
  const genes = [...new Set(risky.map(geneName))].join(", ");
  const unclear = variants.length - risky.length - variants.filter((v) => SAFE.includes(v.clinical_significance)).length;
  let key;
  if (!imageTone) key = "c_no_image";
  else if (!g) key = "c_no_vcf";
  else key = { bad: "c_flag", warn: "c_unsure", clear: "c_clear" }[imageTone] + (risky.length ? "_risk" : "_norisk");
  $("conclusion-text").textContent = t(key, { genes });
  $("stat-spots").textContent = image ? lesionList(image).filter((l) => l.label === "malignant").length : "–";
  $("stat-risk").textContent = g ? risky.length : "–";
  $("next-h").textContent = t(!imageTone ? "next_none" : imageTone === "bad" ? "next_bad" : imageTone === "warn" ? "next_warn" : risky.length ? "next_clear_risk" : "next_clear");
  const flags = $("flag-list");
  flags.replaceChildren();
  const spots = image ? lesionList(image).filter((l) => l.label === "malignant").length : 0;
  // The mammogram line takes the verdict's shape: triangle (likely), diamond (unsure), ring (clear).
  if (image) flags.append(el("li", t("f_spots", { n: spots }), "row " + (spots ? (imageTone === "warn" ? "warn" : "bad") : "clear")));
  for (const v of risky) flags.append(el("li", geneName(v) + " · " + t("mean_" + v.clinical_significance), "row bad"));
  if (g && !risky.length) flags.append(el("li", t("f_no_gene"), "row clear"));
  $("conclusion-extra").textContent = [unclear > 0 ? t("c_unclear", { n: unclear }) : "", risky.length ? t("c_subtype") : ""].filter(Boolean).join(" ");
}
$("sum-image").addEventListener("click", () => $("panel-mammogram").scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" }));
$("sum-gen").addEventListener("click", () => $("panel-genetics").scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" }));
// ---------- motion ----------
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((r) => setTimeout(r, calm ? 0 : ms));

// Guided demo: a short walk-through over the open mammogram. It runs only when the
// user presses "Watch a Guided Demo", never on its own.
let introRun = 0;
function introBox() {
  let box = $("intro");
  if (box) return box;
  box = el("div", undefined, "intro");
  box.id = "intro";
  box.hidden = true;
  box.setAttribute("role", "status");
  box.setAttribute("aria-live", "polite");
  const n = el("span", "", "intro-n");
  n.id = "intro-n";
  const words = el("span");
  const title = el("strong");
  title.id = "intro-title";
  const text = el("span");
  text.id = "intro-text";
  words.append(title, text);
  box.append(n, words);
  $("image-stage").append(box);
  return box;
}
async function intro() {
  const run = ++introRun;
  const box = introBox();
  const svg = $("hero-view");
  const live = () => run === introRun && !state.busy;
  const ghosts = [];
  const ghost = (fx, fy, f) => {
    const size = state.previewSize;
    if (!size || svg.hidden) return;
    const w = Math.min(size.width, size.height) * f;
    const g = svgNode("rect", { x: size.width * fx, y: size.height * fy, width: w, height: w, rx: w * 0.1, class: "ghost", "stroke-width": Math.max(4, size.width / 260) });
    svg.append(g);
    ghosts.push(g);
  };
  box.hidden = false;
  state.intro = true;
  drawHero();
  const scenes = [
    [1, () => { coverScan(box); $("image-stage").classList.toggle("scanning", !calm); }],
    [2, () => { $("image-stage").classList.remove("scanning"); ghost(0.58, 0.4, 0.16); ghost(0.55, 0.66, 0.13); }],
    [3, () => ghosts[1]?.classList.add("flag")],
    [4, null],
  ];
  for (const [n, action] of scenes) {
    if (!live()) break;
    action?.();
    $("intro-n").textContent = n === 4 ? "✓" : n;
    $("intro-title").textContent = t("i" + n);
    $("intro-text").textContent = " " + t("i" + n + "_p");
    box.style.animation = "none";
    void box.offsetWidth;
    box.style.animation = "";
    await new Promise((r) => setTimeout(r, n === 4 ? 2600 : 2200));
  }
  ghosts.forEach((g) => g.remove());
  if (run === introRun) {
    state.intro = false;
    drawHero();
    box.hidden = true;
    if (!state.busy) $("image-stage").classList.remove("scanning");
  }
}
function stopIntro() {
  introRun++;
  state.intro = false;
  if ($("intro")) $("intro").hidden = true;
  document.querySelectorAll("#hero-view .ghost").forEach((g) => g.remove());
}
$("replay").addEventListener("click", () => {
  showView("analyze", true, true);
  // The walk-through needs a picture: fall back to the first sample case.
  if (!state.previewSize) {
    const first = document.querySelector(".case-item input");
    if (first) {
      openCase(first.value);
      fillCases();
    }
  }
  intro();
});

function render() {
  drawViewer();
  renderImaging();
  renderGenomics();
  renderSummary();
  $("download-pdf").disabled = $("download-html").disabled = !state.report;
}

// ---------- sections: Analyze, How to Use, About, Model Performance ----------
const VIEWS = ["analyze", "report", "how", "about", "performance", "vcf"];
// Each screen change is a history entry, so the browser's Back and Forward arrows move
// between screens and land where the visitor was on that screen.
let currentView = null;
if ("scrollRestoration" in history) history.scrollRestoration = "manual";
function showView(name, focus, push = false, scrollY = 0) {
  if (!VIEWS.includes(name)) name = "analyze";
  const leftAt = window.scrollY; // read before hiding the old screen shrinks the page
  for (const v of VIEWS) $("view-" + v).hidden = v !== name;
  if (name === "vcf") fillVcfPeek();
  for (const link of document.querySelectorAll(".nav-item, .tab-item")) {
    if (link.dataset.view === name) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  const hash = name === "analyze" ? location.pathname + location.search : location.pathname + location.search + "#" + name;
  if (push && name !== currentView) {
    history.replaceState({ view: currentView || "analyze", y: leftAt }, "");
    history.pushState({ view: name, y: 0 }, "", hash);
  } else {
    history.replaceState({ view: name, y: scrollY }, "", hash);
  }
  currentView = name;
  if (focus) $("view-" + name).querySelector("h1")?.focus({ preventScroll: true });
  window.scrollTo(0, scrollY);
}
for (const link of document.querySelectorAll("a[data-view]")) {
  link.addEventListener("click", (e) => {
    e.preventDefault();
    showView(link.dataset.view || "analyze", true, true);
  });
}
addEventListener("popstate", (e) => showView(e.state?.view || location.hash.slice(1), false, false, e.state?.y || 0));
// A typed or linked #hash (no saved state) still opens its screen.
addEventListener("hashchange", () => {
  const name = location.hash.slice(1) || "analyze";
  if (name !== currentView) showView(name);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && (!$("view-performance").hidden || !$("view-vcf").hidden)) showView("analyze", true, true);
});

// Model performance chart: real Phase 5 test numbers (676 mammograms), drawn as bars.
function drawChart() {
  const svg = $("perf-chart");
  const desc = $("perf-chart-desc");
  svg.replaceChildren(desc);
  const rows = [
    { key: "ch_recall", value: 0.734, text: "207 / 282" },
    { key: "ch_false", value: 1 - 0.571, text: "≈ 4 / 10", bad: true },
    { key: "ch_f1", value: 0.629, ci: [0.585, 0.669] },
    { key: "ch_auc", value: 0.73, ci: [0.69, 0.769] },
  ];
  const W = 640, left = 170, right = 130, rowH = 44, barH = 14;
  const track = W - left - right;
  svg.setAttribute("viewBox", `0 0 ${W} ${rows.length * rowH + 8}`);
  svg.setAttribute("direction", "ltr");
  rows.forEach((r, i) => {
    const y = i * rowH + 14;
    const label = svgNode("text", { x: 0, y: y + barH - 2 });
    label.textContent = t(r.key);
    svg.append(label);
    svg.append(svgNode("rect", { x: left, y, width: track, height: barH, rx: barH / 2, class: "track" }));
    svg.append(svgNode("rect", { x: left, y, width: track * r.value, height: barH, rx: barH / 2, class: r.bad ? "bar-bad" : "bar-good" }));
    if (r.ci) {
      const [a, b] = r.ci.map((v) => left + track * v);
      svg.append(svgNode("path", { d: `M${a} ${y - 4}V${y + barH + 4}M${a} ${y + barH / 2}H${b}M${b} ${y - 4}V${y + barH + 4}`, class: "ci" }));
    }
    const value = svgNode("text", { x: left + track + 12, y: y + barH - 2, class: "value" });
    value.textContent = r.ci ? r.value.toFixed(3) : Math.round(r.value * 100) + "%";
    svg.append(value);
    if (r.text) {
      const sub = svgNode("text", { x: left + track + 56, y: y + barH - 2, class: "muted" });
      sub.textContent = r.text;
      svg.append(sub);
    }
  });
}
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
const CASE_ORDER = ["malignant_mass.jpg", "malignant_mass_2.jpg", "malignant_calc.jpg", "benign_mass.jpg"];
// Sample pairing: a cancer case opens with a sample VCF that has a pathogenic change, the
// benign case with a harmless one. The files still come from different people.
function pairVcf(name) {
  const cancer = state.saved[name]?.case?.pathology === "malignant";
  const want = cancer ? "pathogenic" : "benign";
  const file = Object.values(state.profiles).find((p) => p.group === want)?.file;
  if (file && [...$("vcf-choice").options].some((o) => o.value === "sample:" + file)) {
    $("vcf-choice").value = "sample:" + file;
    helixFlag();
  }
}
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
    input.className = "sr-only";
    const thumb = el("img", undefined, "th");
    thumb.src = "/api/samples/mammograms/" + encodeURIComponent(name);
    thumb.alt = "";
    thumb.loading = "lazy";
    const main = el("span", undefined, "case-text");
    main.append(
      el("span", info ? t("case_name", { id: info.patient }) : stem(name).replaceAll("_", " "), "case-name"),
      el("span", info ? t("case_meta_" + info.abnormality) : "", "case-meta"),
    );
    label.append(input, thumb, main);
    list.append(label);
  }
  for (const r of document.querySelectorAll('input[name="case"]')) r.checked = r.value === state.selected;
}
// The genetic-file side of the opening view: a drawn helix whose marked rung shows the
// chosen file's DNA change, with a caption built only from that file's real ClinVar data.
const HELIX = (() => {
  const cx = 80, amp = 34, top = 16, bottom = 204, turns = 1.5, rungs = 12, steps = 180;
  const at = (k) => {
    const u = k / steps, t = u * turns * 2 * Math.PI, y = top + u * (bottom - top);
    return { y, s: Math.sin(t), c: Math.cos(t) };
  };
  const front = { a: "", b: "" }, back = { a: "", b: "" };
  for (let k = 0; k < steps; k++) {
    const p = at(k), q = at(k + 1), aFront = (p.c + q.c) / 2 >= 0;
    const seg = (sign) => `M${(cx + sign * amp * p.s).toFixed(2)} ${p.y.toFixed(2)}L${(cx + sign * amp * q.s).toFixed(2)} ${q.y.toFixed(2)}`;
    (aFront ? front : back).a += seg(1);
    (aFront ? back : front).b += seg(-1);
  }
  const bars = [];
  for (let i = 0; i < rungs; i++) {
    const p = at(Math.round(((i + 0.5) / rungs) * steps));
    bars.push({ x1: cx + amp * p.s, x2: cx - amp * p.s, y: p.y });
  }
  return { back: back.a + back.b, front: front.a + front.b, bars, mark: 8 };
})();
function drawHelix(state) {
  const svg = $("helix-art");
  const line = (r, cls) => `<line class="${cls}" x1="${r.x1.toFixed(2)}" y1="${r.y.toFixed(2)}" x2="${r.x2.toFixed(2)}" y2="${r.y.toFixed(2)}" />`;
  const m = HELIX.bars[HELIX.mark];
  const marked = state === "risk" || state === "ok";
  svg.innerHTML =
    `<defs><filter id="hx-glow" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="3.2" /></filter></defs>` +
    `<path class="hx-back" d="${HELIX.back}" />` +
    HELIX.bars.map((r, i) => (marked && i === HELIX.mark ? "" : line(r, "hx-rung"))).join("") +
    `<path class="hx-front" d="${HELIX.front}" />` +
    (marked
      ? `<g class="hx-mark">${state === "risk" ? line(m, "hx-halo") : ""}${line(m, "hx-hit")}` +
        `<circle cx="${m.x1.toFixed(2)}" cy="${m.y.toFixed(2)}" r="3.2" /><circle cx="${m.x2.toFixed(2)}" cy="${m.y.toFixed(2)}" r="3.2" /></g>`
      : "");
}
function helixFlag() {
  const choice = $("vcf-choice").value;
  const info = choice.startsWith("sample:") ? state.profiles[choice.slice(7)] : null;
  const upload = choice === UPLOAD ? $("vcf-upload").files[0] : null;
  const risk = info && info.group === "pathogenic";
  const mode = info ? (risk ? "risk" : "ok") : upload ? "upload" : "none";
  $("helix-card").dataset.state = mode;
  drawHelix(mode);
  $("hx-gene").textContent = info ? info.gene : upload ? upload.name : t("hx_none");
  $("hx-verdict").hidden = !info;
  $("helix-use").setAttribute("href", risk ? "#i-tri" : "#i-ring");
  $("helix-text").textContent = info ? t(risk ? "helix_risk" : "helix_ok") : "";
  $("hx-src").textContent = info
    ? t("hx_src", { id: info.clinvar_variation_id, sig: String(info.clinvar_significance || "").replace(/_/g, " ") })
    : t(upload ? "hx_upload_sub" : "hx_none_sub");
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
  helixFlag();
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
  Object.assign(state, { imaging: null, provenance: null, genomic: null, report: null, sampleResult: null, explain: null, segmentation: null });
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
    pairVcf(name);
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
  helixFlag();
  if ($("vcf-choice").value === UPLOAD) $("vcf-upload").click();
});
$("vcf-upload").addEventListener("change", () => {
  const f = $("vcf-upload").files[0];
  const opt = [...$("vcf-choice").options].find((o) => o.value === UPLOAD);
  if (opt) opt.textContent = f ? f.name : t("upload_vcf");
  helixFlag();
});
$("live-samples").addEventListener("change", drawHero);
$("sample-go").addEventListener("click", () => {
  if (!state.selected.startsWith("sample:")) {
    const first = document.querySelector('.case-item input');
    if (first) openCase(first.value);
    fillCases();
  }
  task(analyze);
});
for (const id of ["show-ai", "show-truth", "show-outline"]) $(id).addEventListener("change", drawViewer);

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
  stopIntro();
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
    if (image) progress(t(firstLoad ? "p_loading" : "p_running"), t(firstLoad ? "p_loading_d" : "p_running_d"), firstLoad ? 45 : 15);
    else progress(t("p_saved"), t("p_saved_d"), 2);
    value = await (await request("/api/analyze", { method: "POST", body: form })).json();
  }
  if (saved) {
    await wait(1600 - (Date.now() - started));
    state.imaging = saved.imaging;
    state.provenance = saved.imaging_provenance;
    state.segmentation = saved.segmentation || null; // outlines saved with the sample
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
    state.segmentation = value.request.segmentation || null;
    state.genomic = value.request.genomics;
    state.report = value.report;
    state.explain = value.explain || null;
    state.preview = value.preview || keepPreview;
  }
  const name = imageChoice.startsWith("sample:") ? imageChoice.slice(7) : null;
  state.caseInfo = state.imaging && name ? state.saved[name]?.case || null : null;
  // Finish the bar, then let the result settle in (one motion moment).
  if (!$("progress").hidden) {
    clearInterval(progressTimer);
    progressStep(4);
    $("progress-fill").style.width = "100%";
    await wait(350);
  }
  progress(null);
  render();
  showView("report", true, true);
  checkHealth();
  status(t("done"));
}
$("analyze").addEventListener("click", () => task(analyze));

// ---------- downloadable report ----------
// The file opens with the same plain-language page the visitor sees on Report, in their
// language, plus the scan with the AI's numbered boxes. The server checks and escapes it all.
const LOOK = { likely: "likely", flagged: "likely", unsure: "unsure", clear: "clear", none: "clear" };
const BOX = { likely: "#ff5468", unsure: "#f5b83d", clear: "#f2eee4" };
function textOf(node) {
  return (node?.textContent || "").replace(/\s+/g, " ").trim();
}
async function reportFigure() {
  const size = imageSize();
  if (!state.preview || !size) return null;
  const img = new Image();
  img.src = state.preview;
  try {
    await img.decode();
  } catch {
    return null;
  }
  const scale = Math.min(1, 1100 / Math.max(size.width, size.height));
  const canvas = el("canvas");
  canvas.width = Math.round(size.width * scale);
  canvas.height = Math.round(size.height * scale);
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  const rows = [...document.querySelectorAll("#finding-list .finding-row[data-i]")];
  const line = Math.max(2, Math.round(canvas.width / 260));
  const placed = []; // number badges already drawn: close boxes get stacked badges, not one blob
  lesionList(state.report?.imaging).forEach((l, i) => {
    const b = l.bbox_xyxy;
    if (!b) return;
    const st = [...(rows[i]?.classList || [])].find((c) => LOOK[c]) || "clear";
    const color = BOX[LOOK[st]];
    const [x1, y1, x2, y2] = b.map((v) => v * scale);
    ctx.lineWidth = line;
    ctx.strokeStyle = color;
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
    const r = line * 6;
    const cx = Math.min(canvas.width - r, Math.max(r, x1));
    let cy = Math.min(canvas.height - r, Math.max(r, y1));
    for (let k = 0; k < placed.length; k++) {
      const [px, py] = placed[k];
      if (Math.abs(px - cx) < r * 2.1 && Math.abs(py - cy) < r * 2.1) {
        cy = py + r * 2.2;
        k = -1;
      }
    }
    placed.push([cx, cy]);
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, 2 * Math.PI);
    ctx.fill();
    ctx.fillStyle = color === BOX.clear || color === BOX.unsure ? "#0b0f1a" : "#ffffff";
    ctx.font = `600 ${Math.round(r * 1.1)}px sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(String(i + 1), cx, cy + 1);
  });
  for (const q of [0.86, 0.7, 0.5]) {
    const url = canvas.toDataURL("image/jpeg", q);
    if (url.length < 1_400_000) return url;
  }
  return null;
}
async function reportView() {
  const look = $("view-report").dataset.state || "clear";
  const findings = [...document.querySelectorAll("#finding-list .finding-row[data-i]")].map((li) => ({
    n: textOf(li.querySelector(".n")),
    look: LOOK[[...li.classList].find((c) => LOOK[c])] || "clear",
    label: textOf(li.querySelector(".label")),
    meta: textOf(li.querySelector(".meta")),
    score: String(Math.round((lesionList(state.report?.imaging)[+li.dataset.i]?.malignancy_probability || 0) * 100)),
    why: textOf(li.querySelector(".why")),
  }));
  const view = {
    lang: LANG === "ar" ? "ar" : "en",
    labels: {
      kicker: t("rp_kicker"), title: t("report_kick"), scan: [textOf($("viewer-title")), textOf($("image-kind"))].filter(Boolean).join(" · "),
      findings: t("rp_findings"), score: t("k_cancer"), genes: t("genes_w"), risk: t("g_risk"), unknown: t("g_unknown"),
      ok: t("g_safe"), next: t("next_k"), tech: t("rp_tech"), tech_note: t("rp_tech_note"), made: t("rp_made"),
      notdx: t("chip_notdx"), disclaimer: t("disclaimer"), truth: t("known_title") + ":",
    },
    case: textOf($("viewer-title")),
    verdict: { look, word: textOf($("assessment-word")), text: textOf($("assessment-text")) },
    truth: $("truth-box").hidden ? "" : [textOf($("truth-text")), textOf($("truth-outcome"))].filter(Boolean).join(" · "),
    findings,
    next: { head: textOf($("next-h")), text: [textOf($("conclusion-text")), textOf($("conclusion-extra"))].filter(Boolean).join(" ") },
  };
  if (state.genomic && !$("genome-result").hidden) {
    view.genes = {
      word: textOf($("genome-word")), text: textOf($("genome-text")),
      risk: textOf($("pathogenic-count")), unknown: textOf($("uncertain-count")), ok: textOf($("benign-count")),
    };
  }
  const figure = await reportFigure();
  if (figure) view.figure = figure;
  return view;
}
// The report as a PDF file (default) or as one self-contained HTML page; same content.
function downloadReport(format) {
  return task(async () => {
    const response = await request("/api/report/download?format=" + format, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...body(), view: await reportView() }),
    });
    const url = URL.createObjectURL(await response.blob());
    const a = el("a");
    a.href = url;
    a.download = "ankh-report." + format;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status(t("downloaded"));
  });
}
$("download-pdf").addEventListener("click", () => downloadReport("pdf"));
$("download-html").addEventListener("click", () => downloadReport("html"));

$("lang").addEventListener("click", () => {
  LANG = LANG === "ar" ? "en" : "ar";
  const url = new URL(location.href);
  if (LANG === "ar") url.searchParams.set("lang", "ar");
  else url.searchParams.delete("lang");
  history.replaceState(history.state, "", url);
  applyLanguage();
  fillCases();
  fillVcf();
  if (state.selected) $("viewer-title").textContent = state.selected === UPLOAD ? state.uploadName || t("upload_own") : $("viewer-title").textContent;
  if (state.selected.startsWith("sample:")) {
    const info = state.saved[state.selected.slice(7)]?.case;
    if (info) $("viewer-title").textContent = t("case_name", { id: info.patient });
  }
  render();
  drawChart();
  helixFlag();
  fillVcfPeek();
  if (state.health) {
    showHealth(state.health);
    if (!state.report) status(readyText(state.health));
  }
});

// Light or dark: follows the system until the user switches; the choice lives in the URL
// (like the language), so nothing is stored in the browser.
let THEME = new URLSearchParams(location.search).get("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
function applyTheme() {
  document.documentElement.dataset.theme = THEME;
  $("theme-use").setAttribute("href", THEME === "dark" ? "#i-sun" : "#i-moon");
}
$("theme").addEventListener("click", () => {
  THEME = THEME === "dark" ? "light" : "dark";
  const url = new URL(location.href);
  url.searchParams.set("theme", THEME);
  history.replaceState(history.state, "", url);
  applyTheme();
});
applyTheme();
applyLanguage();
render();
drawChart();
showView(location.hash.slice(1));
const samplesReady = loadSamples();
samplesReady.then(() => {
  const first = (state.samples.mammograms || []).includes("malignant_mass.jpg") ? "malignant_mass.jpg" : (state.samples.mammograms || [])[0];
  if (first) {
    openCase("sample:" + first);
    fillCases();
  }
});
startup();
// ---------- "What a VCF looks like": the chosen sample file (or a built-in example) as a table ----------
async function fillVcfPeek() {
  const choice = $("vcf-choice").value;
  const samples = (state.samples.vcf || []).filter((n) => n.endsWith(".vcf"));
  const name = choice.startsWith("sample:") ? choice.slice(7) : samples[0];
  const url = name ? "/api/samples/vcf/" + encodeURIComponent(name) : "/static/example.vcf";
  let text = "";
  try {
    text = await (await request(url)).text();
  } catch {
    return;
  }
  const rows = text
    .split("\n")
    .filter((line) => line && !line.startsWith("#"))
    .slice(0, 5)
    .map((line) => line.split("\t"));
  for (const peek of document.querySelectorAll("[data-vcf-peek]")) {
    const body = peek.querySelector("tbody");
    body.replaceChildren();
    for (const f of rows) {
      const tr = el("tr");
      // CHROM POS ID REF ALT FILTER, then the genotype from the first sample column.
      for (const value of [f[0], f[1], f[2], f[3], f[4], f[6], (f[9] || "").split(":")[0]]) tr.append(el("td", value ?? ""));
      body.append(tr);
    }
    peek.querySelector(".vcf-file").textContent = t(name ? "vcf_file_sample" : "vcf_file_example", { name: name || "example.vcf" });
    const link = peek.querySelector(".vcf-download");
    link.href = name ? url + "?download=1" : "/api/example-vcf";
    link.setAttribute("download", name || "example.vcf");
  }
}
samplesReady.then(fillVcfPeek);
$("vcf-choice").addEventListener("change", fillVcfPeek);
