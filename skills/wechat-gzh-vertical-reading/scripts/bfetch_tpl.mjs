// 浏览器通道批量抓取模板。调用方 import 后 default({tab,nodeRepl,fs,BASE,S,E})
export default async function ({ tab, nodeRepl, fs, BASE, S, E }) {
  const tasks = JSON.parse(fs.readFileSync(BASE + "\\urls\\bfetch_tasks.json", "utf8"));
  const log = fs.openSync(BASE + "\\urls\\bfetch_log.jsonl", "a");
  let fetched = 0, skipped = 0; const fails = [];
  for (let i = S; i < Math.min(E, tasks.length); i++) {
    const t = tasks[i];
    if (fs.existsSync(BASE + "\\" + t.file)) { skipped++; continue; }
    let d = null;
    for (let att = 0; att < 2; att++) {
      try { await tab.goto(t.url); } catch (e) {}
      try { await tab.playwright.waitForLoadState({ state: "domcontentloaded" }); } catch (e) {}
      // 轮询等待正文挂载：goto 超时不致命，页面常在其后继续渲染
      for (let w = 0; w < 6; w++) {
        try { await tab.playwright.locator("#js_content").waitFor({ state: "attached", timeoutMs: 1500 }); break; } catch (e) {}
        await tab.playwright.waitForTimeout(1200);
      }
      await tab.playwright.waitForTimeout(900);
      try {
        d = await tab.playwright.evaluate(() => {
          const el = document.querySelector("#js_content");
          const bt = document.body ? document.body.innerText : "";
          return {
            title: ((document.querySelector("#activity-name") || {}).textContent || "").trim(),
            account: ((document.querySelector("#js_name") || {}).textContent || "").trim(),
            time: ((document.querySelector("#publish_time") || {}).textContent || "").trim(),
            env: bt.includes("环境异常"),
            chars: el ? el.innerText.length : -1,
            text: el ? el.innerText : ""
          };
        });
      } catch (e) { d = { env: false, chars: -1, err: String(e).slice(0, 80) }; }
      if (!d.env && d.chars > 0) break;
      await tab.playwright.waitForTimeout(1500);
    }
    if (d && d.chars > 0 && !d.env) {
      const head = "标题: " + d.title + "\n公众号: " + d.account + "\n时间: " + d.time + "\nURL: " + t.url + "\n\n";
      fs.writeFileSync(BASE + "\\" + t.file, head + d.text, "utf8");
      fs.writeSync(log, JSON.stringify({ i, file: t.file, ok: true, title: d.title, chars: d.chars }) + "\n");
      fetched++;
    } else {
      fs.writeSync(log, JSON.stringify({ i, file: t.file, ok: false, env: d && d.env, chars: d && d.chars, url: t.url }) + "\n");
      fails.push(i);
    }
    await tab.playwright.waitForTimeout(15000);
  }
  nodeRepl.write(JSON.stringify({ range: [S, E], fetched, skipped, fails }));
}
