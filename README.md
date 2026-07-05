# 服務監控 Dashboard

## 本機啟動方式

```bash
./.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```

開啟 http://127.0.0.1:8000

## Docker 部署

```bash
docker compose up -d --build
```

開啟 http://localhost:8000。資料庫檔案會存在 named volume `dashboard-data`（掛載於容器內 `/app/data`），重建容器不會遺失資料。

環境變數（可透過 `.env` 檔或 shell 匯出後再執行 `docker compose up`）：

| 變數 | 說明 | 預設值 |
|------|------|--------|
| `DASHBOARD_SECRET_KEY` | JWT 簽章密鑰，**正式環境務必更換** | `change-me-in-prod` |
| `DASHBOARD_ADMIN_EMAIL` | 初始管理員帳號（僅資料庫無 Admin 時生效） | `admin@example.com` |
| `DASHBOARD_ADMIN_PASSWORD` | 初始管理員密碼 | `admin1234` |

若要改用 PostgreSQL：取消 `docker-compose.yml` 中 `db` 服務與 `postgres-data` volume 的註解，並設定 `DASHBOARD_DATABASE_URL=postgresql+asyncpg://dashboard:dashboard@db:5432/dashboard`（需另外安裝 `asyncpg`）。

## 原生部署（非 Docker）

### Linux（systemd）

```bash
sudo ./deploy/linux/install.sh /opt/dashboard-system
```

會建立 `dashboard` 系統使用者、複製專案到指定目錄、建立虛擬環境並安裝相依套件、產生 `.env`（記得修改 `DASHBOARD_SECRET_KEY`），並註冊/啟動 `dashboard.service`（systemd）。

```bash
systemctl status dashboard.service   # 查看狀態
journalctl -u dashboard.service -f   # 查看即時日誌
```

### Windows

本機手動啟動（前景執行）：

```powershell
./deploy/windows/start.ps1 -Port 8000
```

安裝為 Windows 服務（背景常駐，需先安裝 [NSSM](https://nssm.cc/) 並以系統管理員身分執行 PowerShell）：

```powershell
./deploy/windows/install-service.ps1 -NssmPath C:\tools\nssm.exe
```

會建立虛擬環境、安裝相依套件、產生 `.env.ps1`（記得修改 `DASHBOARD_SECRET_KEY`），並註冊/啟動名為 `DashboardSystem` 的 Windows 服務。管理服務：

```powershell
nssm status DashboardSystem
nssm stop DashboardSystem
nssm remove DashboardSystem confirm
```

## 預設管理員帳號

- Email: `admin@example.com`
- 密碼: `admin1234`

可用環境變數 `DASHBOARD_ADMIN_EMAIL` / `DASHBOARD_ADMIN_PASSWORD` 覆寫（僅在資料庫尚無任何 Admin 帳號時生效）。

## 已完成功能

- 帳號註冊 / 登入 / 登出（JWT + HttpOnly cookie，5 次失敗鎖定 15 分鐘）
- 權限階層（可自訂能力開關）+ 服務群組 授權矩陣
- Admin：使用者核准/停用/刪除/重設密碼/指派階層、階層 CRUD、群組 CRUD、服務 CRUD、稽核紀錄
- 監控引擎：APScheduler 每 10 秒巡檢到期服務，支援 HTTP / TCP / Ping，記錄歷史與狀態變化事件
- 使用者 Dashboard：卡片式版面、狀態燈、24h uptime、回應時間、編輯模式（顯示/隱藏、拖拉排序）、亮暗主題、24h 歷史趨勢圖表
- WebSocket 即時狀態推播（`/ws/status`，依使用者可見群組過濾），30 秒 polling 作為斷線退化方案
- 通知系統：服務狀態變化（如 up→down、down→up）時觸發 Email（SMTP）與/或 Webhook 通知，可依服務群組綁定不同通知管道
- Docker 部署：`Dockerfile` + `docker-compose.yml`，資料庫存於 named volume 持久化

## 尚未實作 / 已知限制

- LINE Notify 等其他通知管道
- SMTP 密碼目前明碼存於資料庫，正式環境建議改為加密儲存或改用密鑰管理服務
- 卡片自訂尺寸（1x1/2x1/2x2）與自訂分區（Section）
- 本機開發環境未安裝 Docker，`docker-compose.yml` / `Dockerfile` 已撰寫但尚未實機建置驗證，正式部署前請先跑一次 `docker compose up --build` 確認
