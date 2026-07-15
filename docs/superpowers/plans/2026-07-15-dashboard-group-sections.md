# Dashboard Group Sections Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Render dashboard service cards grouped into per-service-group sections instead of one flat grid.

**Architecture:** Frontend-only change. `#card-grid` (a single flat grid) becomes `#dashboard-groups`, a container that `renderGrid()` fills with one `<section class="group-section">` per `ServiceGroup`, each containing an `<h3>` heading and an inner `<div class="card-grid">` of that group's cards. Drag-and-drop reordering in Edit Layout mode is constrained to same-group drops. No backend/API/model changes — `/api/services` already returns `group_id`/`group_name` per service, ordered by group creation order.

**Tech Stack:** Vanilla JS (`app/static/dashboard.js`), plain CSS, Jinja2 template (`app/templates/dashboard.html`). No test framework configured in this repo (per CLAUDE.md) — verification is manual, done by loading the running app in a browser after each task.

## Global Constraints

- All code comments must be in English (user's global CLAUDE.md rule).
- No backend, model, repository, or API changes — this is presentation-layer only.
- Reuse the existing `layout.order` / `visible_service_ids` persistence format unchanged (`/api/dashboard/layout`) — do not introduce a new group-order concept.
- Every `Service.group_id` is non-nullable, so no "ungrouped" fallback case needs handling.
- Global summary bar (`renderSummary()`) stays a single Total/Up/Down count across all groups — unchanged.

---

### Task 1: Template and CSS — group-section container

**Files:**
- Modify: `app/templates/dashboard.html:11`
- Modify: `app/static/dashboard.css` (styles currently at lines 81-99, exact filename confirmed via `Glob app/static/*.css` before editing)

**Interfaces:**
- Produces: a container element `#dashboard-groups` that Task 2's JS will populate with `.group-section` elements, each holding an `.group-section-heading` and a `.card-grid` div (the `.card-grid` CSS class already exists and is reused unchanged for the per-group inner grid).

- [ ] **Step 1: Replace the flat grid div in the template**

In `app/templates/dashboard.html`, replace line 11:

```html
<div class="card-grid" id="card-grid"></div>
```

with:

```html
<div id="dashboard-groups"></div>
```

- [ ] **Step 2: Add group-section CSS**

In `app/static/dashboard.css`, immediately after the existing `.card-grid { ... }` rule block (around line 85), add:

```css
.group-section { margin-bottom: 28px; }
.group-section-heading {
  font-size: 14px; font-weight: 600; color: var(--muted);
  text-transform: uppercase; letter-spacing: .04em;
  margin: 0 0 12px; padding-bottom: 6px; border-bottom: 1px solid var(--border);
}
```

- [ ] **Step 3: Manual check — page still loads without JS errors**

Run: `./.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000`
Open `http://127.0.0.1:8000/` in a browser, log in as `admin@example.com` / `admin1234`.
Expected: page loads; the dashboard area is now empty (no cards) since `dashboard.js` still targets the old `#card-grid` id — this is expected until Task 2. Confirm no template-rendering error occurs and the browser console shows only the "card-grid" element-not-found issue (harmless, fixed next task).

- [ ] **Step 4: Commit**

```bash
git add app/templates/dashboard.html app/static/dashboard.css
git commit -m "feat: add group-section container markup and CSS for dashboard"
```

---

### Task 2: Group services and render per-group sections in dashboard.js

**Files:**
- Modify: `app/static/dashboard.js:38-97` (the `renderGrid()` function)

**Interfaces:**
- Consumes: `services` (array of service objects with `id`, `group_id`, `group_name`, `current_status`, `link_url`, `last_response_ms`, `last_checked_at`, `uptime_24h` — unchanged shape from `/api/services`), `layout.order` / `layout.visible_service_ids` (unchanged shape from `/api/dashboard/layout`), `orderedServices()`, `isVisible()`, `fmtTime()`, `STATUS_LABEL`, `editMode`, `canViewHistory`, `openHistoryModal()` (all pre-existing, unchanged).
- Produces: `renderGrid()` continues to be the sole rendering entry point called by `loadData()`, the WebSocket `onmessage` handler, and the 30s polling fallback — its signature (`renderGrid()`, no args, no return value) is unchanged, so no caller needs modification.

- [ ] **Step 1: Rewrite `renderGrid()` to group by `group_id` and render sections**

Replace the full body of `renderGrid()` in `app/static/dashboard.js` (lines 38-97) with:

```javascript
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
```

This removes the group tag from the card body (the section heading now conveys the group) and factors card creation into `renderServiceCard()` so `renderGrid()` stays focused on grouping/section layout. The drop handler now checks `draggedService.group_id !== s.group_id` and bails out as a no-op on cross-group drops, per the design's "reorder within group only" decision.

- [ ] **Step 2: Manual check — sections render correctly**

Run: `./.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000`
Open `http://127.0.0.1:8000/`, log in as `admin@example.com` / `admin1234`.
Expected:
- Cards are rendered in sections, one per service group, each with a heading showing the group name.
- The global Total/Up/Down summary bar at the top still shows correct counts across all groups.
- Click "✏️ Edit Layout": checkboxes appear on cards; toggling one hides/shows that card on save.
- Drag a card within the same group's section onto another card in that section: order changes and persists after clicking "✅ Done Editing" and reloading the page.
- Drag a card and drop it onto a card in a *different* group's section: nothing happens (card stays in its original group/position).
- Open browser dev tools console: no JS errors.

- [ ] **Step 3: Commit**

```bash
git add app/static/dashboard.js
git commit -m "feat: group dashboard service cards by service group"
```

---

### Task 3: Verify WebSocket live updates still work across sections

**Files:**
- No file changes — verification-only task confirming Task 2's `renderGrid()` rewrite is compatible with `connectWebSocket()`'s `onmessage` handler (`app/static/dashboard.js`, unchanged) and the 30s polling fallback (also unchanged), both of which call `renderGrid()` after mutating the `services` array in place.

- [ ] **Step 1: Manual check — live status update re-renders correctly grouped**

With the app running (`./.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000`) and at least two services in two different groups registered (use existing seed data or `examples/test_service.py` as a monitoring target if none exist), wait for the scheduler to run a check (checks run every 10s per service's own `interval_sec`) or trigger a manual check if your permission tier allows it.

Expected: when a service's status changes (e.g. stop `examples/test_service.py` to force a `down` transition), the card updates its status dot in place within its existing group section — no section reshuffling, no duplicate cards, no console errors. The global summary bar counts update accordingly.

- [ ] **Step 2: No commit needed**

This task is verification-only; if it uncovers a bug, fix it as part of Task 2's commit history (amend or add a follow-up commit) rather than leaving Task 3 with no code change.

