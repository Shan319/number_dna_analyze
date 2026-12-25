"use strict";

/* 歷史紀錄與設定的讀寫、匯出與匯入。
 *
 * 全部存在這個瀏覽器的 localStorage，伺服器不保存。一筆紀錄是
 * { id, date, input, numbers }，不含分析結果：打開時才以目前的規則計算。
 * 每次都重新讀取 localStorage，同時開著多個分頁時才不會互相覆蓋。
 */

const HISTORY_KEY = "number_dna.history";
const SETTINGS_KEY = "number_dna.settings";
const EXPORT_APP = "number_dna";
const EXPORT_VERSION = 1;

function readStore(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

function writeStore(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (error) {
    throw new Error(error.name === "QuotaExceededError"
      ? "瀏覽器的儲存空間已滿，請先匯出並刪除部分紀錄"
      : "瀏覽器不允許這個網頁儲存資料，紀錄不會保留");
  }
}

// ===== 設定 =====
const loadSettings = () => readStore(SETTINGS_KEY, null);
const saveSettings = (form) => writeStore(SETTINGS_KEY, form);

// ===== 歷史紀錄（由新到舊）=====
const listRecords = () => readStore(HISTORY_KEY, []);
const deleteRecord = (id) => writeStore(HISTORY_KEY, listRecords().filter((r) => r.id !== id));

function addRecords(records) {
  writeStore(HISTORY_KEY, [...records, ...listRecords()]
    .sort((a, b) => Date.parse(b.date) - Date.parse(a.date)));
}

function makeRecord(input, numbers) {
  // 不用 crypto.randomUUID：以 HTTP 從手機連線時沒有這個功能
  const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  return { id, date: new Date().toISOString(), input, numbers };
}

// ===== 匯出與匯入 =====
function exportText() {
  return JSON.stringify({
    app: EXPORT_APP,
    version: EXPORT_VERSION,
    exported_at: new Date().toISOString(),
    records: listRecords(),
  }, null, 2);
}

/** 檢查並整理匯入檔中的一筆紀錄，只留下認得的欄位；格式不符時回傳 null。 */
function cleanRecord(raw, defaults) {
  const { id, date, input, numbers } = raw ?? {};
  const type = input?.input_type;
  const value = input?.input_values?.[type];
  const isValid = typeof id === "string" && id !== ""
    && typeof date === "string" && !Number.isNaN(Date.parse(date))
    && Object.hasOwn(defaults.input_values, type) && typeof value === "string" && value !== ""
    && Array.isArray(numbers) && numbers.length <= 20
    && numbers.every((n) => typeof n === "string" && /^[0-9A-Za-z]{2,50}$/.test(n));
  if (!isValid) return null;
  const known = Object.keys(defaults).map((key) => [key, input[key] ?? defaults[key]]);
  return {
    id,
    date: new Date(date).toISOString(),
    input: { ...Object.fromEntries(known), input_values: { [type]: value } },
    numbers,
  };
}

/** 將匯出檔的內容併入現有紀錄，回傳各種情況的筆數。 */
function importText(text, defaults) {
  let data = null;
  try { data = JSON.parse(text); } catch { /* 不是 JSON，由下面一併處理 */ }
  if (data?.app !== EXPORT_APP || !Array.isArray(data.records)) {
    throw new Error("這不是本程式匯出的紀錄檔");
  }
  if (!(data.version <= EXPORT_VERSION)) {
    throw new Error("這個檔案的版本比較新，請先更新程式");
  }
  const seen = new Set(listRecords().map((r) => r.id));
  const count = { added: 0, duplicated: 0, invalid: 0 };
  const added = [];
  for (const raw of data.records) {
    const record = cleanRecord(raw, defaults);
    if (!record) count.invalid += 1;
    else if (seen.has(record.id)) count.duplicated += 1;
    else {
      seen.add(record.id);
      added.push(record);
      count.added += 1;
    }
  }
  if (added.length) addRecords(added);
  return count;
}
