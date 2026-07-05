# 服務監控 Dashboard 系統 — 規格書 (v0.1 草案)

## 1. 系統概述

一套 Web 版服務狀態監控平台。系統定期探測（health check）所有已註冊的外部/內部服務，並以美觀、可自訂排版的 Dashboard 呈現即時狀態。使用者依權限只能看到被授權的服務；Admin 負責服務管理與帳號權限管理。

## 2. 角色與權限

採「權限階層 (Permission Tier) + 服務群組」雙層模型：

**權限階層（可由 Admin 自訂增減）**：
- 系統內建 `Admin` 與 `Guest`，其餘階層由 Admin 自由建立與命名（例如：主管、工程師、外包、唯讀）。
- 每個階層有一個等級數值 (level)，並可設定能力開關：
  - `can_view`：檢視服務狀態（基本能力）
  - `can_view_history`：檢視歷史圖表 / uptime 統計
  - `can_manual_check`：手動觸發檢測
  - `can_customize`：自訂 Dashboard 版面
- Admin 將每位使用者指派到一個階層；階層異動即時生效。

**服務可見範圍**：
- 服務以「服務群組 (Service Group)」為授權單位（例如：核心系統、內部工具、對外 API）。
- 每個階層對應可見的群組集合（階層 × 群組授權矩陣），Admin 可另外對個別使用者加掛額外群組。
- Admin 預設可見全部服務。

| 角色 | 權限 |
|------|------|
| 訪客 (Guest) | 只能看到登入/註冊頁 |
| 自訂階層使用者 | 依所屬階層的能力開關與群組授權 |
| 管理員 (Admin) | 使用者管理（核准/停用/刪除/重設密碼）、階層管理與指派、服務與群組 CRUD、全域設定 |

## 3. 功能需求

### 3.1 帳號系統
- **註冊**：Email + 密碼（bcrypt 雜湊），註冊後狀態為「待審核」，需 Admin 核准並指派權限階層後才能登入（不需 Email 驗證）。
- **登入/登出**：Session 或 JWT；連續失敗 5 次鎖定 15 分鐘。
- **個人設定**：修改顯示名稱、密碼、佈景主題（亮/暗）。

### 3.2 Admin — 使用者管理
- 使用者列表（搜尋、篩選狀態/角色）。
- 核准/停用/刪除帳號、重設密碼。
- **階層管理**：建立/編輯/刪除權限階層，設定各階層的能力開關與可見服務群組（授權矩陣）。
- 指派使用者至階層，並可對個別使用者加掛額外群組授權。

### 3.3 Admin — 服務管理
- 新增/編輯/刪除受監控服務，欄位：
  - 名稱、描述、圖示（可上傳或選內建 icon）、所屬群組
  - 檢測類型：`HTTP(S)`（URL、預期狀態碼、關鍵字比對）、`TCP`（host:port）、`Ping (ICMP)`
  - 檢測間隔（預設 60 秒）、逾時（預設 5 秒）、連續失敗幾次才判定 DOWN（預設 2 次）
  - 服務連結 URL（卡片點擊可開啟該服務）
- 手動立即檢測按鈕。

### 3.4 監控引擎
- 背景排程依各服務間隔執行檢測，記錄：狀態（UP / DOWN / DEGRADED / UNKNOWN）、回應時間、時間戳。
- 保留歷史紀錄（預設 30 天，可設定），供 uptime % 與回應時間圖表使用。
- 狀態變化事件記錄（何時 UP→DOWN、DOWN→UP）。
- （二期）通知：Email / Webhook / LINE Notify。

### 3.5 使用者 Dashboard
- **服務卡片**：顯示名稱、圖示、即時狀態燈（綠/紅/黃/灰）、回應時間、24h uptime %、迷你趨勢圖（sparkline）；點擊展開詳細歷史圖表。
- **自訂清單**：使用者可從被授權的服務中勾選要顯示哪些（預設全顯示）。
- **自訂版面（編輯模式）**：
  - 拖拉排序、調整卡片大小（1x1 / 2x1 / 2x2 網格）
  - 可建立分區（Section）並命名，例如「正式環境」、「測試環境」
  - 卡片樣式選項：精簡/標準/詳細三種密度
  - 版面設定存於個人帳號，跨裝置同步
