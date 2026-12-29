# DoorKnock 系統前置需求與相依服務 (Prerequisites & Infrastructure)

本文檔記錄 DoorKnock 系統運作之前置需求、核心相依工具與 Model Context Protocol (MCP) 伺服器配置。

---

## 1. 核心環境

- 使用乾淨嘅 Git checkout，保留原本嘅私人資料目錄。先讀 [AGENTS.md](../AGENTS.md)。
- Python 要求 3.11 以上。交接時 Windows 安裝咗 Python 3.12.13、uv 0.12.13、Node 22.22.2、npm 10.9.7。建議用同一版 Node，前端測試會直接執行 TypeScript。Typst 由 Python 鎖定檔管理。
- GitHub MCP、LinkedIn MCP、Go 同 Sepia 均屬可選整合。基本 build 同合成測試唔需要登入私人帳戶。需要 AI 功能時先設定 Gemini 或 Codex CLI。
- 下文係過往整合配置。換平台後先檢查實際可用工具同權限，唔好假定 ORCA 會讀取 VS Code 設定。

## 2. Optional Sepia Agent Skill

DoorKnock does not bundle or copy the third-party Sepia skills. If you want Sepia-assisted writing workflows, install the complete package from the [upstream Sepia repository](https://github.com/Nanako0129/sepia) and follow its current installation and license instructions. The upstream project is MIT licensed ([license](https://github.com/Nanako0129/sepia/blob/main/LICENSE)).

For Codex CLI, the upstream currently documents:

```sh
codex plugin marketplace add Nanako0129/sepia
codex plugin add sepia@sepia
```

For agents supported by the Skills CLI, the upstream also documents:

```sh
npx skills add Nanako0129/sepia -g
```

Install the complete package rather than an individual wrapper; the operation-specific entries depend on the canonical Sepia skill. Check the upstream README for updates and instructions for other agents.

---

## 3. LinkedIn MCP 伺服器 (`linkedin-mcp-server`)

> **倉庫來源**：[stickerdaniel/linkedin-mcp-server](https://github.com/stickerdaniel/linkedin-mcp-server)
>
> **配置位置**：`~/.gemini/config/mcp_config.json`（亦支援 `.vscode/mcp.json`）

### 3.1 伺服器配置（原生 uvx 推薦模式）
```json
"linkedin-mcp-server": {
  "command": "uvx",
  "args": [
    "mcp-server-linkedin@latest"
  ],
  "env": {
    "UV_HTTP_TIMEOUT": "300",
    "PYTHONIOENCODING": "utf-8"
  }
}
```

### 3.2 角色與功能 (辨門 & 叩門)
- **人脈與決策者偵察**：`search_people`, `get_person_profile`, `get_company_profile`, `get_company_employees`, `get_company_posts` 等 19 個專用工具。
- **真實掛鉤提取**：從主管或同儕近期貼文提取真實技術挑戰，作為冷接觸 (Cold Outreach) 的破冰依據。

### 3.3 運行前置要件與注意事項
1. **原生 uvx 執行優勢**：
   - 相比 Docker 容器模式，原生 `uvx` 直接共用宿主機使用者的持久化 Profile（`~/.linkedin-mcp/profile`），大幅降低容器啟動開銷與 Windows 容器卡滯風險。
   - 第一次執行會自動在背景下載 Patchright Chromium（安裝於 `~/.linkedin-mcp/patchright-browsers`）。
2. **認證狀態檢查與登入**：
   - 檢查登入狀態：
     ```powershell
     $env:PYTHONIOENCODING="utf-8"; uvx mcp-server-linkedin@latest --status
     ```
   - 若尚未登入或 Cookie 失效，可開啟瀏覽器進行互動登入：
     ```powershell
     uvx mcp-server-linkedin@latest --login
     ```
   - 亦可直接從日常瀏覽器匯入現有 Session：
     ```powershell
     uvx mcp-server-linkedin@latest --import-from-browser auto
     ```
3. **安全防線 (Fail-Closed)**：
   - 嚴禁自動發送未經確認的訊息或好友申請；所有訊息必須先生成草稿經使用者確認。

---

## 4. 可選 GitHub MCP 整合

接手時可以先用 Git 檢查版本。如果新平台需要 GitHub 整合，先睇 [上游專案](https://github.com/github/github-mcp-server) 同 [現有編輯器設定](../.vscode/mcp.json)，再核實實際支援嘅工具同權限。唔好假定新平台會讀取 VS Code 設定。

唯讀交接只需要相關倉庫嘅讀取權限。憑證留喺可信任嘅憑證管理工具，唔好將 token 印到終端紀錄、貼入對話或寫入受 Git 追蹤嘅設定檔。發布需要另外授權。

## 5. 候選人單一事實來源 (Strict Truth Anchor)

DoorKnock 嚴格貫徹「零捏造 (Anti-Hallucination)」準則，所有文書生成必須百分之百錨定於本地事實：

1. **`workspace/master_evidence/master_evidence.yaml`**：
   - 候選人的證據紀錄，包含已核實的經歷、專案、教育、技能及相關主張。
2. **`workspace/profile.yaml`**：
   - 由使用者提供、只供本機使用的候選人身份、聯絡資料及其他個人檔案欄位。

---

## 6. 新環境驗收

喺乾淨嘅開發目錄根層執行以下 PowerShell 指令。瀏覽器測試需要 Chrome。先完成 build，測試期間唔好重建前端。

```powershell
uv sync --locked --extra dev
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend test
uv run pytest tests
```

Windows 快取權限有問題時，參考 [前端驗收指南](../frontend/README.md)。乾淨環境缺少私人比對資料時，部分私隱測試可能會跳過。要記錄跳過原因，唔需要為此複製真實資料。

要啟動程式，請先確認資料庫位置同排程設定，再參考 [本機啟動指南](../README.md#run-it-locally)。
