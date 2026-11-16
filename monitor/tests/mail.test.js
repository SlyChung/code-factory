// Pure Mail logic (static/logic.js): safe Markdown, the clipboard payload, list ordering/filter/summary,
// selection rules. No DOM.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const L = require("../static/logic.js");
const S = require("./_samples.js");   // the toy factory and its sample data (monitor/samples/)

const snap = S.load("fleet-monitor-handoff", "sample-snapshot.json");
L.configure(S.factory());
const NOW = Date.parse(snap.now);
const ids = (v) => v.items.map((i) => i.msg.id);

test("markdown: empty and blank bodies give no blocks", () => {
  assert.deepEqual(L.parseMarkdown(""), []);
  assert.deepEqual(L.parseMarkdown(null), []);
  assert.deepEqual(L.parseMarkdown("\n \n\n"), []);
});

test("markdown: paragraphs, soft line breaks join, blank line splits", () => {
  assert.deepEqual(L.parseMarkdown("one\ntwo\n\nthree"), [
    { type: "p", inline: [{ type: "text", text: "one two" }] },
    { type: "p", inline: [{ type: "text", text: "three" }] }]);
});

test("markdown: ## heading, bullet list, numbered list", () => {
  const b = L.parseMarkdown("## Blocking\n\n1. first\n2. second\n\n- a\n- b\n");
  assert.deepEqual(b.map((x) => x.type), ["h2", "ol", "ul"]);
  assert.equal(b[0].text, "Blocking");
  assert.equal(b[1].items.length, 2);
  assert.deepEqual(b[2].items, [[{ type: "text", text: "a" }], [{ type: "text", text: "b" }]]);
});

test("markdown: inline code and bold, in paragraphs and in list items (nesting)", () => {
  const b = L.parseMarkdown("Use `retry()` and **cap it** now\n\n- **bold** item with `code`");
  assert.deepEqual(b[0].inline, [{ type: "text", text: "Use " }, { type: "code", text: "retry()" },
    { type: "text", text: " and " }, { type: "bold", text: "cap it" }, { type: "text", text: " now" }]);
  assert.deepEqual(b[1].items[0], [{ type: "bold", text: "bold" }, { type: "text", text: " item with " }, { type: "code", text: "code" }]);
});

test("markdown: fenced code keeps lines and ignores markup inside; an unclosed fence runs to the end", () => {
  assert.deepEqual(L.parseMarkdown("before\n```js\n## not a heading\n- not a list\n```\nafter"), [
    { type: "p", inline: [{ type: "text", text: "before" }] },
    { type: "code", text: "## not a heading\n- not a list" },
    { type: "p", inline: [{ type: "text", text: "after" }] }]);
  assert.deepEqual(L.parseMarkdown("```\nx\ny"), [{ type: "code", text: "x\ny" }]);
});

test("markdown: a wrapped list item continues; list then paragraph ends the list", () => {
  const b = L.parseMarkdown("- one\n  more\n- two\nplain");
  assert.equal(b[0].items[0][0].text, "one more");
  assert.equal(b[1].type, "p");
});

test("markdown: hostile input stays literal text", () => {
  const src = "<script>alert(1)</script>\n\n[x](javascript:alert(1)) ![i](http://e/x.png) <img src=x onerror=1>\n\n- <b>hi</b>\n\n**unclosed and `tick";
  const b = L.parseMarkdown(src);
  const flat = JSON.stringify(b);
  assert.deepEqual(b.map((x) => x.type), ["p", "p", "ul", "p"]);
  assert.match(b[0].inline[0].text, /^<script>alert\(1\)<\/script>$/);
  assert.match(b[1].inline[0].text, /\[x\]\(javascript:alert\(1\)\) !\[i\]\(http:\/\/e\/x\.png\) <img src=x onerror=1>/);
  assert.equal(b[2].items[0][0].text, "<b>hi</b>");
  assert.equal(b[3].inline.every((n) => n.type === "text"), true);
  assert.doesNotMatch(flat, /"type":"(a|img|html|link|image)"/);
});

test("markdown: # and ### lines are not headings (only ##), and the sample bodies parse", () => {
  assert.equal(L.parseMarkdown("# one")[0].type, "p");
  assert.equal(L.parseMarkdown("### three")[0].type, "p");
  snap.mail.forEach((m) => assert.ok(Array.isArray(L.parseMarkdown(m.body_md))));
});