- 自動輪詢更新（WebSocket 或每 30 秒 polling），無需手動重整。
- 頂部總覽列：全部/正常/異常 服務數量統計。

### 3.6 UI / 視覺
- 響應式設計（桌機、平板、手機）。
- 亮色/暗色主題切換。
- 現代化風格：卡片式版面、柔和陰影、狀態色彩一致（綠 #22c55e、紅 #ef4444、黃 #f59e0b、灰 #9ca3af）。
- 前端框架建議：Vue 3 + Tailwind CSS（或 React，見第 5 節）。

## 4. 資料模型（核心表）

```
users(id, email, password_hash, display_name, tier_id, is_admin, status, theme, created_at)
permission_tiers(id, name, level, can_view, can_view_history, can_manual_check,
                 can_customize, is_builtin)
service_groups(id, name, description)
tier_group_map(tier_id, group_id)        -- 階層 × 群組授權矩陣
user_group_map(user_id, group_id)        -- 個別使用者額外加掛的群組
services(id, group_id, name, description, icon, check_type, target, expected_status,
         keyword, interval_sec, timeout_sec, fail_threshold, link_url, enabled, sort_order)
check_results(id, service_id, status, response_ms, checked_at)   -- 定期清理
status_events(id, service_id, from_status, to_status, occurred_at)
dashboard_layouts(id, user_id, layout_json, updated_at)          -- 卡片位置/大小/分區
audit_logs(id, actor_id, action, target, detail, created_at)     -- Admin 操作稽核
```

## 5. 技術架構（建議）

- **後端**：Python — FastAPI + SQLAlchemy + APScheduler（監控排程）
- **資料庫**：開發用 SQLite，正式建議 PostgreSQL
- **前端**：Vue 3 + Vite + Tailwind CSS + Chart.js；拖拉版面用 gridstack.js
- **即時更新**：WebSocket（FastAPI 原生支援），退化方案 polling
- **驗證**：JWT（HttpOnly cookie）
- **部署**：Docker Compose（app + db）

## 6. API 概要

```
POST /api/auth/register | login | logout
GET  /api/me                      個人資料 / PUT 更新
GET  /api/services                依權限回傳服務+最新狀態
GET  /api/services/{id}/history   歷史紀錄（圖表用）
POST /api/services/{id}/check     手動檢測
GET/PUT /api/dashboard/layout     個人版面設定
--- Admin ---
CRUD /api/admin/users, /api/admin/services, /api/admin/groups, /api/admin/tiers
POST /api/admin/users/{id}/approve | reset-password
GET  /api/admin/audit-logs
WS   /ws/status                   狀態即時推播
```

## 7. 非功能需求

- 單機支援監控 200+ 服務、間隔最短 10 秒。
- 頁面首次載入 < 2 秒；狀態更新延遲 < 5 秒。
- 密碼雜湊 bcrypt；所有 Admin 操作寫入 audit log；API 全面權限檢查（後端為準，非只靠前端隱藏）。

## 8. 開發階段建議

1. **Phase 1（MVP）**：帳號/登入、Admin 服務 CRUD、HTTP 檢測、基本 Dashboard（固定版面）
2. **Phase 2**：群組權限、自訂清單與拖拉版面、TCP/Ping 檢測、歷史圖表、暗色主題
3. **Phase 3**：WebSocket 即時推播、通知（Email/Webhook）、audit log 介面、Docker 部署

## 9. 已確認決策與待決事項

已確認（2026-07-05）：
1. 註冊不需 Email 驗證，由 Admin 核准。
2. 監控數量未定 → 架構按 200+ 服務規模設計，保留彈性。
3. 需要更細角色 → 採 Admin 可自訂的「權限階層」模型（見第 2 節）。

待決：
- 部署環境（Windows / Linux / Docker）暫時擱置；開發期以本機 SQLite + uvicorn 為準，不影響後續選擇。
