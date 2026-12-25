# number-dna-analyze
基於易經數字學的數字DNA分析器，能解讀數字能量並推薦幸運數字組合。商管程式設計期末專案。

# 數字DNA分析器

## 專案簡介

數字DNA分析器是一個基於易經數字學原理開發的應用程式，旨在透過分析數字組合的能量特性，幫助使用者了解數字背後的意義，並為使用者推薦最佳的數字組合。

本應用程式支持多種輸入方式，包括姓名、身分證字號、生日、手機號碼、車牌等，並提供詳細的八大磁場分析結果。

## 主要功能

- **數字能量分析**：分析輸入的數字序列的基本能量特質
- **八大磁場分析**：基於易經數字學分析八大磁場（伏位、生氣、天醫、延年、絕命、禍害、五鬼、六煞）
- **姓名數字轉換**：將中文姓名依康熙筆劃轉換為對應的數字能量
- **時段**：身分證與姓名的人生階段、手機號碼每週的磁場，以及伏位延續了哪個磁場
- **本命解讀**：由身分證字號判斷本命型，列出符合的個性、天賦、創業、工作與感情組合
- **幸運數字推薦**：排出能化解凶星的組合，並標示每一組還剩下哪些凶星
- **能量視覺化**：以長條圖呈現各磁場計數與吉/凶能量占比
- **歷史紀錄**：自動保存在瀏覽器，可隨時點選回顧、刪除、匯出與匯入

## 執行方式

第一次使用先建立環境並安裝套件（需 Python 3.9 以上），之後只要執行 `04_start`：

| 腳本（`.bat`／`.sh`） | 內容 |
|---|---|
| `01_create_env` | 建立虛擬環境 `venv` |
| `02_switch_env` | 在目前的終端機切換到 `venv` |
| `03_install_dependency` | 安裝 `requirements.txt` |
| `04_start` | 啟動網頁介面，可接參數，例如 `04_start --port 9000` |
| `05_test` | 執行測試 |

```
py main.py                    # 自動開啟 http://localhost:8765
py main.py --port 9000        # 指定埠
py main.py --host 0.0.0.0     # 讓同一個 Wi-Fi 的手機也能連線
py main.py --no-browser       # 不要自動開啟瀏覽器
```

（macOS / Linux 將 `py` 改為 `python3`。）

預設只有本機能連線。加上 `--host 0.0.0.0` 後，同一個區網的裝置都能使用，各自只看得到自己的
紀錄；但連線沒有加密，輸入的姓名、身分證等個資可能被同一個網路的人看到，請只在信任的網路使用。

## 檔案結構

原始碼集中在 `number_dna/` 套件，模組之間以 `from number_dna.xxx import ...` 匯入；外層只留
進入點 `main.py` 與執行期讀寫的 `logs/`、`resources/`。

| 檔案 | 內容 |
|---|---|
| `main.py` | 主進入點：解析參數並啟動網頁 |
| `number_dna/analyze_app.py` | 網頁介面：頁面、JSON API 與伺服器（標準庫 `http.server`），可單獨啟動 |
| `number_dna/static/` | 網頁的 CSS／JS／圖示，其中 `store.js` 負責歷史紀錄與設定 |
| `number_dna/analysis.py` | 完整的分析流程 |
| `number_dna/field_analyzer.py` | 輸入 → 數對 → 磁場 |
| `number_dna/number_analyzer.py` | 磁場計數與化解規則 |
| `number_dna/interpretation.py` | 時段、伏位的延續、本命型與組合 |
| `number_dna/recommendation_engine.py` | 磁場計數 → 幸運數字 |
| `number_dna/rules.py` | 讀取並檢查 `resources/rules/` 的規則 |
| `number_dna/models.py` | 資料模型：輸入、分析結果 |
| `number_dna/validators.py` | 輸入與生成條件的檢查 |
| `number_dna/log_provider.py` | log：格式、每日輪替、各部分的 logger |
| `number_dna/config.py`、`config.yml` | 程式設定 |
| `number_dna/paths.py` | 共用路徑常數 |
| `number_dna/webutil.py` | 網頁用的小工具 |
| `resources/` | 規則檔 `rules/`、筆劃檔 `characters.txt` 與康熙筆劃修正 `kangxi_strokes.txt` |
| `tests/` | 測試 |

## 分析規則

規則出自《好命DNA》，各檔案內註明頁碼：

| 檔案 | 內容 | 修改後 |
|---|---|---|
| `resources/rules/field_rules.json` | 八大磁場的數對、強度、解讀文字、凶星的化解方式 | 重新啟動即生效 |
| `resources/rules/profile_rules.json` | 本命組合的解讀，例如 `伏型＋2六` | 重新啟動即生效 |
| `resources/kangxi_strokes.txt` | 康熙筆劃的修正 | 重新啟動即生效 |
| `resources/rules/base_rules.json` | 0 與 5、循環、時段等算法的說明 | 只是說明，要改程式 |

歷史紀錄每次打開時都以目前的規則重新計算，所以規則或筆劃修改後，舊紀錄的結果也會跟著變。

## 資料儲存

伺服器只做計算，不保存任何輸入。歷史紀錄與設定存在瀏覽器的 localStorage：

- 紀錄綁定瀏覽器與網址，換瀏覽器、換裝置或換連接埠（`--port`）就看不到原本的紀錄。
- 清除瀏覽資料會一併刪除；Safari 也可能自動清除一段時間沒有使用的網站資料，請定期匯出。
- 匯出的 JSON 檔沒有加密，內含姓名、身分證等個資。匯入時會和現有紀錄合併，略過重複的。

## log

寫到 `logs/number_dna.log` 與主控台（依等級上色）。每天午夜輪替成
`number_dna.log.YYYY_mmdd.log`，保留最新的 30 份。

```
2026-12-24 23:19:25.157 <number_dna.Analysis> [INFO] 生日分析完成，共 6 個磁場
```

`<>` 內是記錄的部分，由各模組以 `get_logger("Analysis")` 取得。存放位置、整體等級與個別部分的
等級在 `number_dna/config.yml` 的 `log` 設定。log 不記錄使用者輸入的完整內容。
