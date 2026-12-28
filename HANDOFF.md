# DoorKnock 開發交接

**2026-12-28 暫停於 Round 8.2；已完成原 Windows checkout 嘅備份及 Git 對齊。下一次先核對版本同執行環境。** Round 8.3 仍然係建議，未開始開發。呢份文件適用於 ORCA、Codex 或其他可以讀取專案嘅開發工具。未實測 ORCA 嘅權限、模型切換或自動載入規則。

## 01　先確認你打開緊邊一份

| 位置 | 交接時核實嘅狀態 |
| --- | --- |
| Round 8.2 功能基準 | `2f397cfba04ead9b14c1afe03cb27a362a523004`；後續 handoff commit 只改文件。 |
| 上一個發布點 | Rounds 7.5–8.1 |
| 原 Windows 工作目錄 | 之前 HEAD 同快取停喺 `5100b13`；2026-12-28 備份後 fetch，核實只剩九份文件差異，再以 mixed reset 對齊 `2f397cf`（不改工作檔案）。 |
| 整理文件之前 | 17 個修改、8 個未追蹤檔案對應已發布嘅兩個 commit。按 Git 換行規則核對，全數 240 個版本檔案組成嘅 tree 為 `02e98a1c400b9cdb7b575bba556303c4a2f5e4b7`，同 GitHub 相同。 |
| 今次整理 | 只提交九份 handoff Markdown 文件；原本 25 項功能差異早已發布。備份 53,668 個檔案，7,590 個工作及私人檔案 SHA-256 核對一致。 |

**唔好直接對原目錄做 pull、reset、clean 或全數 commit。** 舊 HEAD 會令已經發布嘅內容再次顯示為本機改動。快取顯示 0/0 時，實際遠端仍可能領先。

### 建議接手方法

1. 保留原目錄同已有備份。想先睇設計，可以直接打開交接包內嘅文件。壓縮包冇 Git 歷史，唔適合用嚟判斷分支狀態。
2. 要繼續開發，喺有 GitHub 權限嘅環境，將 原始碼庫 clone 到**另一個空目錄**。開專案根目錄，先讀 [AGENTS.md](AGENTS.md)。如果遠端已經有更新，保留新版本，先睇更新內容。
3. 喺新 checkout 執行下列唯讀檢查。確認工作目錄乾淨，並核對 HEAD 同遠端。如果 `live` 係 `unavailable`，記錄為未核實。
4. 今次交接文件已納入交接 commit；新 checkout 用遠端 main 嘅正式版本，不需要再套用舊交接包補丁。若缺少文件或遇到衝突，先逐項比較，唔好覆蓋其他人嘅改動。
5. 完成環境驗收前只用合成資料。開發目錄唔需要私人履歷、電郵、申請紀錄或 API key。要恢復個人使用時，再獨立處理私人資料。

```powershell
git rev-parse --show-toplevel
git status --short --branch
git log -3 --oneline
git rev-parse 'HEAD^{tree}'
python backend/scripts/preflight.py --live
```

## 02　文件索引

