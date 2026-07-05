const STATUS_LABEL = { up: "正常", down: "異常", degraded: "降級", unknown: "未知" };

function fmtTime(iso) {
  if (!iso) return "尚未檢測";
  return new Date(iso).toLocaleString("zh-TW", { hour12: false });
}

async function loadServiceDetail() {
  const el = document.getElementById("service-detail");
  let s;
  try {
    s = await apiFetch(`/api/services/${window.SERVICE_ID}`);
  } catch (e) {
    el.innerHTML = `<p>無法載入服務資料：${e.message}</p>`;
    return;
  }

  const uptime = s.uptime_24h === null || s.uptime_24h === undefined ? "—" : `${s.uptime_24h}%`;

  el.innerHTML = `
    <div class="detail-head">
      <h2>${s.name}</h2>
      <span class="status-dot status-${s.current_status}" title="${STATUS_LABEL[s.current_status] || s.current_status}"></span>
    </div>
    <div class="group-tag">${s.group_name || ""}</div>
    <p class="detail-desc">${s.description || "（無說明）"}</p>
    <div class="detail-grid">
      <div><span class="label">目前狀態</span><span>${STATUS_LABEL[s.current_status] || s.current_status}</span></div>
      <div><span class="label">24h Uptime</span><span>${uptime}</span></div>
      <div><span class="label">最近回應時間</span><span>${s.last_response_ms ?? "—"} ms</span></div>
      <div><span class="label">最近檢測時間</span><span>${fmtTime(s.last_checked_at)}</span></div>
      <div><span class="label">檢測類型</span><span>${s.check_type}</span></div>
      <div><span class="label">檢測間隔</span><span>${s.interval_sec} 秒</span></div>
      ${s.target ? `<div><span class="label">目標</span><span>${s.target}</span></div>` : ""}
    </div>
    ${s.link_url ? `<a class="btn" href="${s.link_url}" target="_blank" rel="noopener">開啟服務連結 ↗</a>` : ""}
  `;
}

loadServiceDetail();
