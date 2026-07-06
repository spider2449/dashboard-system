import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# When containerized, DASHBOARD_DB_PATH can point to a mounted persistent volume (e.g. /app/data/dashboard.db)
DB_PATH = Path(os.environ.get("DASHBOARD_DB_PATH", str(BASE_DIR / "dashboard.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.environ.get("DASHBOARD_DATABASE_URL", f"sqlite+aiosqlite:///{DB_PATH}")

SECRET_KEY = os.environ.get("DASHBOARD_SECRET_KEY", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 12

# Monitoring engine
DEFAULT_CHECK_INTERVAL_SEC = 60
DEFAULT_CHECK_TIMEOUT_SEC = 5
DEFAULT_FAIL_THRESHOLD = 2
HISTORY_RETENTION_DAYS = 30

LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_MINUTES = 15