test("copyPayload: exact template for the sample's first message", () => {
  const m = snap.mail[0];
  assert.equal(L.copyPayload(m),
    "# " + m.subject + "\n\nFrom: " + m.from_name + " (" + m.from_kind + " · " + m.from_model + ")\n" +
    "Received: Fri 09 Oct 08:57 · " + m.id + "\n\n" + m.body_md);
  assert.equal(L.copyPayload(m).split("\n").slice(0, 5).join("\n"),
    "# 17 threads skipped on label mismatch\n\nFrom: pipeworks › gmail_ingest (subagent · Haiku)\nReceived: Fri 09 Oct 08:57 · msg-0418\n");
});

test("formatReceived: uses the string's own wall clock, not the offset or the browser zone", () => {
  assert.equal(L.formatReceived("2026-10-09T07:49:42-04:00"), "Fri 09 Oct 07:49");
  assert.equal(L.formatReceived("2026-01-01T00:05:00+13:00"), "Thu 01 Jan 00:05");
  assert.equal(L.formatReceived("nonsense"), "");
});

test("copiedText and the blocked message", () => {
  assert.equal(L.copiedText("design", "abcé"), "Copied for Claude Design · Markdown, 4 chars");
  assert.equal(L.copiedText("text", "\u{1F600}x"), "Copied text · 2 chars");
  assert.equal(L.CLIPBOARD_BLOCKED, "Clipboard blocked here. Open the preview below and select the text.");
});

test("mailView: newest first, filter, counts, summary and oldest age for the sample", () => {
  const u = L.mailView(snap.mail, "unhandled", NOW), a = L.mailView(snap.mail, "all", NOW);
  assert.deepEqual(ids(u), ["msg-0418", "msg-0415", "msg-0412"]);
  assert.deepEqual(ids(a), ["msg-0418", "msg-0415", "msg-0412", "msg-0409", "msg-0401"]);
  assert.equal(u.summary, "3 unhandled · oldest 1h 12m");
  assert.equal(u.oldestText, "1h 12m");
  assert.equal(u.oldestOld, true);
  assert.deepEqual([u.unhandledCount, u.allCount], [3, 5]);
  assert.deepEqual(u.items.map((i) => i.ageText), ["4m", "22m", "1h 12m"]);
  assert.deepEqual(u.items.map((i) => i.old), [false, false, true]);
  assert.deepEqual(a.items.slice(3).map((i) => i.tagText), ["report · handled", "report · handled"]);
  assert.deepEqual(a.items.slice(3).map((i) => i.old), [false, false]); // handled is never amber
});

test("mailView: order is by received_at, not array order; none unhandled", () => {
  const shuffled = snap.mail.slice().reverse();
  assert.deepEqual(ids(L.mailView(shuffled, "all", NOW)), ["msg-0418", "msg-0415", "msg-0412", "msg-0409", "msg-0401"]);
  const done = snap.mail.map((m) => Object.assign({}, m, { handled: true }));
  const v = L.mailView(done, "unhandled", NOW);
  assert.equal(v.items.length, 0);
  assert.equal(v.summary, "0 unhandled");
  assert.equal(v.oldestText, null);
  assert.equal(L.mailView([], "all", NOW).allCount, 0);
});

test("mailView: amber age starts at exactly one hour", () => {
  const m = Object.assign({}, snap.mail[0], { received_at: new Date(NOW - 3600000).toISOString() });
  assert.equal(L.mailView([m], "unhandled", NOW).items[0].old, true);
  const m2 = Object.assign({}, m, { received_at: new Date(NOW - 3599000).toISOString() });
  assert.equal(L.mailView([m2], "unhandled", NOW).items[0].old, false);
});

test("resolveSelection: wanted id wins when it exists, else newest in the filter, else null", () => {
  assert.equal(L.resolveSelection(snap.mail, "unhandled", null), "msg-0418");
  assert.equal(L.resolveSelection(snap.mail, "all", null), "msg-0418");
  assert.equal(L.resolveSelection(snap.mail, "unhandled", "msg-0412"), "msg-0412");
  assert.equal(L.resolveSelection(snap.mail, "unhandled", "msg-0409"), "msg-0409"); // handled, hidden by the filter, still shown
  assert.equal(L.resolveSelection(snap.mail, "unhandled", "msg-9999"), "msg-0418");
  assert.equal(L.resolveSelection([], "all", null), null);
  const done = snap.mail.map((m) => Object.assign({}, m, { handled: true }));
  assert.equal(L.resolveSelection(done, "unhandled", null), null);
  assert.equal(L.resolveSelection(done, "all", null), "msg-0418");
});

