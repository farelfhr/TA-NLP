const byId = (id) => document.getElementById(id);
const source = byId("source");
const catalogue = byId("catalogue");
const articleSearch = byId("article-search");
const articlePicker = byId("article-picker");
const subject = byId("subject");
const article = byId("article");
const form = byId("source-form");
const buildButton = byId("build");
const status = byId("source-status");
const year = byId("year");
const clearYear = byId("clear-year");
const stage = byId("graph-stage");
const canvas = byId("links");
const branches = byId("branches");
const subjectNode = byId("subject-node");
const evidence = byId("evidence");
const history = byId("fact-list");
const diagram = byId("diagram");
const empty = byId("graph-empty");

const temporalKinds = {
  validity: "Masa berlaku",
  observation: "Pengamatan",
  event: "Kejadian",
};
const extractorNames = {
  rule_extraction: "Aturan",
  minilm_extraction: "MiniLM",
  ner_minilm_extraction: "NER + MiniLM",
};

let presets = new Map();
let articleIndex = [];
let pickedArticle = null;
let selectionRequest = 0;
let graph = null;
let labels = new Map();
let selected = null;

function element(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function setStatus(message, isError = false) {
  status.textContent = message;
  status.dataset.error = String(isError);
}

async function jsonRequest(path, options) {
  const response = await fetch(path, options);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "Permintaan gagal.");
  return payload;
}

function period(edge) {
  const { start, end, raw_text: raw } = edge.valid_time;
  if (!start || !end) return raw;
  return start === end ? start : `${start} – ${end}`;
}

function visibleEdges() {
  if (!graph) return [];
  if (!year.value) return graph.edges;
  const chosen = Number(year.value);
  return graph.edges.filter((edge) => {
    const bounds = graph.reported_years[edge.id];
    return bounds && bounds[0] <= chosen && chosen <= bounds[1];
  });
}

function drawLinks() {
  const box = stage.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(box.width * ratio);
  canvas.height = Math.round(box.height * ratio);
  const context = canvas.getContext("2d");
  if (!context || diagram.hidden) return;
  context.scale(ratio, ratio);

  const start = subjectNode.getBoundingClientRect();
  const x1 = start.right - box.left;
  const y1 = start.top + start.height / 2 - box.top;
  for (const button of branches.children) {
    const target = button.querySelector(".object-node").getBoundingClientRect();
    const x2 = target.left - box.left;
    const y2 = target.top + target.height / 2 - box.top;
    const bend = x1 + (x2 - x1) * 0.46;
    context.strokeStyle = button.dataset.edge === selected ? "#3567d4" : "#8ca9d5";
    context.lineWidth = button.dataset.edge === selected ? 2.4 : 1.6;
    context.beginPath();
    context.moveTo(x1, y1);
    context.bezierCurveTo(bend, y1, bend, y2, x2 - 1, y2);
    context.moveTo(x2 - 7, y2 - 4);
    context.lineTo(x2 - 1, y2);
    context.lineTo(x2 - 7, y2 + 4);
    context.stroke();
  }
}

function renderEvidence(edge) {
  evidence.replaceChildren();
  if (!edge) {
    evidence.append(element("p", "Pilih relasi untuk membaca kutipannya.", "subtle"));
    return;
  }
  evidence.append(
    element("p", labels.get(edge.target), "edge-heading"),
    element("p", `${temporalKinds[edge.temporal_kind]} · ${period(edge)}`, "edge-range"),
  );
  for (const span of edge.evidence_spans) {
    const figure = element("figure", undefined, "quote");
    const quote = element("div");
    const cue = edge.valid_time.raw_text;
    const offset = cue ? span.text.indexOf(cue) : -1;
    if (offset === -1) {
      quote.textContent = span.text;
    } else {
      quote.append(span.text.slice(0, offset), element("mark", cue), span.text.slice(offset + cue.length));
    }
    const paragraph = span.paragraph_id === null ? "" : `Paragraf ${span.paragraph_id} · `;
    figure.append(quote, element("figcaption", `${paragraph}Karakter ${span.start_char}–${span.end_char}`, "quote-location"));
    evidence.append(figure);
  }
}

