let services = [];
let layout = { visible_service_ids: null, order: [] };
let editMode = false;
let draggingId = null;
let canViewHistory = false;

const STATUS_LABEL = { up: "正常", down: "異常", degraded: "降級", unknown: "未知" };

function fmtTime(iso) {
  if (!iso) return "尚未檢測";
  const d = new Date(iso);
  return d.toLocaleString("zh-TW", { hour12: false });
}

function orderedServices() {
  if (!layout.order || layout.order.length === 0) return services;
  const orderMap = new Map(layout.order.map((id, i) => [id, i]));
  return [...services].sort((a, b) => {
    const ai = orderMap.has(a.id) ? orderMap.get(a.id) : 999;
    const bi = orderMap.has(b.id) ? orderMap.get(b.id) : 999;
    return ai - bi;
  });
}

function isVisible(id) {
  if (layout.visible_service_ids === null || layout.visible_service_ids === undefined) return true;
  return layout.visible_service_ids.includes(id);
}

function renderSummary() {
  const total = services.length;
  const up = services.filter((s) => s.current_status === "up").length;
  const down = services.filter((s) => s.current_status === "down").length;
  document.getElementById("summary").innerHTML =
    `<span>總數 <b>${total}</b></span><span>正常 <b style="color:var(--up)">${up}</b></span><span>異常 <b style="color:var(--down)">${down}</b></span>`;
}

function renderGrid() {
  const grid = document.getElementById("card-grid");
  const list = orderedServices().filter((s) => editMode || isVisible(s.id));
  grid.innerHTML = "";
  for (const s of list) {
    const card = document.createElement("div");
    card.className = "service-card";
    card.draggable = editMode;
    card.dataset.id = s.id;
    const uptime = s.uptime_24h === null || s.uptime_24h === undefined ? "—" : `${s.uptime_24h}%`;
    card.innerHTML = `
      <div class="head">
        <span class="name">${s.name}</span>
        <span class="status-dot status-${s.current_status}" title="${STATUS_LABEL[s.current_status] || s.current_status}"></span>
      </div>
      <div class="group-tag">${s.group_name || ""}</div>
      <div class="meta">
        <span>回應 ${s.last_response_ms ?? "—"} ms</span>
        <span>24h Uptime ${uptime}</span>
      </div>
      <div class="meta"><span>${fmtTime(s.last_checked_at)}</span></div>
      ${editMode ? `<label class="check-row"><input type="checkbox" class="hide-checkbox" ${isVisible(s.id) ? "checked" : ""}/> 顯示於儀表板</label>` : ""}
      ${!editMode && canViewHistory ? `<div class="card-actions"><button class="history-btn" data-history-id="${s.id}">📈 歷史趨勢</button></div>` : ""}
    `;
    if (!editMode && s.link_url) {
      card.addEventListener("click", () => window.open(s.link_url, "_blank"));
    }
    if (!editMode && canViewHistory) {
      const historyBtn = card.querySelector(".history-btn");
      historyBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openHistoryModal(s);
      });
    }
    if (editMode) {
      const checkbox = card.querySelector(".hide-checkbox");
      checkbox.addEventListener("click", (e) => e.stopPropagation());
      checkbox.addEventListener("change", () => {
        const set = new Set(layout.visible_service_ids ?? services.map((x) => x.id));
        if (checkbox.checked) set.add(s.id);
        else set.delete(s.id);
        layout.visible_service_ids = [...set];
      });
      card.addEventListener("dragstart", () => (draggingId = s.id));
      card.addEventListener("dragover", (e) => e.preventDefault());
      card.addEventListener("drop", (e) => {
        e.preventDefault();
        if (draggingId === null || draggingId === s.id) return;
        const current = orderedServices().map((x) => x.id);
        const from = current.indexOf(draggingId);
        const to = current.indexOf(s.id);
        current.splice(from, 1);
        current.splice(to, 0, draggingId);
        layout.order = current;
        renderGrid();
      });
    }
    grid.appendChild(card);
  }
}

async function loadData() {
  const [svcList, savedLayout, me] = await Promise.all([
    apiFetch("/api/services"),
    apiFetch("/api/dashboard/layout"),
    apiFetch("/api/auth/me"),
  ]);
  services = svcList;
  layout = savedLayout;
  canViewHistory = !!me.capabilities?.can_view_history;
  renderSummary();
  renderGrid();
}

const STATUS_COLOR = { up: "#22c55e", down: "#ef4444", degraded: "#f59e0b", unknown: "#9ca3af" };