test("nextAfterHandled: the next older one, else the one above, else none", () => {
  const order = ["a", "b", "c"];
  assert.equal(L.nextAfterHandled(order, "a"), "b");
  assert.equal(L.nextAfterHandled(order, "b"), "c");
  assert.equal(L.nextAfterHandled(order, "c"), "b");
  assert.equal(L.nextAfterHandled(["a"], "a"), null);
  assert.equal(L.nextAfterHandled([], "a"), null);
});

test("mailKicker", () => {
  assert.equal(L.mailKicker(snap.mail[2]), "UNHANDLED · DESIGN BRIEF");
  assert.equal(L.mailKicker(snap.mail[3]), "HANDLED · REPORT");
});

test("collector mail: tag '' and null from_kind/from_model are handled (payload, kicker, list tag)", () => {
  const m = Object.assign({}, snap.mail[0], { tag: "", from_kind: null, from_model: null, handled: false });
  assert.match(L.copyPayload(m), /\nFrom: [^\n(]*\n/);
  assert.doesNotMatch(L.copyPayload(m), /null|undefined/);
  assert.equal(L.copyPayload(Object.assign({}, m, { from_kind: "core" })).split("\n")[2], "From: " + m.from_name + " (core)");
  assert.equal(L.copyPayload(Object.assign({}, m, { from_model: "Opus" })).split("\n")[2], "From: " + m.from_name + " (Opus)");
  assert.equal(L.copyPayload(Object.assign({}, m, { from_kind: "core", from_model: "Opus" })).split("\n")[2], "From: " + m.from_name + " (core · Opus)");
  assert.equal(L.mailKicker(m), "UNHANDLED");
  assert.equal(L.mailKicker(Object.assign({}, m, { handled: true })), "HANDLED");
  const v = L.mailView([m, Object.assign({}, m, { id: "b", handled: true })], "all", Date.parse(snap.now));
  assert.deepEqual(v.items.map((i) => i.tagText).sort(), ["", "handled"]);
  assert.deepEqual(L.fromParts(m), []);
});

// ---- v17.1 (K5): the Reply box under an open letter
test("v17.1: the Reply box is hidden while the Handled switch is off, and for no letter", () => {
  const on = { enabled: true, max_chars: 8000, openings: ["a fix in your repo", "a decision", "awareness, no action", "a reply",
    "a vault update"], default: "awareness, no action" };
  const msg = { id: "2026-10-08-relabel", handled: false };
  assert.equal(L.replyBox({ reply: Object.assign({}, on, { enabled: false }) }, msg), null);
  assert.equal(L.replyBox({}, msg), null, "an older collector: no box");
  assert.equal(L.replyBox({ reply: on }, null), null);
  const box = L.replyBox({ reply: on }, msg);
  assert.deepEqual(box.openings, on.openings);
  assert.equal(box.asking, "awareness, no action");
  assert.equal(box.markHandled, true, "ticked by default");
  assert.equal(box.showTick, true);
  assert.equal(L.replyBox({ reply: on }, { id: "x", handled: true }).showTick, false, "already handled: nothing to tick");
});

test("v17.1: the count against the cap, and the request one Send makes", () => {
  assert.deepEqual(L.replyCount("", 8000), { text: "0 / 8000", over: false, empty: true });
  assert.deepEqual(L.replyCount("x".repeat(8001), 8000), { text: "8001 / 8000", over: true, empty: false });
  assert.deepEqual(L.replyRequest("2026-10-08 relabel", "Go ahead.", "a decision", false), {
    url: "/api/mail/2026-10-08%20relabel/reply", method: "POST",
    body: JSON.stringify({ body: "Go ahead.", asking: "a decision", handled: false }) });
  assert.equal(L.replyResult({ written: "pipeworks/2026-10-09-amelia-re-x.md", poke: "poked fleet-pipeworks", handled: "moved" }),
    "Reply filed: pipeworks/2026-10-09-amelia-re-x.md · poked fleet-pipeworks · the original filed");
  assert.equal(L.replyResult({ written: "pipeworks/n.md", poke: "failed: OSError", handled: "left", failed: "poke" }),
    "Reply filed: pipeworks/n.md · the poke failed: poke it by hand");
  assert.equal(L.replyResult({ error: "the reply could not be written; nothing was filed", step: "write" }),
    "Not sent (write): the reply could not be written; nothing was filed");
});
