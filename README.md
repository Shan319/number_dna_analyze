# number-dna-analyze
基於易經數字學的數字DNA分析器，能解讀數字能量並推薦幸運數字組合。商管程式設計期末專案。

# 數字DNA分析器

## 專案簡介

數字DNA分析器是一個基於易經數字學原理開發的應用程式，旨在透過分析數字組合的能量特性，幫助使用者了解數字背後的意義，並為使用者推薦最佳的數字組合。

本應用程式支持多種輸入方式，包括姓名、身分證字號、生日、手機號碼等，並提供詳細的八大磁場分析結果。

## 主要功能

- **數字能量分析**：分析輸入的數字序列的基本能量特質
- **八大磁場分析**：基於易經數字學分析八大磁場（伏位、生氣、天醫、延年、絕命、禍害、五鬼、六煞）
- **姓名數字轉換**：將中文姓名轉換為對應的數字能量
- **幸運數字推薦**：根據分析結果，推薦最適合的數字組合
- **能量視覺化**：以長條圖呈現各磁場計數與吉/凶能量占比
- **歷史紀錄**：自動保存每次分析結果，可隨時點選回顧或刪除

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

網頁沒有登入功能，歷史紀錄又含有姓名、身分證等個資，所以預設只有本機能連線。加上
`--host 0.0.0.0` 後，同一個區網的人都看得到這些資料，請只在信任的網路使用。

## 檔案結構

原始碼集中在 `number_dna/` 套件，模組之間以 `from number_dna.xxx import ...` 匯入；外層只留
進入點 `main.py` 與執行期讀寫的 `data/`、`logs/`、`resources/`。

| 檔案 | 內容 |
|---|---|
| `main.py` | 主進入點：解析參數並啟動網頁 |
| `number_dna/analyze_app.py` | 網頁介面：頁面、JSON API 與伺服器（標準庫 `http.server`），可單獨啟動 |
| `number_dna/static/` | 網頁的 CSS／JS／圖示 |
| `number_dna/analysis.py` | 完整的分析流程 |
| `number_dna/field_analyzer.py` | 輸入 → 數對 → 磁場 |
| `number_dna/number_analyzer.py` | 磁場計數與進階抵消／增強規則 |
| `number_dna/recommendation_engine.py` | 磁場計數 → 幸運數字 |
| `number_dna/fields.py` | 八大磁場的數對與解讀文字 |
| `number_dna/models.py` | 資料模型：輸入、分析結果、歷史紀錄 |
| `number_dna/validators.py` | 輸入與生成條件的檢查 |
| `number_dna/storage.py` | 設定與歷史紀錄的讀寫、加解密 |
| `number_dna/log_provider.py` | log：格式、每日輪替、各部分的 logger |
| `number_dna/config.py`、`config.yml` | 程式設定 |
| `number_dna/paths.py` | 共用路徑常數 |
| `number_dna/webutil.py` | 網頁用的小工具 |
| `resources/` | 筆劃檔 `characters.txt` 與規則說明 |
| `tests/` | 測試 |

## 資料儲存

設定與歷史紀錄存在 `data/`，不進版控。其中的輸入值（姓名、身分證等）會加密，金鑰為
`data/key.key`，遺失後舊紀錄就無法讀取；分析結果（磁場序列、幸運數字）則為明文。

## log

寫到 `logs/number_dna.log` 與主控台（依等級上色）。每天午夜輪替成
`number_dna.log.YYYY_mmdd.log`，保留最新的 30 份。

```
2026-12-24 23:19:25.157 <number_dna.Analysis> [INFO] 生日分析完成，共 6 個磁場
```

`<>` 內是記錄的部分，由各模組以 `get_logger("Analysis")` 取得。存放位置、整體等級與個別部分的
等級在 `number_dna/config.yml` 的 `log` 設定。log 不記錄使用者輸入的完整內容。
