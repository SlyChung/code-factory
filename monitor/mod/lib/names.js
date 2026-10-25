// Agent-name resolution. Pure: no I/O. The cwd and any path are never sent; only the name.
export const ALLOWED = Object.freeze([
  'vault', 'orchestrator', 'inspector', 'pipelines', 'parsers',
  'dragoman', 'sandman', 'trunk', 'graph',
]);

const isAllowed = (n) => typeof n === 'string' && ALLOWED.includes(n);

/** Path of `cwd` relative to `root` as components, or null when outside root. */
export function relativeParts(cwd, root) {
  if (typeof cwd !== 'string' || typeof root !== 'string' || !cwd || !root) return null;
  const r = root.replace(/\/+$/, '');
  if (cwd !== r && !cwd.startsWith(r + '/')) return null;
  return cwd.slice(r.length).split('/').filter(Boolean);
}

/** The ELIOT root from the plugin's own directory (<ELIOT>/monitor/mod), or null. */
export function rootFromPluginRoot(pluginRoot) {
  if (typeof pluginRoot !== 'string') return null;
  const m = /^(.*)\/monitor\/mod\/?$/.exec(pluginRoot);
  return m && m[1] ? m[1] : null;
}

/** env ELIOT_AGENT if allowed; else first component of cwd relative to root (daemons/<x> -> x); else null. */
export function resolveAgent({ envAgent, cwd, root }) {
  if (isAllowed(envAgent)) return envAgent;
  const parts = relativeParts(cwd, root);
  if (!parts || parts.length === 0) return null;
  const first = parts[0] === 'daemons' ? parts[1] : parts[0];
  return isAllowed(first) ? first : null;
}

/** Socket path: ELIOT_MONITOR_SOCKET, else $XDG_RUNTIME_DIR/eliot-monitor/mod.sock, else ~/.local/state/... */
export function resolveSocketPath({ envSocket, xdgRuntimeDir, home }) {
  let p = null;
  if (typeof envSocket === 'string' && envSocket.startsWith('/')) p = envSocket;
  else if (typeof xdgRuntimeDir === 'string' && xdgRuntimeDir.startsWith('/')) p = xdgRuntimeDir.replace(/\/+$/, '') + '/eliot-monitor/mod.sock';
  else if (typeof home === 'string' && home.startsWith('/')) p = home.replace(/\/+$/, '') + '/.local/state/eliot-monitor/mod.sock';
  // $.http.fetch socketPath is limited to ~100 bytes and may not hold NUL.
  if (!p || p.includes('\0') || new TextEncoder().encode(p).length > 100) return null;
  return p;
}

/** Display label for the hello `model` field; null when not recognisable. */
export function modelLabel(id) {
  if (typeof id !== 'string') return null;
  const m = /(opus|sonnet|haiku|fable)/i.exec(id);
  return m ? m[1][0].toUpperCase() + m[1].slice(1).toLowerCase() : null;
}
