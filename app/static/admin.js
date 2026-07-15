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
      <td>${u.is_admin ? "Yes" : "No"}</td>
      <td>
        ${u.status === "pending" ? `<button data-act="approve" data-id="${u.id}">Approve</button>` : ""}
        ${u.status === "disabled" ? `<button data-act="enable" data-id="${u.id}">Enable</button>` : `<button data-act="disable" data-id="${u.id}">Disable</button>`}
        <button data-act="tier" data-id="${u.id}">Assign Tier</button>
        <button data-act="reset" data-id="${u.id}">Reset Password</button>
        <button data-act="delete" data-id="${u.id}">Delete</button>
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
  } else if (act === "enable") {
    await apiFetch(`/api/admin/users/${id}/enable`, { method: "POST" });
    loadUsers();
  } else if (act === "delete") {
    if (!confirm(`Are you sure you want to delete user ${user.email}?`)) return;
    await apiFetch(`/api/admin/users/${id}`, { method: "DELETE" });
    loadUsers();
  } else if (act === "reset") {
    const pw = prompt("Enter new password (at least 6 characters):");
    if (!pw) return;
    await apiFetch(`/api/admin/users/${id}/reset-password?new_password=${encodeURIComponent(pw)}`, { method: "POST" });
    alert("Password has been reset");
  } else if (act === "tier") {
    openModal(`
      <h3>Assign Permission Tier - ${user.email}</h3>
      <label>Permission Tier
        <select id="tier-select">
          <option value="">(None)</option>
          ${tiersCache.map((t) => `<option value="${t.id}" ${t.id === user.tier_id ? "selected" : ""}>${t.name}</option>`).join("")}
        </select>
      </label>
      <label class="check-row"><input type="checkbox" id="is-admin-check" ${user.is_admin ? "checked" : ""}/> Set as Administrator (Admin)</label>
      <div class="modal-actions">
        <button class="btn ghost" id="cancel-btn">Cancel</button>
        <button class="btn" id="save-btn">Save</button>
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

function openUserModal() {
  openModal(`
    <h3>Add User</h3>
    <label>Email <input id="u-email" type="email" required /></label>
    <label>Display Name <input id="u-display-name" required /></label>
    <label>Password (at least 6 characters) <input id="u-password" type="password" minlength="6" required /></label>
    <label>Permission Tier
      <select id="u-tier">
        <option value="">(None)</option>
        ${tiersCache.map((t) => `<option value="${t.id}">${t.name}</option>`).join("")}
      </select>
    </label>
    <label class="check-row"><input type="checkbox" id="u-is-admin"/> Set as Administrator (Admin)</label>
    <div class="modal-actions">
      <button class="btn ghost" id="cancel-btn">Cancel</button>
      <button class="btn" id="save-btn">Save</button>
    </div>
  `);
  document.getElementById("cancel-btn").onclick = closeModal;
  document.getElementById("save-btn").onclick = async () => {
    const tierVal = document.getElementById("u-tier").value;
    const payload = {
      email: document.getElementById("u-email").value,
      display_name: document.getElementById("u-display-name").value,
      password: document.getElementById("u-password").value,
      tier_id: tierVal ? Number(tierVal) : null,
      is_admin: document.getElementById("u-is-admin").checked,
    };
    if (!payload.email || !payload.display_name || payload.password.length < 6) {
      alert("Please fill in a valid email, display name, and a password of at least 6 characters.");
      return;
    }
    try {
      await apiFetch("/api/admin/users", { method: "POST", body: JSON.stringify(payload) });
      closeModal();
      loadUsers();
    } catch (err) {
      alert(err.message);
    }
  };
}

document.getElementById("new-user-btn").addEventListener("click", () => openUserModal());

// ---------- Tiers ----------
async function loadTiers() {
  tiersCache = await apiFetch("/api/admin/tiers");
  groupsCache = await apiFetch("/api/admin/groups");
  const tbody = document.querySelector("#tiers-table tbody");
  tbody.innerHTML = tiersCache
    .map((t) => {
      const caps = [
        t.can_view && "View",
        t.can_view_history && "History",
        t.can_manual_check && "Manual Check",
        t.can_customize && "Custom Layout",
      ]
        .filter(Boolean)
        .join(", ");
      const groupNames = t.group_ids.map((gid) => groupsCache.find((g) => g.id === gid)?.name).filter(Boolean).join(", ");
      return `
      <tr>
        <td>${t.name}${t.is_builtin ? " (Built-in)" : ""}</td>
        <td>${t.level}</td>
        <td>${caps}</td>
        <td>${groupNames || "—"}</td>
        <td>
          ${!t.is_builtin ? `<button data-act="edit" data-id="${t.id}">Edit</button><button data-act="delete" data-id="${t.id}">Delete</button>` : ""}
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
    <h3>${isNew ? "Add" : "Edit"} Permission Tier</h3>
    <label>Name <input id="t-name" value="${tier.name}" /></label>
    <label>Level <input id="t-level" type="number" value="${tier.level}" /></label>
    <label class="check-row"><input type="checkbox" id="t-view" ${tier.can_view ? "checked" : ""}/> Can view service status</label>
    <label class="check-row"><input type="checkbox" id="t-history" ${tier.can_view_history ? "checked" : ""}/> Can view history charts</label>
    <label class="check-row"><input type="checkbox" id="t-manual" ${tier.can_manual_check ? "checked" : ""}/> Can manually trigger checks</label>
    <label class="check-row"><input type="checkbox" id="t-custom" ${tier.can_customize ? "checked" : ""}/> Can customize dashboard layout</label>
    <label>Visible Service Groups
      <select id="t-groups" multiple size="4">
        ${groupsCache.map((g) => `<option value="${g.id}" ${tier.group_ids.includes(g.id) ? "selected" : ""}>${g.name}</option>`).join("")}
      </select>
    </label>
    <div class="modal-actions">
      <button class="btn ghost" id="cancel-btn">Cancel</button>
      <button class="btn" id="save-btn">Save</button>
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
  if (!confirm(`Are you sure you want to delete tier ${tier.name}?`)) return;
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
      (g) => `<tr><td>${g.name}</td><td>${g.description}</td><td><button data-id="${g.id}">Delete</button></td></tr>`
    )
    .join("");
  tbody.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Are you sure you want to delete this group? Services under it will also be affected.")) return;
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
        <td>${s.enabled ? "Yes" : "No"}</td>
        <td>
          <button data-act="check" data-id="${s.id}">Check Now</button>
          <button data-act="edit" data-id="${s.id}">Edit</button>
          <button data-act="delete" data-id="${s.id}">Delete</button>
        </td>
      </tr>`;
    })
    .join("");

  tbody.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const svc = servicesCache.find((s) => s.id === Number(btn.dataset.id));
      if (btn.dataset.act === "edit") openServiceModal(svc);
      else if (btn.dataset.act === "delete") {
        if (!confirm(`Are you sure you want to delete service ${svc.name}?`)) return;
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
    <h3>${isNew ? "Add" : "Edit"} Service</h3>
    <label>Name <input id="s-name" value="${svc.name}" /></label>
    <label>Description <input id="s-desc" value="${svc.description || ""}" /></label>
    <label>Group
      <select id="s-group">${groupsCache.map((g) => `<option value="${g.id}" ${g.id === svc.group_id ? "selected" : ""}>${g.name}</option>`).join("")}</select>
    </label>
    <label>Check Type
      <select id="s-type">
        <option value="http" ${svc.check_type === "http" ? "selected" : ""}>HTTP(S)</option>
        <option value="tcp" ${svc.check_type === "tcp" ? "selected" : ""}>TCP</option>
        <option value="ping" ${svc.check_type === "ping" ? "selected" : ""}>Ping</option>
      </select>
    </label>
    <label>Target (URL or host:port) <input id="s-target" value="${svc.target}" /></label>
    <label>Expected Status Code (HTTP) <input id="s-expected" type="number" value="${svc.expected_status}" /></label>
    <label>Keyword Match (optional) <input id="s-keyword" value="${svc.keyword || ""}" /></label>
    <label>Check Interval (seconds) <input id="s-interval" type="number" value="${svc.interval_sec}" /></label>
    <label>Timeout (seconds) <input id="s-timeout" type="number" value="${svc.timeout_sec}" /></label>
    <label>Failure Threshold (times) <input id="s-fail" type="number" value="${svc.fail_threshold}" /></label>
    <label>Link URL (optional) <input id="s-link" value="${svc.link_url || ""}" /></label>
    <label class="check-row"><input type="checkbox" id="s-enabled" ${svc.enabled ? "checked" : ""}/> Enabled</label>
    <div class="modal-actions">
      <button class="btn ghost" id="cancel-btn">Cancel</button>
      <button class="btn" id="save-btn">Save</button>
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
  alert("SMTP settings saved");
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
        <td>${c.enabled ? "Yes" : "No"}</td>
        <td><button data-act="edit" data-id="${c.id}">Edit</button><button data-act="delete" data-id="${c.id}">Delete</button></td>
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
    <h3>${isNew ? "Add" : "Edit"} Notification Channel</h3>
    <label>Name <input id="c-name" value="${channel.name}" /></label>
    <label>Type
      <select id="c-type">
        <option value="webhook" ${channel.type === "webhook" ? "selected" : ""}>Webhook</option>
        <option value="email" ${channel.type === "email" ? "selected" : ""}>Email</option>
      </select>
    </label>
    <label id="c-target-label">Target (Webhook URL or comma-separated email list) <input id="c-target" value="${channel.target}" /></label>
    <label class="check-row"><input type="checkbox" id="c-enabled" ${channel.enabled ? "checked" : ""}/> Enabled</label>
    <label>Triggering Service Groups
      <select id="c-groups" multiple size="4">
        ${groupsCache.map((g) => `<option value="${g.id}" ${channel.group_ids.includes(g.id) ? "selected" : ""}>${g.name}</option>`).join("")}
      </select>
    </label>
    <div class="modal-actions">
      <button class="btn ghost" id="cancel-btn">Cancel</button>
      <button class="btn" id="save-btn">Save</button>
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
  if (!confirm(`Are you sure you want to delete notification channel ${channel.name}?`)) return;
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
      (l) => `<tr><td>${new Date(asUtcIso(l.created_at)).toLocaleString("en-US", { hour12: false })}</td><td>${l.actor_id ?? "—"}</td><td>${l.action}</td><td>${l.target}</td><td>${l.detail}</td></tr>`
    )
    .join("");
}

// Backend sends naive UTC datetimes (no timezone suffix); mark them as UTC
// explicitly so the browser doesn't misinterpret them as local time.
function asUtcIso(iso) {
  return /[zZ]|[+-]\d{2}:\d{2}$/.test(iso) ? iso : iso + "Z";
}

async function init() {
  await loadTiers();
  await Promise.all([loadUsers(), loadGroups(), loadServices(), loadLogs(), loadSmtpSettings(), loadChannels()]);
}
init();
