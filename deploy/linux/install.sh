#!/usr/bin/env bash
# Native (non-Docker) deploy for Linux using systemd.
# Run as root: sudo ./deploy/linux/install.sh [/opt/dashboard-system]
set -euo pipefail

APP_DIR="${1:-/opt/dashboard-system}"
SERVICE_USER="dashboard"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

if [[ $EUID -ne 0 ]]; then
  echo "Must be run as root (use sudo)." >&2
  exit 1
fi

if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
fi

mkdir -p "$APP_DIR"
rsync -a --delete --exclude '.venv' --exclude '.git' --exclude 'dashboard.db' "$REPO_DIR"/ "$APP_DIR"/

if [[ ! -d "$APP_DIR/.venv" ]]; then
  python3 -m venv "$APP_DIR/.venv"
fi
"$APP_DIR/.venv/bin/pip" install --no-cache-dir -r "$APP_DIR/requirements.txt"

if [[ ! -f "$APP_DIR/.env" ]]; then
  cat > "$APP_DIR/.env" <<'EOF'
DASHBOARD_SECRET_KEY=change-me-in-prod
DASHBOARD_ADMIN_EMAIL=admin@example.com
DASHBOARD_ADMIN_PASSWORD=admin1234
DASHBOARD_DB_PATH=/opt/dashboard-system/dashboard.db
EOF
  echo "Created $APP_DIR/.env with defaults — edit it (especially DASHBOARD_SECRET_KEY) before starting."
fi

chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_DIR"

cp "$REPO_DIR/deploy/linux/dashboard.service" /etc/systemd/system/dashboard.service
sed -i "s#/opt/dashboard-system#$APP_DIR#g" /etc/systemd/system/dashboard.service

systemctl daemon-reload
systemctl enable --now dashboard.service

echo "Installed. Check status with: systemctl status dashboard.service"
echo "Logs: journalctl -u dashboard.service -f"
