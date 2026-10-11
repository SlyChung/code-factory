// Content hygiene for the few free-text fields we send (task title, subagent label, tool name).
// eslint-disable-next-line no-control-regex
const CONTROL = /[\u0000-\u001f\u007f-\u009f\u2028\u2029]+/g;

export function stripControl(s) {
  return String(s).replace(CONTROL, ' ');
}

/** Control chars to space, whitespace collapsed, trimmed, cut to `max` code points. */
export function clean(s, max) {
  if (typeof s !== 'string') return '';
  const t = stripControl(s).replace(/\s+/g, ' ').trim();
  return Array.from(t).slice(0, max).join('');
}

export const cleanTitle = (s) => clean(s, 80);
export const cleanToolName = (s) => clean(s, 64).replace(/ /g, '_');
export const cleanLabel = (s) => clean(s, 40);
