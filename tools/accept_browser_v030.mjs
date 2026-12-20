import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, writeFile } from "node:fs/promises";
import path from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

const [url, scratch] = process.argv.slice(2);
assert.ok(url && scratch, "Usage: node accept_browser_v030.mjs <LAN HTTP URL> <scratch directory>");
const origin = new URL(url).origin;
assert.equal(new URL(url).protocol, "http:");
const directory = await mkdtemp(path.resolve(scratch, "browser-v030-"));
const files = [
  ["previous.csv", [
    "M-11,Original inductor,4",
    "M-42,Spare coil,6",
    "Z-17,Old spacer,8",
    "U-70,Unchanged screw,9",
  ]],
  ["current.csv", [
    "M-11,Current inductor,7",
    "D-33,New switch,2",
    "Z-99,New spacer,8",
    "U-70,Unchanged screw,9",
  ]],
];
await Promise.all(files.map(([name, lines]) =>
  writeFile(path.join(directory, name), ["Name,Description,Quantity", ...lines, ""].join("\n"))));

const driver = spawn("chromedriver", ["--port=9515"], { stdio: ["ignore", "ignore", "inherit"] });
const failed = once(driver, "error").then(([error]) => { throw error; });
let session;
let stage = "start ChromeDriver";

async function request(endpoint, body, method = body === undefined ? "GET" : "POST") {
  const response = await fetch("http://127.0.0.1:9515" + endpoint, {
    method, headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  });
  const { value } = await response.json();
  if (!response.ok) throw new Error(value?.message || response.statusText);
  return value;
}

async function until(read, description) {
  for (let attempt = 0; attempt < 80; attempt++) {
    const value = await read();
    if (value) return value;
    await sleep(250);
  }
  throw new Error("Timed out waiting for " + description);
}

function command(endpoint, body, method) {
  return request(session + endpoint, body, method);
}

function execute(script, ...args) {
  return command("/execute/sync", { script, args });
}

async function elements(selector, using = "css selector") {
  return (await command("/elements", { using, value: selector }))
    .map(element => element["element-6066-11e4-a52e-4f735466cecf"]);
}

async function one(selector, using) {
  const matches = await until(async () => {
    const found = await elements(selector, using);
    return found.length ? found : null;
  }, selector);
  assert.equal(matches.length, 1, selector);
  return matches[0];
}

function button(label, inDialog = false) {
  const scope = inDialog ? "//dialog[@open]" : "";
  return one(`${scope}//button[normalize-space(.)=${JSON.stringify(label)}]`, "xpath");
}

async function click(element) {
  await command("/element/" + await element + "/click", {});
}

async function fill(selector, text) {
  const input = "/element/" + await one(selector);
  await command(input + "/clear", {});
  await command(input + "/value", { text });
}

async function rowAction(name, action) {
  await click(one(`button[aria-label=${JSON.stringify("Действия: " + name)}]`));
  await click(button(action, true));
}

const changed = "Изменено";
const added = "Добавлено";
const removed = "Удалено";
const zero = "После объединения";
const initial = [
  [changed, "Current inductor", "M-11", "4", "7", "3"],
  [added, "New switch", "D-33", "0", "2", "2"],
  [added, "New spacer", "Z-99", "0", "8", "8"],
  [removed, "Spare coil", "M-42", "6", "0", "-6"],
  [removed, "Old spacer", "Z-17", "8", "0", "-8"],
];
const editedSource = [changed, "Маркированная катушка", "M-12", "4", "7", "3"];
const nonzeroGroup = [changed, "Сборка катушек", "M-50", "10", "7", "-3"];
const zeroGroup = [zero, "Замена проставки", "Z-50", "8", "8", "0"];
const editedRows = [editedSource, ...initial.slice(1)];
const afterFirstMerge = [nonzeroGroup, initial[1], initial[2], initial[4]];
const afterBothMerges = [nonzeroGroup, initial[1], zeroGroup];

async function assertRows(expected) {
  const rows = await execute(`
    return Array.from(document.querySelectorAll('table[aria-label="Результат сравнения"] tbody tr'))
      .filter(row => row.cells.length === 7)
      .map(row => [row.cells[1].querySelector(".statusCell").textContent,
        ...Array.from(row.cells).slice(2).map(cell => cell.innerText)]);
  `);
  assert.deepEqual(rows, expected);
}

async function fillDialog(name, description) {
  await fill('dialog[open] .editFields input', name);
  await fill('dialog[open] .editFields textarea', description);
}

