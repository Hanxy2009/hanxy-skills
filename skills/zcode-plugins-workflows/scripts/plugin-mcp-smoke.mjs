// 通用插件 MCP 冒烟测试：initialize -> tools/list，打印工具清单后退出
import { spawn } from "node:child_process";

const SERVER = process.argv[2];
const WS = process.argv[3] ?? process.cwd();
if (!SERVER) { console.error("usage: node mcp-smoke-generic.mjs <server.mjs路径> [workspace]"); process.exit(1); }

const child = spawn("node", [SERVER], {
  stdio: ["pipe", "pipe", "pipe"],
  env: { ...process.env, ZCODE_WORKSPACE_ROOT: WS },
  cwd: WS,
});
let buf = "";
const pending = new Map();
let nextId = 1;
child.stdout.on("data", (d) => {
  buf += d.toString();
  let idx;
  while ((idx = buf.indexOf("\n")) >= 0) {
    const line = buf.slice(0, idx).trim();
    buf = buf.slice(idx + 1);
    if (!line) continue;
    try {
      const msg = JSON.parse(line);
      if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
    } catch (e) { console.error("[parse]", e.message); }
  }
});
child.stderr.on("data", (d) => console.error("[srv]", d.toString().slice(0, 200)));

function request(method, params) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error(`timeout: ${method}`)), 20000);
    pending.set(id, (msg) => { clearTimeout(t); resolve(msg); });
    child.stdin.write(JSON.stringify({ jsonrpc: "2.0", id, method, params }) + "\n");
  });
}

const init = await request("initialize", {
  protocolVersion: "2024-11-05", capabilities: {},
  clientInfo: { name: "zcode-smoke", version: "0.0.1" },
});
console.log("server:", init.result?.serverInfo?.name ?? "?", init.result?.serverInfo?.version ?? "?");
child.stdin.write(JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized", params: {} }) + "\n");
const tools = await request("tools/list", {});
const names = tools.result?.tools?.map((t) => t.name) ?? [];
console.log("tools(", names.length, "):", names.join(", "));
child.kill();
// Windows 下 kill 可能不彻底，兜底自杀本进程树
setTimeout(() => process.exit(0), 500);
