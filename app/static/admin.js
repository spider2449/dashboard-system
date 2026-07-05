const modalBackdrop = document.getElementById("modal-backdrop");
const modalBody = document.getElementById("modal-body");

function openModal(html) {
  modalBody.innerHTML = html;
  modalBackdrop.classList.remove("hidden");
}
function closeModal() {
  modalBackdrop.classList.add("hidden");
  modalBody.innerHTML = "";
}
modalBackdrop.addEventListener("click", (e) => {
  if (e.target === modalBackdrop) closeModal();
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.remove("hidden");
  });
});

let tiersCache = [];
let groupsCache = [];

// ---------- Users ----------
async function loadUsers() {
  const users = await apiFetch("/api/admin/users");
  const tbody = document.querySelector("#users-table tbody");
  tbody.innerHTML = users
    .map(
      (u) => `
    <tr>
      <td>${u.email}</td>
      <td>${u.display_name}</td>
      <td><span class="badge ${u.status}">${u.status}</span></td>
      <td>${u.tier_name ?? (u.is_admin ? "Admin" : "—")}</td>
      <td>${u.is_admin ? "是" : "否"}</td>
      <td>
        ${u.status === "pending" ? `<button data-act="approve" data-id="${u.id}">核准</button>` : ""}
        ${u.status !== "disabled" ? `<button data-act="disable" data-id="${u.id}">停用</button>` : ""}
        <button data-act="tier" data-id="${u.id}">指派階層</button>
        <button data-act="reset" data-id="${u.id}">重設密碼</button>
        <button data-act="delete" data-id="${u.id}">刪除</button>
      </td>
    </tr>`
    )
    .join("");

  tbody.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => handleUserAction(btn.dataset.act, Number(btn.dataset.id), users));
  });
}

async function handleUserAction(act, id, users) {
  const user = users.find((u) => u.id === id);
  if (act === "approve") {
    await apiFetch(`/api/admin/users/${id}/approve`, { method: "POST" });
    loadUsers();
  } else if (act === "disable") {
    await apiFetch(`/api/admin/users/${id}/disable`, { method: "POST" });
    loadUsers();
  } else if (act === "delete") {
    if (!confirm(`確定刪除使用者 ${user.email}?`)) return;
    await apiFetch(`/api/admin/users/${id}`, { method: "DELETE" });
    loadUsers();
  } else if (act === "reset") {
    const pw = prompt("輸入新密碼 (至少 6 碼)：");
    if (!pw) return;
    await apiFetch(`/api/admin/users/${id}/reset-password?new_password=${encodeURIComponent(pw)}`, { method: "POST" });
    alert("密碼已重設");
  } else if (act === "tier") {
    openModal(`
      <h3>指派權限階層 - ${user.email}</h3>
      <label>權限階層
        <select id="tier-select">
          <option value="">（無）</option>
          ${tiersCache.map((t) => `<option value="${t.id}" ${t.id === user.tier_id ? "selected" : ""}>${t.name}</option>`).join("")}
        </select>
      </label>
      <label class="check-row"><input type="checkbox" id="is-admin-check" ${user.is_admin ? "checked" : ""}/> 設為管理員 (Admin)</label>
      <div class="modal-actions">
        <button class="btn ghost" id="cancel-btn">取消</button>
        <button class="btn" id="save-btn">儲存</button>
      </div>
    `);
    document.getElementById("cancel-btn").onclick = closeModal;
    document.getElementById("save-btn").onclick = async () => {
      const tierVal = document.getElementById("tier-select").value;
      const isAdmin = document.getElementById("is-admin-check").checked;
      await apiFetch(`/api/admin/users/${id}/tier`, {
        method: "PUT",
        body: JSON.stringify({ tier_id: tierVal ? Number(tierVal) : null, is_admin: isAdmin }),
      });
      closeModal();
      loadUsers();
    };
  }
}

