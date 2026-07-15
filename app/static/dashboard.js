let services = [];
let layout = { visible_service_ids: null, order: [] };
let editMode = false;
let draggingId = null;
let canViewHistory = false;

const STATUS_LABEL = { up: "Up", down: "Down", degraded: "Degraded", unknown: "Unknown" };

function fmtTime(iso) {
  if (!iso) return "Not checked yet";
  const d = new Date(asUtcIso(iso));
  return d.toLocaleString("en-US", { hour12: false });
}

// Backend sends naive UTC datetimes (no timezone suffix); mark them as UTC
// explicitly so the browser doesn't misinterpret them as local time.
function asUtcIso(iso) {
  return /[zZ]|[+-]\d{2}:\d{2}$/.test(iso) ? iso : iso + "Z";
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
    `<span>Total <b>${total}</b></span><span>Up <b style="color:var(--up)">${up}</b></span><span>Down <b style="color:var(--down)">${down}</b></span>`;
}

function renderGrid() {
  const container = document.getElementById("dashboard-groups");
  const list = orderedServices().filter((s) => editMode || isVisible(s.id));
  container.innerHTML = "";

  // Group services by group_id, preserving first-seen group order
  // (the backend returns /api/services ordered by group.id ascending).
  const groupOrder = [];
  const groupsById = new Map();
  for (const s of list) {
    if (!groupsById.has(s.group_id)) {
      groupsById.set(s.group_id, { name: s.group_name || "Ungrouped", items: [] });
      groupOrder.push(s.group_id);
    }
    groupsById.get(s.group_id).items.push(s);
  }

  for (const groupId of groupOrder) {
    const group = groupsById.get(groupId);
    const section = document.createElement("section");
    section.className = "group-section";
    section.dataset.groupId = groupId;

    const heading = document.createElement("h3");
    heading.className = "group-section-heading";
    heading.textContent = group.name;
    section.appendChild(heading);

    const grid = document.createElement("div");
    grid.className = "card-grid";
    section.appendChild(grid);

    for (const s of group.items) {
      grid.appendChild(renderServiceCard(s));
    }

    container.appendChild(section);
  }
}

function renderServiceCard(s) {
  const card = document.createElement("div");
  card.className = "service-card";
  card.draggable = editMode;
  card.dataset.id = s.id;
  card.dataset.groupId = s.group_id;
  const uptime = s.uptime_24h === null || s.uptime_24h === undefined ? "—" : `${s.uptime_24h}%`;
  card.innerHTML = `
    <div class="head">
      <span class="name">${s.name}</span>
      <span class="status-dot status-${s.current_status}" title="${STATUS_LABEL[s.current_status] || s.current_status}"></span>
    </div>
    <div class="meta">
      <span>Response ${s.last_response_ms ?? "—"} ms</span>
      <span>24h Uptime ${uptime}</span>
    </div>
    <div class="meta"><span>${fmtTime(s.last_checked_at)}</span></div>
    ${editMode ? `<label class="check-row"><input type="checkbox" class="hide-checkbox" ${isVisible(s.id) ? "checked" : ""}/> Show on dashboard</label>` : ""}
    ${!editMode && canViewHistory ? `<div class="card-actions"><button class="history-btn" data-history-id="${s.id}">📈 History Trend</button></div>` : ""}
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
      const draggedService = services.find((x) => x.id === draggingId);
      if (!draggedService || draggedService.group_id !== s.group_id) return;
      const current = orderedServices().map((x) => x.id);
      const from = current.indexOf(draggingId);
      const to = current.indexOf(s.id);
      current.splice(from, 1);
      current.splice(to, 0, draggingId);
      layout.order = current;
      renderGrid();
    });
  }
  return card;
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
  document.getElementById("history-title").textContent = `${service.name} — Last 24 hours`;
  document.getElementById("history-backdrop").classList.remove("hidden");
  document.getElementById("history-stats").innerHTML = "Loading…";
  const canvas = document.getElementById("history-canvas");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  let rows;
  try {
    rows = await apiFetch(`/api/services/${service.id}/history`);
  } catch (e) {
    document.getElementById("history-stats").textContent = `Failed to load history: ${e.message}`;
    return;
  }

  if (rows.length === 0) {
    document.getElementById("history-stats").textContent = "No check records in this period";
    return;
  }

  const upCount = rows.filter((r) => r.status === "up").length;
  const uptimePct = ((upCount / rows.length) * 100).toFixed(1);
  const responseTimes = rows.map((r) => r.response_ms).filter((v) => v !== null && v !== undefined);
  const avgMs = responseTimes.length ? Math.round(responseTimes.reduce((a, b) => a + b, 0) / responseTimes.length) : "—";
  const maxMs = responseTimes.length ? Math.max(...responseTimes) : "—";
  document.getElementById("history-stats").innerHTML =
    `<span>Checks <b>${rows.length}</b></span><span>Uptime <b>${uptimePct}%</b></span><span>Avg Response <b>${avgMs} ms</b></span><span>Max Response <b>${maxMs} ms</b></span>`;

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
  document.getElementById("edit-toggle").textContent = editMode ? "✅ Done Editing" : "✏️ Edit Layout";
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

// Polling acts as a degraded fallback for WebSocket, and also refreshes non-real-time fields like 24h uptime
setInterval(async () => {
  if (editMode) return;
  services = await apiFetch("/api/services");
  renderSummary();
  renderGrid();
}, 30000);
