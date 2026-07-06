async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = "An error occurred";
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch (e) {}
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  if (res.status === 204) return null;
  return res.json();
}

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("theme", theme);
}

(function initTheme() {
  const saved = localStorage.getItem("theme") || "light";
  applyTheme(saved);
})();

async function renderNav() {
  const nav = document.getElementById("topnav");
  if (!nav) return;
  try {
    const me = await apiFetch("/api/auth/me");
    let html = `<a href="/">Dashboard</a>`;
    if (me.is_admin) html += `<a href="/admin">Admin</a>`;
    html += `<span style="color:var(--muted);font-size:13px;">${me.display_name}</span>`;
    html += `<button id="nav-logout">Logout</button>`;
    nav.innerHTML = html;
    document.getElementById("nav-logout").onclick = async () => {
      await apiFetch("/api/auth/logout", { method: "POST" });
      window.location.href = "/login";
    };
    if (me.theme) applyTheme(me.theme);
  } catch (e) {
    nav.innerHTML = `<a href="/login">Login</a><a href="/register">Register</a>`;
  }
}

renderNav();