// ---------- Tiers ----------
async function loadTiers() {
  tiersCache = await apiFetch("/api/admin/tiers");
  groupsCache = await apiFetch("/api/admin/groups");
  const tbody = document.querySelector("#tiers-table tbody");
  tbody.innerHTML = tiersCache
    .map((t) => {
      const caps = [
        t.can_view && "檢視",
        t.can_view_history && "歷史",
        t.can_manual_check && "手動檢測",
        t.can_customize && "自訂版面",
      ]
        .filter(Boolean)
        .join(", ");
      const groupNames = t.group_ids.map((gid) => groupsCache.find((g) => g.id === gid)?.name).filter(Boolean).join(", ");
      return `
      <tr>
        <td>${t.name}${t.is_builtin ? " (內建)" : ""}</td>
        <td>${t.level}</td>
        <td>${caps}</td>
        <td>${groupNames || "—"}</td>
        <td>
          ${!t.is_builtin ? `<button data-act="edit" data-id="${t.id}">編輯</button><button data-act="delete" data-id="${t.id}">刪除</button>` : ""}
        </td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tier = tiersCache.find((t) => t.id === Number(btn.dataset.id));
      if (btn.dataset.act === "edit") openTierModal(tier);
      else deleteTier(tier);
    });
  });
}

function openTierModal(tier) {
  const isNew = !tier;
  tier = tier || { name: "", level: 0, can_view: true, can_view_history: true, can_manual_check: false, can_customize: true, group_ids: [] };
  openModal(`
    <h3>${isNew ? "新增" : "編輯"}權限階層</h3>
    <label>名稱 <input id="t-name" value="${tier.name}" /></label>
    <label>等級 <input id="t-level" type="number" value="${tier.level}" /></label>
    <label class="check-row"><input type="checkbox" id="t-view" ${tier.can_view ? "checked" : ""}/> 可檢視服務狀態</label>
    <label class="check-row"><input type="checkbox" id="t-history" ${tier.can_view_history ? "checked" : ""}/> 可檢視歷史圖表</label>
    <label class="check-row"><input type="checkbox" id="t-manual" ${tier.can_manual_check ? "checked" : ""}/> 可手動觸發檢測</label>
    <label class="check-row"><input type="checkbox" id="t-custom" ${tier.can_customize ? "checked" : ""}/> 可自訂 Dashboard 版面</label>
    <label>可見服務群組
      <select id="t-groups" multiple size="4">
        ${groupsCache.map((g) => `<option value="${g.id}" ${tier.group_ids.includes(g.id) ? "selected" : ""}>${g.name}</option>`).join("")}
      </select>
    </label>
    <div class="modal-actions">
      <button class="btn ghost" id="cancel-btn">取消</button>
      <button class="btn" id="save-btn">儲存</button>
    </div>
  `);
  document.getElementById("cancel-btn").onclick = closeModal;
  document.getElementById("save-btn").onclick = async () => {
    const groupIds = [...document.getElementById("t-groups").selectedOptions].map((o) => Number(o.value));
    const payload = {
      name: document.getElementById("t-name").value,
      level: Number(document.getElementById("t-level").value),
      can_view: document.getElementById("t-view").checked,
      can_view_history: document.getElementById("t-history").checked,
      can_manual_check: document.getElementById("t-manual").checked,
      can_customize: document.getElementById("t-custom").checked,
      group_ids: groupIds,
    };
    if (isNew) await apiFetch("/api/admin/tiers", { method: "POST", body: JSON.stringify(payload) });
    else await apiFetch(`/api/admin/tiers/${tier.id}`, { method: "PUT", body: JSON.stringify(payload) });
    closeModal();
    loadTiers();
  };
}

async function deleteTier(tier) {
  if (!confirm(`確定刪除階層 ${tier.name}?`)) return;
  await apiFetch(`/api/admin/tiers/${tier.id}`, { method: "DELETE" });
  loadTiers();
}

document.getElementById("new-tier-btn").addEventListener("click", () => openTierModal(null));

// ---------- Groups ----------
async function loadGroups() {
  groupsCache = await apiFetch("/api/admin/groups");
  const tbody = document.querySelector("#groups-table tbody");
  tbody.innerHTML = groupsCache
    .map(
      (g) => `<tr><td>${g.name}</td><td>${g.description}</td><td><button data-id="${g.id}">刪除</button></td></tr>`
    )
    .join("");
  tbody.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("確定刪除此群組？其下服務也會受影響。")) return;
      await apiFetch(`/api/admin/groups/${btn.dataset.id}`, { method: "DELETE" });
      loadGroups();
    });
  });
}

document.getElementById("group-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  await apiFetch("/api/admin/groups", {
    method: "POST",
    body: JSON.stringify({ name: form.get("name"), description: form.get("description") || "" }),
  });
  e.target.reset();
  loadGroups();
});

// ---------- Services ----------
let servicesCache = [];
async function loadServices() {
  servicesCache = await apiFetch("/api/admin/services");
  groupsCache = await apiFetch("/api/admin/groups");
  const tbody = document.querySelector("#services-table tbody");
  tbody.innerHTML = servicesCache
    .map((s) => {
      const groupName = groupsCache.find((g) => g.id === s.group_id)?.name || "—";
      return `
      <tr>
        <td>${s.name}</td>
        <td>${groupName}</td>
        <td>${s.check_type}</td>
        <td>${s.target}</td>
        <td><span class="status-dot status-${s.current_status}"></span></td>
        <td>${s.enabled ? "是" : "否"}</td>
        <td>
          <button data-act="check" data-id="${s.id}">立即檢測</button>
          <button data-act="edit" data-id="${s.id}">編輯</button>
          <button data-act="delete" data-id="${s.id}">刪除</button>
        </td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const svc = servicesCache.find((s) => s.id === Number(btn.dataset.id));
      if (btn.dataset.act === "edit") openServiceModal(svc);
      else if (btn.dataset.act === "delete") {
        if (!confirm(`確定刪除服務 ${svc.name}?`)) return;
        await apiFetch(`/api/admin/services/${svc.id}`, { method: "DELETE" });
        loadServices();
      } else if (btn.dataset.act === "check") {
        await apiFetch(`/api/services/${svc.id}/check`, { method: "POST" });
        loadServices();
      }
    });
  });
}

