"use strict";

const TYPES = {
  "姓名": { label: "中文姓名", hint: "依康熙筆劃分析，僅限中文字" },
  "身分證": { label: "身分證字號", hint: "1 個大寫字母加 9 位數字" },
  "手機號碼": { label: "手機號碼", hint: "09 開頭的 10 位數字", mode: "numeric" },
  "生日": { label: "生日", hint: "西元年月日", type: "date" },
  "車牌": { label: "車牌號碼", hint: "例如 ABC-1234，英文字母會換成 1–26" },
  "自定義": { label: "英數字組合", hint: "例如帳號、英文名字，英文字母會換成 1–26" },
};
let FIELDS = []; // 八大磁場，啟動時由 /api/fields 取得
const kind = (name) => {
  const field = FIELDS.find((f) => f.name === name);
  return field ? (field.good ? "good" : "bad") : "none";
};

const $ = (id) => document.getElementById(id);

/** 建立元素；字串子節點一律以純文字加入。 */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((c) => c != null));
  return node;
}

async function api(method, url, body) {
  let response;
  try {
    response = await fetch(url, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("無法連線，請確認程式仍在執行");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.errors.join("\n"));
  return data;
}

let toastTimer;
function toast(message) {
  $("toast").textContent = message;
  $("toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.remove("show"), 2500);
}

/** 執行動作，失敗時以 toast 顯示原因。 */
const guard = (action) => async (event) => {
  event?.preventDefault?.();
  try { await action(event); } catch (error) { toast(error.message); }
};

// ===== 表單 =====
let values = {};
let currentType = "姓名";
let defaults;

function chips(id, type, options) {
  $(id).replaceChildren(...options.map(([value, text]) =>
    el("label", {}, el("input", { type, name: id, value }), el("span", {}, text))));
}
chips("types", "radio", Object.keys(TYPES).map((t) => [t, t]));
chips("lengths", "radio", [["4", "4"], ["6", "6"], ["8", "8"], ["custom", "自訂"]]);
chips("positions", "radio", [["不添加", "不加"], ["前", "放前面"], ["中", "放中間"], ["後", "放後面"]]);
chips("cancel", "checkbox", ["絕命", "五鬼", "六煞", "禍害"].map((f) => [f, f]));
chips("boost", "checkbox", ["延年", "天醫", "生氣", "伏位"].map((f) => [f, f]));

const picked = (id) => $(id).querySelector("input:checked")?.value;
const pick = (id, value) => {
  for (const input of $(id).querySelectorAll("input")) input.checked = input.value === value;
};
const flags = (id) => Object.fromEntries(
  [...$(id).querySelectorAll("input")].map((input) => [input.value, input.checked]));
const setFlags = (id, map) => {
  for (const input of $(id).querySelectorAll("input")) input.checked = Boolean(map[input.value]);
};

function storeValue() {
  const value = $("value").value.trim();
  values[currentType] = currentType === "生日" ? value.replaceAll("-", "/")
    : currentType === "身分證" ? value.toUpperCase() : value;
}
function showType(type) {
  currentType = type;
  const info = TYPES[type];
  const input = $("value");
  input.value = "";
  input.type = info.type || "text";
  input.inputMode = info.mode || "";
  const value = values[type] || "";
  input.value = type === "生日" ? value.replaceAll("/", "-") : value;
  $("value-label").textContent = info.label;
  $("value-hint").textContent = info.hint;
}
function syncOptional() {
  $("custom-length-field").hidden = picked("lengths") !== "custom";
  $("fixed-field").hidden = picked("positions") === "不添加";
}

function fillForm(data) {
  values = { ...data.input_values };
  const type = data.input_type in TYPES ? data.input_type : "姓名";
  pick("types", type);
  showType(type);
  const length = String(data.digits_length);
  const custom = data.is_custom_digits_length || !["4", "6", "8"].includes(length);
  pick("lengths", custom ? "custom" : length);
  $("custom-length").value = custom ? length : "";
  pick("positions", data.fixed_digits_position);
  $("fixed").value = data.fixed_digits_value;
  setFlags("cancel", data.default_conditions);
  setFlags("boost", data.other_conditions);
  syncOptional();
  showErrors("");
}
function readForm() {
  storeValue();
  const custom = picked("lengths") === "custom";
  return {
    input_type: currentType,
    input_values: values,
    is_custom_digits_length: custom,
    digits_length: custom ? $("custom-length").value : picked("lengths"),
    fixed_digits_position: picked("positions"),
    fixed_digits_value: $("fixed").value,
    default_conditions: flags("cancel"),
    other_conditions: flags("boost"),
  };
}
function showErrors(message) {
  $("errors").replaceChildren(...message.split("\n").map((line) => el("p", {}, line)));
  $("errors").hidden = !message;
}

$("types").addEventListener("change", () => { storeValue(); showType(picked("types")); showErrors(""); });
$("lengths").addEventListener("change", syncOptional);
$("positions").addEventListener("change", syncOptional);

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("submit").disabled = true;
  try {
    const result = await api("POST", "/api/analyze", readForm());
    showErrors("");
    showResult(result, true);
    await loadHistory();
  } catch (error) {
    showErrors(error.message);
  } finally {
    $("submit").disabled = false;
  }
});
$("save").addEventListener("click", guard(async () => {
  await api("PUT", "/api/settings", readForm());
  toast("設定已儲存");
}));
$("load").addEventListener("click", guard(async () => {
  fillForm((await api("GET", "/api/settings")).saved);
  toast("已載入上次儲存的設定");
}));
$("reset").addEventListener("click", () => { if (defaults) fillForm(defaults); });

