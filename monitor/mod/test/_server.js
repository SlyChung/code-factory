// Reference collector for the tests: HTTP/1.1 on a Unix socket, protocol v1.3.
// 204 accepted; 409 'need hello' for an unknown session; 400/411/413 for malformed or oversize requests.
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const until = async (f, ms = 3000) => { const t = Date.now(); while (!f() && Date.now() - t < ms) await sleep(10); };

// v20.2 (K9): every request ends: it answers, fails, or is given up after init.timeout ms (5 s by default).
export const nodeFetch = (url, init) => new Promise((resolve, reject) => {
  const u = new URL(url);
  const req = http.request({ socketPath: init.socketPath, path: u.pathname, method: init.method, headers: { ...init.headers, host: u.host } }, (res) => {
    let t = ''; res.on('data', (d) => { t += d; });
    res.on('end', () => resolve({ status: res.statusCode, ok: res.statusCode >= 200 && res.statusCode < 300, headers: {}, text: t }));
    res.on('error', reject);
  });
  req.setTimeout(init.timeout || 5000, () => req.destroy(Object.assign(new Error('no answer in time'), { code: 'ETIMEDOUT' })));
  req.on('error', reject); req.end(init.body);
});

// v20.2 (K9): every listen in the tests goes through here: it resolves when the server listens, and rejects on its
// error or after ms milliseconds, closing the server; its timer never keeps a test file alive.
export const listen = (server, sock, ms = 5000) => new Promise((resolve, reject) => {
  const timer = setTimeout(() => { server.close(); reject(Object.assign(new Error(`no listen on ${sock} in ${ms} ms`), { code: 'ETIMEDOUT' })); }, ms);
  timer.unref();
  server.once('error', (e) => { clearTimeout(timer); server.close(); reject(e); });
  server.listen(sock, () => { clearTimeout(timer); resolve(server); });
});

const KEYS = ['v', 'event', 'session', 'agent', 'model', 'state', 'tool', 'title', 'done', 'total', 'context_pct', 'tokens', 'subagent', 'name', 'task', 'call', 'resume', 'context_tokens', 'context_limit', 'context_limit_kind', 'window', 'pct', 'resets_at', 'activity', 'start'];   // v1.4 (v15): tool.activity, hello.start
const EVENTS = ['hello', 'ping', 'state', 'tool', 'task', 'context', 'subagent_start', 'subagent_stop', 'bye', 'tool_done', 'rate_limit'];

export async function startServer() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'emon-'));
  const sock = path.join(dir, 'mod.sock');
  const s = { sock, dir, got: [], requests: [], known: new Set(), statuses: [], forceStatus: null };
  s.server = http.createServer((req, res) => {
    const reply = (code, body = '') => { s.statuses.push(code); res.writeHead(code, body ? { 'content-type': 'text/plain' } : {}); res.end(body); };
    const chunks = []; let size = 0;
    req.on('data', (d) => { size += d.length; if (size <= 70000) chunks.push(d); });
    req.on('end', () => {
      if (s.forceStatus) return reply(s.forceStatus);
      if (req.method !== 'POST' || req.url !== '/v1/events') return reply(400);
      if (req.headers['content-length'] === undefined) return reply(411);
      if (size > 64 * 1024) return reply(413);
      if (!String(req.headers['content-type']).startsWith('application/x-ndjson')) return reply(400);
      const lines = Buffer.concat(chunks).toString('utf8').split('\n').filter(Boolean);
      if (lines.length > 200) return reply(413);
      const objs = [];
      for (const l of lines) {
        if (Buffer.byteLength(l) + 1 > 4096) return reply(400);
        let o; try { o = JSON.parse(l); } catch { return reply(400); }
        if (o.v !== 1 || !EVENTS.includes(o.event) || !/^[A-Za-z0-9_-]{1,64}$/.test(o.session || '')) return reply(400);
        if (Object.keys(o).some((k) => !KEYS.includes(k))) return reply(400);
        objs.push(o);
      }
      // unknown session (no hello known, none earlier in this request) -> 409 need hello
      const seen = new Set(s.known);
      for (const o of objs) {
        if (o.event === 'hello') seen.add(o.session);
        else if (!seen.has(o.session)) return reply(409, 'need hello');
      }
      s.known = seen;
      s.requests.push(lines);
      s.got.push(...lines);
      reply(204);
    });
  });
  try { await listen(s.server, sock); } catch (e) { fs.rmSync(dir, { recursive: true, force: true }); throw e; }
  s.forget = () => s.known.clear(); // simulate a collector restart
  s.close = () => { s.server.close(); fs.rmSync(dir, { recursive: true, force: true }); };
  return s;
}
