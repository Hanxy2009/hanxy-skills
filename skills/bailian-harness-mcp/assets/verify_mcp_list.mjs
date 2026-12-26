// probe_mcp_list.mjs — 用独立 app-server 的 mcp/list 验证 Harness MCP 配置被 ZCode 接受并连上
import { spawn } from 'node:child_process';

const WS = 'C:\\Users\\本地工作站\\.zcode\\workspace\\draft-522a64f2-ea86-48d7-97ac-24aaf2c45e0e';
const child = spawn(process.execPath, ['C:\\Program Files\\ZCode\\resources\\glm\\zcode.cjs', 'app-server', '--stdio'], {
  stdio: ['pipe', 'pipe', 'pipe'],
});

let buf = '';
const pending = new Map();
let nextId = 1;
child.stdout.on('data', (d) => {
  buf += d.toString();
  let i;
  while ((i = buf.indexOf('\n')) >= 0) {
    const line = buf.slice(0, i).trim();
    buf = buf.slice(i + 1);
    if (!line) continue;
    let m; try { m = JSON.parse(line); } catch { continue; }
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  }
});
let errlog = '';
child.stderr.on('data', (d) => { errlog += d.toString(); });

function request(method, params, timeoutMs) {
  const id = nextId++;
  return new Promise((res) => {
    const t = setTimeout(() => { pending.delete(id); res({ id, timeout: true }); }, timeoutMs);
    pending.set(id, (m) => { clearTimeout(t); res(m); });
    child.stdin.write(JSON.stringify({ id, method, params }) + '\n');
  });
}

await new Promise((r) => setTimeout(r, 4000));

let mode = process.argv[2] || 'connect';
const resp = await request('mcp/list', { workspace: { workspacePath: WS, workspaceKey: 'probe' }, mode }, 120000);
const r = resp.result ?? resp.error ?? { timeout: true };
if (r.statuses) {
  for (const [name, st] of Object.entries(r.statuses)) {
    const tools = st.tools ? (Array.isArray(st.tools) ? st.tools.map((x) => x.name ?? x).join(',') : Object.keys(st.tools).join(',')) : '';
    console.log(`${name.padEnd(26)} state=${st.state ?? st.status ?? '?'} err=${(st.error ?? st.message ?? '').toString().slice(0, 90)} tools=[${tools.slice(0, 120)}]`);
  }
} else {
  console.log(JSON.stringify(r).slice(0, 2000));
}
child.kill();
process.exit(0);