// ===== 歷史紀錄 =====
let currentId = null;

function markCurrent() {
  for (const button of $("history").querySelectorAll(".open")) {
    if (button.dataset.id === currentId) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
}
async function loadHistory() {
  const items = await api("GET", "/api/histories");
  $("history").replaceChildren(...items.map((item) => {
    const open = el("button", { type: "button", className: "open" },
      `${item.type}　${item.value}`, el("small", {}, item.date));
    open.dataset.id = item.id;
    open.addEventListener("click", guard(async () =>
      showResult(await api("GET", `/api/histories/${item.id}`), true)));
    const remove = el("button", { type: "button", className: "del", "aria-label": `刪除 ${item.type} ${item.value}` }, "刪除");
    remove.addEventListener("click", guard(async () => {
      if (!confirm(`確定刪除這筆紀錄？\n${item.type} ${item.value}`)) return;
      await api("DELETE", `/api/histories/${item.id}`);
      if (currentId === item.id) showWelcome();
      await loadHistory();
    }));
    return el("li", {}, open, remove);
  }));
  if (!items.length) $("history").append(el("li", { className: "empty" }, "分析結果會自動保存在這裡"));
  markCurrent();
}

// ===== 結果 =====
const tag = (name) => el("span", { className: `tag ${kind(name)}` }, { good: "吉星", bad: "凶星", none: "其他" }[kind(name)]);

function showWelcome() {
  currentId = null;
  markCurrent();
  $("main").replaceChildren(
    el("h2", {}, "八大磁場"),
    el("p", { className: "note" }, "數字兩兩配對，每一對屬於一種磁場（以下由強到弱排列）。輸入資料後，就能看到自己的磁場序列與推薦的幸運數字。"),
    el("div", { className: "fields" }, FIELDS.map((f) => el("div", {},
      el("h4", {}, f.name, tag(f.name)),
      el("p", {}, f.keywords),
      el("p", { className: "note pairs" }, f.pairs.map((level) => level.join(" ")).join("　"))))));
}

function strand(sequence, label) {
  const oneSided = sequence.every(({ field }) => kind(field) !== "bad") ? " flat" : "";
  return el("div", { className: "scroll", tabIndex: 0, role: "group", "aria-label": label },
    el("ul", { className: `strand${oneSided}` }, sequence.map((item) => {
      const note = item.mark || (item.continues && `延續${item.continues}`);
      return el("li", {},
        item.time || item.label ? el("small", {}, [item.label, item.time].filter(Boolean).join(" ")) : null,
        el("div", { className: `${kind(item.field)} level${item.strength || 4}${item.mark ? " marked" : ""}` },
          item.pair ? el("b", {}, item.pair) : null, item.field, note ? el("small", {}, note) : null));
    })));
}

/** 序列圖中用到的標示，只說明實際出現的。 */
function strandNote(type, sequence) {
  return [
    `${type}的磁場序列，吉星在上、凶星在下`,
    sequence.some((s) => s.strength) ? "，色塊越高強度越強。" : "。",
    sequence.some((s) => s.mark === "虛設") ? "「虛設」只用來對齊年齡，不計次數。" : "",
    sequence.some((s) => s.mark === "循環") ? "「循環」是末碼接回首碼。" : "",
    type === "手機號碼" ? "從啟用日起每組走一週，走完再循環。" : "",
  ].join("");
}

function outdatedNote(result) {
  const button = el("button", { type: "button", className: "btn" }, "重新分析");
  button.addEventListener("click", () => { fillForm(result.input); $("form").requestSubmit(); });
  return el("div", { className: "outdated" },
    el("p", {}, "這筆紀錄是用修改前的規則分析的，重新分析會以目前的規則另存一筆。"), button);
}

function profileSection({ types, count, themes }) {
  const about = (name) => FIELDS.find((f) => f.name === name)?.keywords;
  return el("section", {},
    el("h3", {}, `本命${types.map((t) => `${t}型`).join("、")}`),
    el("p", { className: "note" }, `最多的磁場是${types.join("、")}（${types.length > 1 ? "各 " : ""}${count} 組）：${types.map(about).join("；")}`),
    el("div", { className: "themes" }, themes.map(({ name, traits }) => el("div", {},
      el("h4", {}, name),
      el("ul", {}, traits.map(({ text, when }) =>
        el("li", {}, text, el("small", {}, when.join("、")))))))),
    el("p", { className: "note log" }, "灰字是符合的組合。以上為命理書中的說法，僅供參考。"));
}

function balance(counts) {
  const sum = (good) => FIELDS.filter((f) => f.good === good).reduce((n, f) => n + (counts[f.name] || 0), 0);
  const good = sum(true), bad = sum(false), total = good + bad;
  if (!total) return [el("p", { className: "note" }, "吉凶磁場已全部互相抵消。")];
  const segment = (n, name) => {
    if (!n) return null;
    const node = el("i", { className: name });
    node.style.flex = String(n);
    return node;
  };
  const percent = (n) => `${(n / total * 100).toFixed(1)}%`;
  return [
    el("div", { className: "ratio", "aria-hidden": "true" }, segment(good, "good-fill"), segment(bad, "bad-fill")),
    el("div", { className: "ratio-labels" },
      el("span", {}, `吉星 ${good}（${percent(good)}）`), el("span", {}, `凶星 ${bad}（${percent(bad)}）`)),
  ];
}

function countsTable(before, after) {
  const max = Math.max(1, ...Object.values(after));
  const names = [...FIELDS.map((f) => f.name), ...Object.keys(before).filter((n) => kind(n) === "none")]
    .filter((n) => before[n] || after[n]);
  return el("table", {},
    el("thead", {}, el("tr", {}, ["磁場", "原始", "抵消後", ""].map((t) => el("th", { scope: "col" }, t)))),
    el("tbody", {}, names.map((name) => {
      const n = after[name] || 0;
      const bar = el("span", { className: `bar ${kind(name)}-fill`, title: `${name}：原始 ${before[name] || 0}，抵消後 ${n}` });
      bar.style.width = `${n / max * 100}%`;
      return el("tr", {}, el("th", { scope: "row" }, name),
        el("td", { className: "num" }, String(before[name] || 0)),
        el("td", { className: "num" }, String(n)), el("td", {}, bar));
    })));
}

async function copy(text) {
  await navigator.clipboard.writeText(text);
  toast(`已複製 ${text}`);
}

const listCounts = (counts) => Object.entries(counts).map(([name, n]) => `${name} ×${n}`).join("、");

function luckyNote({ adjusted_counts: counts, to_resolve: toResolve, suggested_length: length, input }) {
  const ignored = Object.fromEntries(Object.entries(counts)
    .filter(([name]) => kind(name) === "bad" && !(name in toResolve)));
  const needed = Object.keys(toResolve).length > 0;
  return [
    needed ? `要化解的凶星：${listCounts(toResolve)}。` : "",
    needed && Number(input.digits_length) < length
      ? `全部化解約需 ${length} 位數，目前設定 ${input.digits_length} 位，只能化解一部分。` : "",
    Object.keys(ignored).length ? `依「抵消凶星」的設定，沒有處理：${listCounts(ignored)}。` : "",
  ].join("") || "沒有需要化解的凶星。";
}

/** 使用一組幸運數字後的結果。 */
function outcome({ sequence, unresolved }, toResolve) {
  if (Object.keys(unresolved).length) return `還剩 ${listCounts(unresolved)}`;
  const had = Object.keys(toResolve).length || sequence.some((s) => kind(s.field) === "bad");
  return had ? "凶星全部化解" : "全部都是吉星";
}

function luckySection(result) {
  const list = el("ul", { className: "numbers" });
  const render = async (numbers) => {
    const parts = await Promise.all(numbers.map((n) =>
      api("GET", `/api/histories/${result.id}/numbers/${encodeURIComponent(n)}`)));
    list.replaceChildren(...numbers.map((number, i) => {
      const button = el("button", { type: "button", className: "btn", "aria-label": `複製 ${number}` }, "複製");
      button.addEventListener("click", guard(() => copy(number)));
      return el("li", {}, el("b", {}, number),
        el("p", {}, parts[i].sequence.map((p) => `${p.pair} ${p.field}`).join("、"),
          el("small", {}, outcome(parts[i], result.to_resolve))), button);
    }));
    if (!numbers.length) list.append(el("li", {}, "沒有可用的幸運數字推薦"));
  };
  const count = el("input", { id: "count", type: "number", min: "1", max: "20", value: "5", required: true });
  const form = el("form", {}, el("label", { htmlFor: "count" }, "組數"), count,
    el("button", { className: "btn" }, "重新產生"));
  form.addEventListener("submit", guard(async () =>
    render(await api("POST", `/api/histories/${result.id}/numbers`, { count: Number(count.value) }))));
  guard(() => render(result.recommendations))();
  return el("section", {},
    el("div", { className: "head" }, el("h3", {}, "推薦幸運數字"), form),
    el("p", { className: "note" }, luckyNote(result)), list);
}

function detailsSection(details) {
  if (!Object.keys(details).length) return "";
  const row = (term, text) => [el("dt", {}, term), el("dd", {}, text)];
  return el("section", {}, el("h3", {}, "磁場解讀"),
    el("div", { className: "fields" }, Object.entries(details).map(([name, d]) => el("div", {},
      el("h4", {}, name, tag(name)),
      el("p", {}, d.keywords.join("、")),
      el("dl", {}, row("優勢", d.strengths), row("弱點", d.weaknesses),
        row("財務", d.financial_strategy), row("關係", d.relationship_advice))))));
}

function showResult(result, focus) {
  currentId = result.id;
  markCurrent();
  const type = result.input.input_type;
  $("main").replaceChildren(
    el("h2", {}, result.input.input_values[type] || type),
    result.outdated ? outdatedNote(result) : "",
    el("p", { className: "note" }, strandNote(type, result.sequence)),
    strand(result.sequence, "磁場序列"),
    result.stages ? el("section", {}, el("h3", {}, "人生階段"),
      el("p", { className: "note" }, "以 70 歲平均分給每個字，用該字的筆劃看磁場"),
      strand(result.stages, "人生階段")) : "",
    el("section", {}, el("h3", {}, "吉凶能量占比"),
      el("p", { className: "note" }, "依化解規則抵消後的結果"), balance(result.adjusted_counts)),
    luckySection(result),
    result.profile ? profileSection(result.profile) : "",
    el("section", {}, el("h3", {}, "各磁場次數"),
      countsTable(result.counts, result.adjusted_counts),
      el("p", { className: "note log" }, result.adjusted_log.length
        ? `已化解：${result.adjusted_log.join("；")}` : "沒有可以互相抵消的磁場")),
    detailsSection(result.field_details));
  if (focus) {
    $("main").focus({ preventScroll: true });
    $("main").scrollIntoView();
  }
}

// ===== 啟動 =====
guard(async () => {
  FIELDS = await api("GET", "/api/fields");
  showWelcome();
  const settings = await api("GET", "/api/settings");
  defaults = settings.defaults;
  fillForm(settings.saved);
  await loadHistory();
})();