function openServiceModal(svc) {
  const isNew = !svc;
  svc = svc || {
    name: "", description: "", icon: "server", group_id: groupsCache[0]?.id, check_type: "http",
    target: "", expected_status: 200, keyword: "", interval_sec: 60, timeout_sec: 5,
    fail_threshold: 2, link_url: "", enabled: true, sort_order: 0,
  };
  openModal(`
    <h3>${isNew ? "新增" : "編輯"}服務</h3>
    <label>名稱 <input id="s-name" value="${svc.name}" /></label>
    <label>描述 <input id="s-desc" value="${svc.description || ""}" /></label>
    <label>群組
      <select id="s-group">${groupsCache.map((g) => `<option value="${g.id}" ${g.id === svc.group_id ? "selected" : ""}>${g.name}</option>`).join("")}</select>
    </label>
    <label>檢測類型
      <select id="s-type">
        <option value="http" ${svc.check_type === "http" ? "selected" : ""}>HTTP(S)</option>
        <option value="tcp" ${svc.check_type === "tcp" ? "selected" : ""}>TCP</option>
        <option value="ping" ${svc.check_type === "ping" ? "selected" : ""}>Ping</option>
      </select>
    </label>
    <label>目標 (URL 或 host:port) <input id="s-target" value="${svc.target}" /></label>
    <label>預期狀態碼 (HTTP) <input id="s-expected" type="number" value="${svc.expected_status}" /></label>
    <label>關鍵字比對 (選填) <input id="s-keyword" value="${svc.keyword || ""}" /></label>
    <label>檢測間隔 (秒) <input id="s-interval" type="number" value="${svc.interval_sec}" /></label>
    <label>逾時 (秒) <input id="s-timeout" type="number" value="${svc.timeout_sec}" /></label>
    <label>失敗門檻 (次) <input id="s-fail" type="number" value="${svc.fail_threshold}" /></label>
    <label>連結 URL (選填) <input id="s-link" value="${svc.link_url || ""}" /></label>
    <label class="check-row"><input type="checkbox" id="s-enabled" ${svc.enabled ? "checked" : ""}/> 啟用</label>
    <div class="modal-actions">
      <button class="btn ghost" id="cancel-btn">取消</button>
      <button class="btn" id="save-btn">儲存</button>
    </div>
  `);
  document.getElementById("cancel-btn").onclick = closeModal;
  document.getElementById("save-btn").onclick = async () => {
    const payload = {
      name: document.getElementById("s-name").value,
      description: document.getElementById("s-desc").value,
      group_id: Number(document.getElementById("s-group").value),
      check_type: document.getElementById("s-type").value,
      target: document.getElementById("s-target").value,
      expected_status: Number(document.getElementById("s-expected").value),
      keyword: document.getElementById("s-keyword").value,
      interval_sec: Number(document.getElementById("s-interval").value),
      timeout_sec: Number(document.getElementById("s-timeout").value),
      fail_threshold: Number(document.getElementById("s-fail").value),
      link_url: document.getElementById("s-link").value,
      enabled: document.getElementById("s-enabled").checked,
      icon: "server",
      sort_order: 0,
    };
    if (isNew) await apiFetch("/api/admin/services", { method: "POST", body: JSON.stringify(payload) });
    else await apiFetch(`/api/admin/services/${svc.id}`, { method: "PUT", body: JSON.stringify(payload) });
    closeModal();
    loadServices();
  };
}

document.getElementById("new-service-btn").addEventListener("click", () => openServiceModal(null));

// ---------- Notifications ----------
let channelsCache = [];

async function loadSmtpSettings() {
  const s = await apiFetch("/api/admin/smtp-settings");
  const form = document.getElementById("smtp-form");
  form.host.value = s.host;
  form.port.value = s.port;
  form.username.value = s.username;
  form.password.value = s.password;
  form.from_addr.value = s.from_addr;
  form.use_tls.checked = s.use_tls;
  form.enabled.checked = s.enabled;
}

