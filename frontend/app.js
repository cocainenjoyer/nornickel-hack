// Фронтенд Фабрики гипотез: загрузка документов, генерация гипотез, визуализация графа.
// API на том же origin (фронт отдаётся FastAPI). Для отдельного хоста задайте API_BASE.
const API_BASE = "http://127.0.0.1:8000";



const $ = (id) => document.getElementById(id);
const GROUP_COLORS = {
  Element: "#5A28E0", Material: "#12C79A", Property: "#f5a623",
  Process: "#2EE6A6", Equipment: "#4f9dff",
};

// ---- Статистика графа ----
async function refreshStats() {
  try {
    const r = await fetch(`${API_BASE}/api/v1/graph/stats`);
    const s = await r.json();
    setStat("statEntities", s.entities);
    setStat("statRelationships", s.relationships);
    setStat("statDocuments", s.documents);
    setStat("statChunks", s.chunks);
    $("stats").textContent =
      `узлов: ${s.entities} · связей: ${s.relationships} · документов: ${s.documents} · чанков: ${s.chunks}`;
  } catch {
    ["statEntities", "statRelationships", "statDocuments", "statChunks"].forEach((id) => setStat(id, "—"));
    $("stats").textContent = "API недоступен";
  }
}
function setStat(id, val) {
  const el = $(id);
  if (el) el.textContent = (val === undefined || val === null) ? "—" : val;
}

// ---- Веса ----
["w1", "w2", "w3"].forEach((w) => {
  $(w).addEventListener("input", () => ($(`${w}v`).textContent = (+$(w).value).toFixed(2)));
});

// ---- Имя выбранного файла (косметика file input) ----
$("files").addEventListener("change", (e) => {
  const fake = document.querySelector(".file-field__fake");
  if (!fake) return;
  const files = e.target.files;
  fake.textContent = files.length
    ? (files.length === 1 ? files[0].name : `Выбрано файлов: ${files.length}`)
    : "Выберите файлы…";
});

// ---- Загрузка документов ----
$("uploadBtn").addEventListener("click", async () => {
  const files = $("files").files;
  if (!files.length) { $("uploadStatus").textContent = "Выберите файлы."; return; }
  const fd = new FormData();
  for (const f of files) fd.append("files", f);

  $("uploadBtn").disabled = true;
  $("uploadStatus").textContent = "Загрузка…";
  try {
    const r = await fetch(`${API_BASE}/api/v1/documents/upload`, { method: "POST", body: fd });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || "ошибка загрузки");
    pollStatus(data.task_id);
  } catch (e) {
    $("uploadStatus").textContent = `Ошибка: ${e.message}`;
    $("uploadBtn").disabled = false;
  }
});

async function pollStatus(taskId) {
  const tick = async () => {
    const r = await fetch(`${API_BASE}/api/v1/documents/status/${taskId}`);
    const s = await r.json();
    $("uploadStatus").textContent =
      `[${s.status}] обработано ${s.processed_files}/${s.total_files} · ` +
      `узлов: ${s.nodes}, связей: ${s.relationships}`;
    if (s.status === "completed" || s.status === "failed") {
      $("uploadBtn").disabled = false;
      refreshStats();
      if (s.warnings && s.warnings.length) {
        $("uploadStatus").textContent += "\n⚠️ " + s.warnings.join("\n⚠️ ");
      }
      if (s.error) $("uploadStatus").textContent += `\nОшибка: ${s.error}`;
      return;
    }
    setTimeout(tick, 1500);
  };
  tick();
}

