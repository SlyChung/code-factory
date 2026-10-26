// Agent-name resolution. Pure: no I/O. The cwd and any path are never sent; only the name.
// An agent name is a roster stem. The collector drops names that are not on its roster, so the mod needs no list.
export const STEM = /^[a-z][a-z0-9_]{0,63}$/;
// The kit's own folder under the root: never an agent.
const OWN_DIR = 'monitor';

const isStem = (n) => typeof n === 'string' && STEM.test(n);

/** Path of `cwd` relative to `root` as components, or null when outside root. */
export function relativeParts(cwd, root) {
  if (typeof cwd !== 'string' || typeof root !== 'string' || !cwd || !root) return null;
  const r = root.replace(/\/+$/, '');
  if (cwd !== r && !cwd.startsWith(r + '/')) return null;
  return cwd.slice(r.length).split('/').filter(Boolean);
}

/** The root from the plugin's own directory (<root>/monitor/mod), or null. */
export function rootFromPluginRoot(pluginRoot) {
  if (typeof pluginRoot !== 'string') return null;
  const m = /^(.*)\/monitor\/mod\/?$/.exec(pluginRoot);
  return m && m[1] ? m[1] : null;
}

/** env FACTORY_AGENT if a stem; else first component of cwd relative to root (daemons/<x> -> x) if a stem; else null. */
export function resolveAgent({ envAgent, cwd, root }) {
  if (isStem(envAgent)) return envAgent;
  const parts = relativeParts(cwd, root);
  if (!parts || parts.length === 0) return null;
  const first = parts[0] === 'daemons' ? parts[1] : parts[0];
  return isStem(first) && first !== OWN_DIR ? first : null;
}

/** Socket path: FACTORY_MONITOR_SOCKET, else $XDG_RUNTIME_DIR/factory-monitor/mod.sock, else ~/.local/state/... */
export function resolveSocketPath({ envSocket, xdgRuntimeDir, home }) {
  let p = null;
  if (typeof envSocket === 'string' && envSocket.startsWith('/')) p = envSocket;
  else if (typeof xdgRuntimeDir === 'string' && xdgRuntimeDir.startsWith('/')) p = xdgRuntimeDir.replace(/\/+$/, '') + '/factory-monitor/mod.sock';
  else if (typeof home === 'string' && home.startsWith('/')) p = home.replace(/\/+$/, '') + '/.local/state/factory-monitor/mod.sock';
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
