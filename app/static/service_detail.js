const STATUS_LABEL = { up: "Up", down: "Down", degraded: "Degraded", unknown: "Unknown" };

function fmtTime(iso) {
  if (!iso) return "Not checked yet";
  return new Date(asUtcIso(iso)).toLocaleString("en-US", { hour12: false });
}

// Backend sends naive UTC datetimes (no timezone suffix); mark them as UTC
// explicitly so the browser doesn't misinterpret them as local time.
function asUtcIso(iso) {
  return /[zZ]|[+-]\d{2}:\d{2}$/.test(iso) ? iso : iso + "Z";
}

async function loadServiceDetail() {
  const el = document.getElementById("service-detail");
  let s;
  try {
    s = await apiFetch(`/api/services/${window.SERVICE_ID}`);
  } catch (e) {
    el.innerHTML = `<p>Failed to load service data: ${e.message}</p>`;
    return;
  }

  const uptime = s.uptime_24h === null || s.uptime_24h === undefined ? "—" : `${s.uptime_24h}%`;

  el.innerHTML = `
    <div class="detail-head">
      <h2>${s.name}</h2>
      <span class="status-dot status-${s.current_status}" title="${STATUS_LABEL[s.current_status] || s.current_status}"></span>
    </div>
    <div class="group-tag">${s.group_name || ""}</div>
    <p class="detail-desc">${s.description || "(No description)"}</p>
    <div class="detail-grid">
      <div><span class="label">Current Status</span><span>${STATUS_LABEL[s.current_status] || s.current_status}</span></div>
      <div><span class="label">24h Uptime</span><span>${uptime}</span></div>
      <div><span class="label">Last Response Time</span><span>${s.last_response_ms ?? "—"} ms</span></div>
      <div><span class="label">Last Checked At</span><span>${fmtTime(s.last_checked_at)}</span></div>
      <div><span class="label">Check Type</span><span>${s.check_type}</span></div>
      <div><span class="label">Check Interval</span><span>${s.interval_sec} sec</span></div>
      ${s.target ? `<div><span class="label">Target</span><span>${s.target}</span></div>` : ""}
    </div>
    ${s.link_url ? `<a class="btn" href="${s.link_url}" target="_blank" rel="noopener">Open Service Link ↗</a>` : ""}
  `;
}

loadServiceDetail();