| 想做嘅事 | 先讀 |
| --- | --- |
| 了解產品、安裝同啟動 | [README](README.md) · [繁中環境指南](docs/prerequisites-ZH.md) · [英文及可選整合](docs/prerequisites.md) |
| 確認 Agent 可做嘅操作 | [AGENTS.md](AGENTS.md) · [任務流程與核准界線](workflow.md) |
| 查閱已發布功能同已知限制 | [開發紀錄](docs/development-log.md) · [發展路線](docs/roadmap.md) |
| 搬移或隔離私人資料 | [系統與資料分隔](docs/code-data-separation.md) · [履歷證據格式](docs/evidence-schema.md) |
| 處理填表、回覆同面試 | [ATS 表單操作](docs/apply.md) · [跟進規則](docs/cadence.md) · [面試交接](workflow.md#interview-preparation-and-feedback) |
| 修改介面 | [前端指南](frontend/README.md) · [前端測試](frontend/tests/) |
| 理解設計取捨 | [產品理念（中文版）](docs/philosophy-ZH.md) · [English](docs/philosophy.md) |

`.agents/skills/` 有 10 個 DoorKnock 工作流程，`.agents/plugins/doorknock-agents/agents/` 有 4 份專項審核指引。新平台未必自動載入。按 [任務對照表](AGENTS.md#route-by-user-intent) 讀相關文件，唔需要將整個資料夾加入每次對話。舊填表指引如有出入，以 [現行 CLI 規則](docs/apply.md#answer-memory-and-multi-page-forms) 為準。

## 03　程式入口同資料流

| 功能 | 主要入口 | 目前界線 |
| --- | --- | --- |
| 服務同儲存 | [FastAPI](backend/app/main.py) · [SQLite](backend/app/database.py) · [schema](backend/app/schema.sql) | 啟動會初始化資料庫、處理中斷嘅研究工作同開啟排程檢查。只想檢視時先唔好啟動服務。 |
| 今日計劃 | [Dashboard](frontend/src/components/DashboardView.tsx) · [排序](backend/app/services/daily_plan.py) · [聊天用 CLI](backend/scripts/daily_plan.py) | 優先顯示準備期內嘅面試及評估，再排跟進同已儲存職位。CLI 另列快取推薦。 |
| 發掘職位 | [收件匣](backend/app/services/discovery_inbox.py) · [來源](backend/app/services/job_sources.py) · [篩選](backend/app/services/discovery_review.py) | 首次發現日期同刊登日期分開。最多五個推薦，仍需核實職位有效性及州份資格。 |
| 申請準備 | [準備檢查](backend/app/services/readiness.py) · [文件版本](backend/app/services/submission.py) · [表單](backend/app/apply.py) | 選定文件版本與職位綁定。填寫、上傳、提交係分開嘅授權。 |
| 文件製作 | [證據](backend/app/evidence_schema.py) · [編譯](backend/app/tailor/compiler.py) · [驗證](backend/app/tailor/validation.py) | 履歷同求職信各自保留歷史版本。職位要求唔能夠當作候選人經驗。 |
| 跟進同面試 | [時間線](backend/app/services/cadence.py) · [面試摘要](backend/app/services/interview.py) · [分析](backend/app/services/analytics.py) | 草稿、練習、時間過去都唔會證明真實申請進度。 |

## 04　新平台驗收

**建議先用兩個模型做同一個小型驗收。** 一個負責提出方案，另一個只讀檢查差異、證據同測試。每次只由一方修改檔案。兩邊交接時報告分支、HEAD、未提交改動、實際執行過嘅指令、失敗原因同下一步。唔好假設兩個模型共享對話或檔案。

- [ ] 先確認係本機定雲端、目前專案根目錄同實際權限。確認工具點處理索引及上傳，未確認之前只開乾淨程式碼目錄。
- [ ] 按 [安裝指南](docs/prerequisites-ZH.md) 建立環境，依次完成前端 build、前端測試、後端測試。瀏覽器測試期間保持 build 不變。
- [ ] 確認兩個模型都讀到同一個 HEAD，同樣識別私人目錄同禁止操作。如果只得一個模型，照樣可以完成基本驗收。
- [ ] 用合成資料測試一條完整路徑，包括職位去重、準備申請、預覽文件、取消。檢查冇外部提交，亦冇改動正式申請資料。
- [ ] 喺允許連線嘅環境核實來源。確認成功、空結果同連線失敗能清楚區分。未確認前保留每日搜尋關閉。

### 上次已驗證同仍未驗證

Round 8.2 最終有 545 項後端、62 項前端測試通過，production build 成功。曾經有一次瀏覽器檢查喺同時重建前端期間逾時，固定 build 後 375 同 1280 像素重測通過。兩個依賴棄用警告同約 511 kB 主套件提示仍然存在。

| 項目 | 暫停時狀態 | 下次驗收條件 |
| --- | --- | --- |
| HiringCafe | ChatGPT 公開搜尋交接測過。5 個連結重播兩次，維持 5 個職位、2 個推薦，冇新增申請。 | 另測本機直連。樣本數量只反映當次測試，唔係成功率。 |
| 僱主來源 | 受限環境對 Greenhouse、Lever、Ashby 同 HiringCafe 都無法解析網域。 | 用公開樣本測試，再核實實際設定嘅僱主。確認重試只處理失敗來源。 |
| 自動填表 | Chrome 合成表單通過。Edge 啟動失敗，真實 Workday 仲未驗收。 | 用獲准嘅測試表單核實多頁、動態選項、取消同附件讀回。保留人工提交。 |
| 面試教練 | 模擬交接、跳題同回饋刷新通過。 | 用同一個合成職位完成真實對話測試，核實只保存簡短摘要。 |

## 05　重新開始時嘅第一段指令

> DoorKnock 暫停喺 Round 8.2。請先做唯讀接手檢查。讀 HANDOFF.md、AGENTS.md、docs/roadmap.md 同 docs/development-log.md。核對工作目錄、分支、HEAD、遠端、未提交及未追蹤檔案，分清已發布內容同本機文件更新。列出已核實同未核實事項。唔好重置 Git、改程式、連接私人帳戶、啟動排程、更新求職紀錄或提交申請。先交一份驗收結果同下一個最小改動建議。

**建議優先次序**　先完成環境驗收，再用一個合成職位驗證 Round 8.3 申請準備。衡量每份申請要重複回答幾多問題、要手動修正幾多欄位，以及有冇揀錯文件。詳細取捨見 [Roadmap](docs/roadmap.md#restart-priorities)。
