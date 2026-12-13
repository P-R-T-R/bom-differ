import { spawn } from "node:child_process";
import { once } from "node:events";
import { setTimeout as sleep } from "node:timers/promises";
import assert from "node:assert/strict";
import path from "node:path";

const [url, directory] = process.argv.slice(2);
const driver = spawn("chromedriver", ["--port=9515"], { stdio: ["ignore", "ignore", "inherit"] });
const failure = once(driver, "error").then(([error]) => { throw error; });
let session = "";

async function request(endpoint, body, method = body === undefined ? "GET" : "POST") {
  const response = await fetch("http://127.0.0.1:9515" + endpoint, {
    method, headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.value?.message || response.statusText);
  return result.value;
}

async function until(predicate, description) {
  for (let i = 0; i < 80; i++) {
    if (await predicate()) return;
    await sleep(250);
  }
  throw new Error("Timed out waiting for " + description);
}

function execute(script) {
  return request(session + "/execute/sync", { script, args: [] });
}

async function exercise() {
  await until(() => request("/status").then(v => v.ready).catch(() => false), "ChromeDriver");
  const started = await request("/session", { capabilities: { alwaysMatch: {
    browserName: "chrome", "goog:chromeOptions": { args: ["--headless", "--no-sandbox", "--no-proxy-server",
      "--disable-dev-shm-usage", "--user-data-dir=" + path.join(directory, "browser")] }
  } } });
  session = "/session/" + started.sessionId;
  await request(session + "/url", { url });
  const elementKey = "element-6066-11e4-a52e-4f735466cecf";
  async function elements(selector) {
    return (await request(session + "/elements", { using: "css selector", value: selector })).map(el => el[elementKey]);
  }
  await until(async () => (await elements('input[type="file"]')).length === 2, "both upload fields");
  const inputs = await elements('input[type="file"]');
  for (const [i, name] of ["old.csv", "new.csv"].entries()) {
    await request(session + "/element/" + inputs[i] + "/value", { text: path.join(directory, name) });
  }
  await until(() => execute("return !document.querySelector('.primaryButton').disabled"), "compare button");
  await request(session + "/element/" + (await elements(".primaryButton"))[0] + "/click", {});
  await until(() => execute("return document.querySelector('tbody').innerText.includes('TEST-C1')"), "comparison rows");
  const rows = await execute("return Array.from(document.querySelectorAll('tbody tr'), r => Array.from(r.cells, c => c.innerText))");
  assert.deepEqual(rows.find(r => r[2] === "TEST-R1")?.slice(3).map(Number), [1,3,2]);
  assert.equal(Number(rows.find(r => r[2] === "TEST-C1")?.at(-1)), 2);
  await request(session + "/element/" + (await elements(".secondaryButton"))[0] + "/click", {});
  await execute("const t=document.createElement('textarea');t.id='paste-check';document.body.append(t);t.focus()");
  const paste = (await elements("#paste-check"))[0];
  await request(session + "/element/" + paste + "/value", { text: "\uE009v\uE000" });
  await until(() => execute("const v=document.querySelector('#paste-check').value;return v.includes('TEST-R1') && v.includes('TEST-C1') && v.includes('\\t')"), "tab-separated clipboard result");
  console.log("LAN browser uploaded both files, compared quantities and pasted the result without credentials.");
}

try {
  await Promise.race([exercise(), failure]);
} finally {
  if (session) await request(session, undefined, "DELETE").catch(() => {});
  driver.kill();
}