// ---- Генерация гипотез ----
$("generateBtn").addEventListener("click", async () => {
  const query = $("query").value.trim();
  if (!query) { $("genStatus").textContent = "Введите запрос."; return; }
  const weights = { w1: +$("w1").value, w2: +$("w2").value, w3: +$("w3").value };

  $("generateBtn").disabled = true;
  $("genStatus").textContent = "Генерация…";
  $("hypotheses").innerHTML = "";
  try {
    const r = await fetch(`${API_BASE}/api/v1/hypotheses/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, weights }),
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || "ошибка");
    $("genStatus").textContent = `Найдено гипотез: ${data.count}`;
    renderHypotheses(data.hypotheses);
  } catch (e) {
    $("genStatus").textContent = `Ошибка: ${e.message}`;
  } finally {
    $("generateBtn").disabled = false;
  }
});

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function renderHypotheses(hyps) {
  const box = $("hypotheses");
  if (!hyps.length) {
    box.innerHTML = "<p class='empty-hint'>Гипотез не найдено — загрузите документы или измените запрос.</p>";
    return;
  }
  box.innerHTML = "";
  for (const h of hyps) {
    const bd = h.score_breakdown || {};
    const unc = (h.uncertainty && h.uncertainty.level) || "medium";
    const pathHtml = (h.path || []).map((e) =>
      `<div class="path-edge">${esc(e.from)} <span class="rel-${esc(e.rel)}">—[${esc(e.rel)}${e.value ? " " + esc(e.value) : ""}]→</span> ${esc(e.to)} <em>(${(e.confidence ?? 1).toFixed(2)})</em></div>`
    ).join("");
    const srcHtml = (h.sources || []).map((s) =>
      `<li><b>${esc(s.filename)}</b>, стр. ${esc(s.page)}: ${esc(s.text)}</li>`).join("");
    const missing = (h.uncertainty && h.uncertainty.missing_data || []).map((m) => `<li>${esc(m)}</li>`).join("");
    const factors = (h.uncertainty && h.uncertainty.factors || []).map((m) => `<li>${esc(m)}</li>`).join("");
    const v = h.verification || {};

    const entities = [...new Set((h.path || []).flatMap((e) => [e.from, e.to]))];
    const card = document.createElement("div");
    card.className = "card hyp";
    card.innerHTML = `
      <div class="rank">Гипотеза #${esc(h.rank)}</div>
      <h3 title="Показать подграф">${esc(h.title)}</h3>
      <div class="score-badges">
        <span class="badge score">score ${h.score.toFixed(3)}</span>
        <span class="badge">conf ${(bd.confidence ?? 0).toFixed(2)}</span>
        <span class="badge">novelty ${(bd.novelty ?? 0).toFixed(2)}</span>
        <span class="badge">risk ${(bd.risk ?? 0).toFixed(2)}</span>
        <span class="badge unc-${esc(unc)}">неопр.: ${esc(unc)}</span>
      </div>
      <p><span class="label">Обоснование:</span> ${esc(h.reasoning) || "—"}</p>
      <p><span class="label">Риски:</span> ${esc(h.risks) || "—"}</p>
      <div class="path-block">${pathHtml}</div>
      ${factors ? `<details><summary>Факторы неопределённости</summary><ul>${factors}</ul></details>` : ""}
      ${missing ? `<details><summary>Каких данных не хватает</summary><ul>${missing}</ul></details>` : ""}
      ${v.experiment_type ? `<details><summary>План верификации</summary>
        <p><b>Эксперимент:</b> ${esc(v.experiment_type)}</p>
        <p><b>Успех:</b> ${esc(v.success_criteria)}</p>
        <p><b>Провал:</b> ${esc(v.failure_criteria)}</p>
        <p><b>Ресурсы:</b> ${esc(v.estimated_resources)}</p></details>` : ""}
      <div class="sources"><details><summary>Источники (${(h.sources || []).length})</summary><ul>${srcHtml}</ul></details></div>
    `;
    card.querySelector("h3").addEventListener("click", () => {
      if (entities.length) showSubgraph(entities[0]);
    });
    box.appendChild(card);
  }
  // сразу показать граф первой гипотезы
  const first = [...new Set((hyps[0].path || []).flatMap((e) => [e.from, e.to]))];
  if (first.length) showSubgraph(first[0]);
}

// ---- Визуализация подграфа ----
let network = null;
let currentEdges = [];
async function showSubgraph(entityName) {
  const r = await fetch(`${API_BASE}/api/v1/graph/subgraph?entity_name=${encodeURIComponent(entityName)}&max_hops=2`);
  const g = await r.json();
  const nodes = (g.nodes || []).map((n) => ({
    id: n.id, label: n.label, title: n.description || "",
    color: {
      background: GROUP_COLORS[n.group] || "#8a97ab",
      border: "#1A1140",
      highlight: { background: "#2EE6A6", border: "#12C79A" },
    },
    borderWidth: 2,
    shape: "dot", size: 20,
    font: { color: "#1A1140", face: "Montserrat", size: 13, strokeWidth: 4, strokeColor: "#ffffff" },
  }));
  currentEdges = (g.edges || []).map((e) => ({
    from: e.source, to: e.target,
    label: e.label + (e.value ? ` (${e.value})` : ""),
    arrows: "to",
    color: { color: e.label === "DECREASES" ? "#ff5a6a" : "#12C79A", highlight: "#5A28E0" },
    width: 2,
    font: { color: "#5b6472", size: 11, face: "Montserrat", strokeWidth: 4, strokeColor: "#ffffff" },
    // сохраняем оригинальные данные для удаления связи
    _source: e.source, _target: e.target, _type: e.label,
  }));
  const container = $("graph");
  const data = { nodes: new vis.DataSet(nodes), edges: new vis.DataSet(currentEdges) };
  const options = {
    physics: { stabilization: true, barnesHut: { springLength: 140 } },
    interaction: { hover: true },
  };
  network = new vis.Network(container, data, options);
  network.on("click", (p) => { if (p.nodes.length) showSubgraph(p.nodes[0]); });
  // ПКМ по связи — удалить связь через DELETE /api/v1/graph/relationship
  network.on("oncontext", (p) => {
    p.event.preventDefault();
    const edgeId = network.getEdgeAt(p.pointer.DOM);
    if (!edgeId) return;
    const e = data.edges.get(edgeId);
    if (!e) return;
    if (confirm(`Удалить связь ${e._source} —[${e._type}]→ ${e._target}?`)) {
      deleteRelationship(e._source, e._target, e._type, entityName);
    }
  });
}

async function deleteRelationship(source, target, type, refocusEntity) {
  try {
    const url = `${API_BASE}/api/v1/graph/relationship`
      + `?source=${encodeURIComponent(source)}`
      + `&target=${encodeURIComponent(target)}`
      + `&type=${encodeURIComponent(type)}`;
    const r = await fetch(url, { method: "DELETE" });
    if (!r.ok) {
      const data = await r.json().catch(() => ({}));
      throw new Error(data.detail || "ошибка удаления");
    }
    refreshStats();
    showSubgraph(refocusEntity);
  } catch (e) {
    alert(`Не удалось удалить связь: ${e.message}`);
  }
}

refreshStats();