function selectEdge(edge) {
  selected = edge.id;
  if (!visibleEdges().some((visible) => visible.id === edge.id)) {
    year.value = "";
    render();
    return;
  }
  for (const button of [...branches.children, ...history.children]) {
    button.setAttribute("aria-pressed", String(button.dataset.edge === selected));
  }
  renderEvidence(edge);
  drawLinks();
}

function edgeButton(edge, graphBranch) {
  const button = element("button", undefined, graphBranch ? "branch" : "fact");
  button.type = "button";
  button.dataset.edge = edge.id;
  button.setAttribute("aria-pressed", String(edge.id === selected));
  button.addEventListener("click", () => selectEdge(edge));
  if (graphBranch) {
    const pill = element("span", edge.relation_label, "edge-pill");
    pill.append(element("small", period(edge)));
    button.append(pill, element("span", labels.get(edge.target), "object-node"));
  } else {
    button.append(
      element("span", period(edge), "fact-period"),
      element("span", labels.get(edge.target), "fact-object"),
      element("span", edge.relation_label, "fact-relation"),
    );
  }
  return button;
}

function render() {
  const shown = visibleEdges();
  const hasFacts = Boolean(graph?.edges.length);
  const currentEdge = shown.find((edge) => edge.id === selected) || shown[0];
  selected = currentEdge?.id || null;
  year.disabled = !hasFacts;
  clearYear.disabled = !hasFacts || !year.value;
  diagram.hidden = !shown.length;
  empty.hidden = Boolean(shown.length);
  byId("graph-footer").hidden = !shown.length;
  byId("history").hidden = !hasFacts;
  empty.textContent = graph
    ? (hasFacts ? "Tidak ada relasi dengan label waktu pada tahun ini." : "Belum ada fakta temporal yang didukung oleh aturan ekstraksi.")
    : "Bangun graf untuk melihat relasi.";

  const uniqueNodes = new Set(shown.flatMap((edge) => [edge.source, edge.target]));
  byId("graph-summary").textContent = graph
    ? `${uniqueNodes.size} entitas · ${shown.length} relasi${year.value ? ` · ${year.value}` : ""}`
    : "Menunggu dokumen";

  if (currentEdge) subjectNode.textContent = labels.get(currentEdge.source);
  branches.replaceChildren(...shown.map((edge) => edgeButton(edge, true)));
  const ordered = [...(graph?.edges || [])].sort((a, b) => a.valid_time.start.localeCompare(b.valid_time.start));
  history.replaceChildren(...ordered.map((edge) => edgeButton(edge, false)));
  renderEvidence(currentEdge);
  drawLinks();
}

function clearGraph() {
  graph = null;
  labels = new Map();
  selected = null;
  year.value = "";
  render();
}

function showSource(preset) {
  subject.value = preset?.subject || "";
  article.value = preset?.text || "";
  subject.readOnly = article.readOnly = source.value !== "custom";
}

function searchable(text) {
  return text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
}

function filterArticles() {
  const current = articlePicker.value;
  const query = searchable(articleSearch.value.trim());
  const matches = articleIndex.filter((item) => item.searchKey.includes(query));
  const visible = matches.slice(0, 60);
  articlePicker.replaceChildren(new Option("Pilih artikel", ""), ...visible.map((item) => {
    const option = new Option(item.subject, item.id);
    option.title = item.id;
    return option;
  }));
  if (visible.some((item) => item.id === current)) articlePicker.value = current;
  if (current && !articlePicker.value) pickArticle();
  articlePicker.disabled = !visible.length;
  const label = matches.length > visible.length
    ? `${visible.length} dari ${matches.length.toLocaleString("id-ID")} hasil. Persempit dengan mencari judul.`
    : `${matches.length.toLocaleString("id-ID")} hasil`;
  byId("catalogue-status").textContent = label;
}