async function openHistoryModal(service) {
  document.getElementById("history-title").textContent = `${service.name} — 過去 24 小時`;
  document.getElementById("history-backdrop").classList.remove("hidden");
  document.getElementById("history-stats").innerHTML = "載入中…";
  const canvas = document.getElementById("history-canvas");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  let rows;
  try {
    rows = await apiFetch(`/api/services/${service.id}/history`);
  } catch (e) {
    document.getElementById("history-stats").textContent = `無法載入歷史紀錄：${e.message}`;
    return;
  }

  if (rows.length === 0) {
    document.getElementById("history-stats").textContent = "此區間尚無檢測紀錄";
    return;
  }

  const upCount = rows.filter((r) => r.status === "up").length;
  const uptimePct = ((upCount / rows.length) * 100).toFixed(1);
  const responseTimes = rows.map((r) => r.response_ms).filter((v) => v !== null && v !== undefined);
  const avgMs = responseTimes.length ? Math.round(responseTimes.reduce((a, b) => a + b, 0) / responseTimes.length) : "—";
  const maxMs = responseTimes.length ? Math.max(...responseTimes) : "—";
  document.getElementById("history-stats").innerHTML =
    `<span>檢測次數 <b>${rows.length}</b></span><span>Uptime <b>${uptimePct}%</b></span><span>平均回應 <b>${avgMs} ms</b></span><span>最高回應 <b>${maxMs} ms</b></span>`;

  drawHistoryChart(canvas, ctx, rows);
}

function drawHistoryChart(canvas, ctx, rows) {
  const w = canvas.width;
  const h = canvas.height;
  const padding = 30;
  const values = rows.map((r) => r.response_ms ?? 0);
  const maxVal = Math.max(...values, 10);

  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = "rgba(128,128,128,0.25)";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = padding + ((h - padding * 2) / 4) * i;
    ctx.beginPath();
    ctx.moveTo(padding, y);
    ctx.lineTo(w - 10, y);
    ctx.stroke();
  }

  const stepX = (w - padding - 10) / Math.max(rows.length - 1, 1);

  ctx.beginPath();
  ctx.strokeStyle = "#4f46e5";
  ctx.lineWidth = 2;
  rows.forEach((r, i) => {
    const x = padding + stepX * i;
    const val = r.response_ms ?? 0;
    const y = h - padding - (val / maxVal) * (h - padding * 2);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  rows.forEach((r, i) => {
    const x = padding + stepX * i;
    const val = r.response_ms ?? 0;
    const y = h - padding - (val / maxVal) * (h - padding * 2);
    ctx.fillStyle = STATUS_COLOR[r.status] || STATUS_COLOR.unknown;
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, Math.PI * 2);
    ctx.fill();
  });

  ctx.fillStyle = "#6b7280";
  ctx.font = "11px sans-serif";
  ctx.fillText(`${maxVal} ms`, 2, padding + 4);
  ctx.fillText("0 ms", 2, h - padding + 4);
}

document.getElementById("history-close").addEventListener("click", () => {
  document.getElementById("history-backdrop").classList.add("hidden");
});
document.getElementById("history-backdrop").addEventListener("click", (e) => {
  if (e.target.id === "history-backdrop") e.currentTarget.classList.add("hidden");
});

document.getElementById("edit-toggle").addEventListener("click", async () => {
  if (editMode) {
    await apiFetch("/api/dashboard/layout", {
      method: "PUT",
      body: JSON.stringify({
        visible_service_ids: layout.visible_service_ids ?? services.map((s) => s.id),
        order: layout.order ?? [],
      }),
    });
  }
  editMode = !editMode;
  document.getElementById("edit-toggle").textContent = editMode ? "✅ 完成編輯" : "✏️ 編輯版面";
  renderGrid();
});

document.getElementById("theme-toggle").addEventListener("click", async () => {
  const current = document.documentElement.getAttribute("data-theme") || "light";
  const next = current === "light" ? "dark" : "light";
  applyTheme(next);
  try {
    await apiFetch(`/api/me/theme?theme=${next}`, { method: "PUT" });
  } catch (e) {}
});

function connectWebSocket() {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${window.location.host}/ws/status`);

  ws.onmessage = (event) => {
    let msg;
    try {
      msg = JSON.parse(event.data);
    } catch (e) {
      return;
    }
    if (msg.type !== "service_update") return;
    const svc = services.find((s) => s.id === msg.data.id);
    if (!svc) return;
    svc.current_status = msg.data.current_status;
    svc.last_checked_at = msg.data.last_checked_at;
    svc.last_response_ms = msg.data.last_response_ms;
    renderSummary();
    renderGrid();
  };

  ws.onclose = () => {
    setTimeout(connectWebSocket, 5000);
  };
  ws.onerror = () => ws.close();
}

loadData().then(connectWebSocket);

// polling 作為 WebSocket 的退化方案，順便刷新 24h uptime 等非即時欄位
setInterval(async () => {
  if (editMode) return;
  services = await apiFetch("/api/services");
  renderSummary();
  renderGrid();
}, 30000);