document.getElementById("smtp-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  await apiFetch("/api/admin/smtp-settings", {
    method: "PUT",
    body: JSON.stringify({
      host: form.get("host") || "",
      port: Number(form.get("port")) || 587,
      username: form.get("username") || "",
      password: form.get("password") || "",
      from_addr: form.get("from_addr") || "",
      use_tls: e.target.use_tls.checked,
      enabled: e.target.enabled.checked,
    }),
  });
  alert("SMTP 設定已儲存");
});

async function loadChannels() {
  channelsCache = await apiFetch("/api/admin/notification-channels");
  groupsCache = await apiFetch("/api/admin/groups");
  const tbody = document.querySelector("#channels-table tbody");
  tbody.innerHTML = channelsCache
    .map((c) => {
      const groupNames = c.group_ids.map((gid) => groupsCache.find((g) => g.id === gid)?.name).filter(Boolean).join(", ");
      return `
      <tr>
        <td>${c.name}</td>
        <td>${c.type === "email" ? "Email" : "Webhook"}</td>
        <td>${c.target}</td>
        <td>${groupNames || "—"}</td>
        <td>${c.enabled ? "是" : "否"}</td>
        <td><button data-act="edit" data-id="${c.id}">編輯</button><button data-act="delete" data-id="${c.id}">刪除</button></td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const channel = channelsCache.find((c) => c.id === Number(btn.dataset.id));
      if (btn.dataset.act === "edit") openChannelModal(channel);
      else deleteChannel(channel);
    });
  });
}

function openChannelModal(channel) {
  const isNew = !channel;
  channel = channel || { type: "webhook", name: "", target: "", enabled: true, group_ids: [] };
  openModal(`
    <h3>${isNew ? "新增" : "編輯"}通知管道</h3>
    <label>名稱 <input id="c-name" value="${channel.name}" /></label>
    <label>類型
      <select id="c-type">
        <option value="webhook" ${channel.type === "webhook" ? "selected" : ""}>Webhook</option>
        <option value="email" ${channel.type === "email" ? "selected" : ""}>Email</option>
      </select>
    </label>
    <label id="c-target-label">目標 (Webhook URL 或 逗號分隔的 Email 清單) <input id="c-target" value="${channel.target}" /></label>
    <label class="check-row"><input type="checkbox" id="c-enabled" ${channel.enabled ? "checked" : ""}/> 啟用</label>
    <label>觸發的服務群組
      <select id="c-groups" multiple size="4">
        ${groupsCache.map((g) => `<option value="${g.id}" ${channel.group_ids.includes(g.id) ? "selected" : ""}>${g.name}</option>`).join("")}
      </select>
    </label>
    <div class="modal-actions">
      <button class="btn ghost" id="cancel-btn">取消</button>
      <button class="btn" id="save-btn">儲存</button>
    </div>
  `);
  document.getElementById("cancel-btn").onclick = closeModal;
  document.getElementById("save-btn").onclick = async () => {
    const groupIds = [...document.getElementById("c-groups").selectedOptions].map((o) => Number(o.value));
    const payload = {
      name: document.getElementById("c-name").value,
      type: document.getElementById("c-type").value,
      target: document.getElementById("c-target").value,
      enabled: document.getElementById("c-enabled").checked,
      group_ids: groupIds,
    };
    if (isNew) await apiFetch("/api/admin/notification-channels", { method: "POST", body: JSON.stringify(payload) });
    else await apiFetch(`/api/admin/notification-channels/${channel.id}`, { method: "PUT", body: JSON.stringify(payload) });
    closeModal();
    loadChannels();
  };
}

async function deleteChannel(channel) {
  if (!confirm(`確定刪除通知管道 ${channel.name}?`)) return;
  await apiFetch(`/api/admin/notification-channels/${channel.id}`, { method: "DELETE" });
  loadChannels();
}

document.getElementById("new-channel-btn").addEventListener("click", () => openChannelModal(null));

// ---------- Logs ----------
async function loadLogs() {
  const logs = await apiFetch("/api/admin/audit-logs");
  const tbody = document.querySelector("#logs-table tbody");
  tbody.innerHTML = logs
    .map(
      (l) => `<tr><td>${new Date(l.created_at).toLocaleString("zh-TW", { hour12: false })}</td><td>${l.actor_id ?? "—"}</td><td>${l.action}</td><td>${l.target}</td><td>${l.detail}</td></tr>`
    )
    .join("");
}

async function init() {
  await loadTiers();
  await Promise.all([loadUsers(), loadGroups(), loadServices(), loadLogs(), loadSmtpSettings(), loadChannels()]);
}
init();