async function merge(names, inheritedFrom, expected) {
  await click(button("Объединить компоненты"));
  const combine = await button("Объединить");
  assert.equal(await command("/element/" + combine + "/enabled"), false);
  for (const name of names) {
    await click(one(`input[type="checkbox"][aria-label=${JSON.stringify("Выбрать " + name)}]`));
  }
  await click(combine);
  await click(one(`dialog[open] input[type="radio"][aria-label=${JSON.stringify(inheritedFrom)}]`));
  await click(button("Редактировать", true));
  assert.equal(await execute('return document.querySelector("dialog[open] .editFields input").value'), inheritedFrom);
  await fillDialog(expected[2], expected[1]);
  const preview = await execute(`
    const block = document.querySelector('dialog[open] [aria-label="Результат объединения"]');
    return [block.querySelector("span").textContent, ...Array.from(block.querySelectorAll("strong"), el => el.innerText)];
  `);
  assert.deepEqual(preview, [expected[0], ...expected.slice(3)]);
  await click(button("Подтвердить объединение", true));
}

async function assertSources(name, expected) {
  await rowAction(name, "Исходные позиции");
  const sources = await execute(`
    return Array.from(document.querySelectorAll('dialog[open] [aria-label="Состав"] li strong'), el => el.innerText).sort();
  `);
  assert.deepEqual(sources, expected);
  await click(button("Закрыть", true));
}

async function assertClipboard(rows) {
  const header = ["Статус", "Описание", "Позиция", "Было", "Стало", "Изменение"];
  const expected = [header, ...rows].map(row => row.join("\t")).join("\n");

  await click(button(`Копировать (${rows.length})`));
  await until(() => execute('return document.querySelector(".messageArea").innerText.includes("Скопировано.")'), "copy confirmation");
  await execute(`
    const input = document.createElement("textarea");
    input.id = "accept-native-paste";
    input.style.cssText = "position:fixed;bottom:0;left:0;z-index:9999";
    input.addEventListener("paste", event => {
      if (event.isTrusted) input.dataset.nativePaste = "yes";
    }, { once: true });
    document.body.append(input);
    input.focus();
  `);
  const paste = await one("#accept-native-paste");
  await command("/element/" + paste + "/value", { text: "\uE009v\uE000" });
  const actual = await until(() => execute(`
    const input = document.querySelector("#accept-native-paste");
    return input.dataset.nativePaste === "yes" && input.value;
  `), "native clipboard paste");
  assert.equal(actual, expected);
  await execute('document.querySelector("#accept-native-paste").remove()');
}

async function exercise() {
  await until(() => request("/status").then(value => value.ready).catch(() => false), "ChromeDriver");
  const started = await request("/session", { capabilities: { alwaysMatch: {
    browserName: "chrome", "goog:chromeOptions": { args: ["--headless", "--no-sandbox", "--no-proxy-server",
      "--disable-dev-shm-usage", "--window-size=1280,900", "--user-data-dir=" + path.join(directory, "profile")] },
  } } });
  session = "/session/" + started.sessionId;

  stage = "compare two uploaded BOMs over the LAN";
  await command("/url", { url });
  assert.deepEqual(await execute("return [location.origin, isSecureContext, typeof navigator.clipboard]"),
    [origin, false, "undefined"], "the customer page must exercise the ordinary HTTP clipboard fallback");
  const inputs = await until(async () => {
    const found = await elements('input[type="file"]');
    return found.length === 2 ? found : null;
  }, "two upload fields");
  for (const [index, [name]] of files.entries()) {
    await command("/element/" + inputs[index] + "/value", { text: path.join(directory, name) });
  }
  const compare = await button("Сравнить");
  await until(() => command("/element/" + compare + "/enabled"), "compare button");
  await click(compare);
  await until(() => execute(`
    return document.querySelector('tbody')?.innerText.includes("M-11");
  `), "comparison rows");
  await assertRows(initial);

  stage = "edit the source name and description";
  await rowAction("M-11", "Редактировать");
  await fillDialog(editedSource[2], editedSource[1]);
  await click(button("Сохранить", true));
  await assertRows(editedRows);

  stage = "merge a nonzero group from nonadjacent positions with different statuses";
  await merge(["M-12", "M-42"], "M-42", nonzeroGroup);
  await assertRows(afterFirstMerge);
  // Provenance shows imported names; unmerging restores the individual edits.
  await assertSources("M-50", ["M-11", "M-42"]);

  stage = "merge a zero group and paste the exact export";
  await merge(["Z-17", "Z-99"], "Z-99", zeroGroup);
  await assertRows(afterBothMerges);
  await assertSources("Z-50", ["Z-17", "Z-99"]);
  await assertClipboard([nonzeroGroup, initial[1]]);

  stage = "unmerge both groups and paste the restored sources";
  await rowAction("Z-50", "Разъединить");
  await assertRows(afterFirstMerge);
  await rowAction("M-50", "Разъединить");
  await assertRows(editedRows);
  await assertClipboard(editedRows);
  console.log("LAN browser verified uploads, edits, nonzero and zero merges, restored sources and exact native TSV paste over ordinary HTTP.");
}

try {
  await Promise.race([exercise(), failed]);
} catch (error) {
  throw new Error("LAN browser acceptance failed during " + stage, { cause: error });
} finally {
  if (session) await command("", undefined, "DELETE").catch(() => {});
  driver.kill();
}