async function pickArticle() {
  const request = ++selectionRequest;
  const id = articlePicker.value;
  pickedArticle = null;
  showSource(null);
  clearGraph();
  buildButton.disabled = true;
  setStatus(id ? "Memuat teks artikel…" : "Pilih artikel TimeQA.");
  if (!id) return;
  try {
    const result = await jsonRequest(`/api/article?id=${encodeURIComponent(id)}`);
    if (request !== selectionRequest) return;
    pickedArticle = result;
    showSource(result);
    buildButton.disabled = false;
    setStatus("Artikel siap dibangun.");
  } catch (error) {
    if (request === selectionRequest) setStatus(error.message, true);
  }
}

function changeSource() {
  selectionRequest += 1;
  const searching = source.value === "catalogue";
  catalogue.hidden = !searching;
  if (searching) {
    articleSearch.value = "";
    articlePicker.replaceChildren();
    filterArticles();
    pickArticle();
    return;
  }
  const preset = presets.get(source.value);
  showSource(preset);
  clearGraph();
  buildButton.disabled = false;
  setStatus(preset ? "Contoh siap dibangun." : "Isi subjek dan teks, lalu bangun graf.");
}

async function build() {
  const preset = source.value === "catalogue" ? pickedArticle : presets.get(source.value);
  const input = preset ? { source: preset.id } : { subject: subject.value, text: article.value };
  buildButton.disabled = source.disabled = true;
  articlePicker.disabled = articleSearch.disabled = true;
  subject.readOnly = article.readOnly = true;
  setStatus("Mengekstrak fakta…");
  try {
    graph = await jsonRequest("/api/graph", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    labels = new Map(graph.nodes.map((node) => [node.id, node.label]));
    year.value = "";
    selected = null;
    render();
    const summary = graph.edges.length ? "Graf siap dijelajahi" : "Ekstraksi selesai tanpa fakta temporal";
    setStatus(`${summary} · ${extractorNames[graph.provenance] || "Ekstraktor graf"}`);
  } catch (error) {
    setStatus(error.message, true);
  } finally {
    buildButton.disabled = source.disabled = false;
    articlePicker.disabled = articleSearch.disabled = false;
    subject.readOnly = article.readOnly = source.value !== "custom";
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!buildButton.disabled) build();
});
source.addEventListener("change", changeSource);
articleSearch.addEventListener("input", filterArticles);
articlePicker.addEventListener("change", pickArticle);
year.addEventListener("input", () => {
  if (year.validity.valid) render();
});
clearYear.addEventListener("click", () => {
  year.value = "";
  render();
  year.focus();
});
new ResizeObserver(drawLinks).observe(stage);

async function init() {
  try {
    const [items, indexed] = await Promise.all([
      jsonRequest("/api/sources"),
      jsonRequest("/api/articles"),
    ]);
    articleIndex = indexed.map((item) => ({
      ...item,
      searchKey: searchable(`${item.subject} ${item.id} ${item.id.replaceAll("_", " ")}`),
    }));
    presets = new Map(items.map((item) => [item.id, item]));
    for (const item of items) {
      const kind = item.id === "timeqa" ? "TimeQA Dev" : "Contoh sintetis";
      source.add(new Option(`${item.subject} · ${kind}`, item.id), source.options.length - 1);
    }
    if (articleIndex.length) {
      const count = articleIndex.length.toLocaleString("id-ID");
      source.add(new Option(`Katalog TimeQA (${count})`, "catalogue"), source.options.length - 1);
    }
    source.value = items[0]?.id || "custom";
    buildButton.disabled = source.disabled = false;
    changeSource();
    if (items.length) await build();
  } catch (error) {
    setStatus(error.message, true);
  }
}

init();
