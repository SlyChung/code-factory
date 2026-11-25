// v18.5 (K5): the owner's Mail page folds a flood. Letters to the owner from one sender with one subject within an
// hour show as one row with a count. Nothing is filed, moved or deleted: the counts of what waits are unchanged.
const test = require("node:test");
const assert = require("node:assert/strict");
const L = require("../static/logic.js");
const S = require("./_samples.js");

L.configure(S.factory());
const NOW = Date.parse("2026-11-25T15:00:00Z");
const at = (minAgo) => new Date(NOW - minAgo * 60000).toISOString();
function letter(n, minAgo, subject, from) {
  return { id: "msg-" + n, from: from || "watcher", from_name: from || "watcher", subject: subject,
    received_at: at(minAgo), handled: false, tag: "" };
}

test("seventy alike are one row of 70, and the counts are unchanged", () => {
  const mail = [];
  for (let i = 0; i < 70; i++) mail.push(letter(i, 2 + i / 10, "fleet alarm: a session is down"));
  const v = L.mailView(mail, "unhandled", NOW);
  assert.equal(v.rows.length, 1);
  assert.equal(v.rows[0].count, 70);
  assert.equal(v.rows[0].msg.id, "msg-0", "the row opens the newest");
  assert.equal(v.rows[0].ids.length, 70);
  assert.equal(v.unhandledCount, 70);
  assert.equal(v.items.length, 70, "every letter is still listed underneath");
  assert.match(v.summary, /^70 unhandled/);
});

test("the oldest and newest times show", () => {
  const mail = [letter(1, 2, "fleet alarm"), letter(2, 9, "fleet alarm"), letter(3, 5, "fleet alarm")];
  const row = L.mailView(mail, "unhandled", NOW).rows[0];
  assert.equal(row.newestText, "2m");
  assert.equal(row.oldestText, "9m");
  assert.equal(row.ageText, "2m–9m");
});

test("two different subjects are two rows", () => {
  const mail = [letter(1, 2, "fleet alarm"), letter(2, 3, "fleet alarm"), letter(3, 4, "a reply owed")];
  const v = L.mailView(mail, "unhandled", NOW);
  assert.deepEqual(v.rows.map((r) => [r.msg.subject, r.count]), [["fleet alarm", 2], ["a reply owed", 1]]);
});

test("another sender, or more than an hour apart, is another row", () => {
  const mail = [letter(1, 2, "fleet alarm"), letter(2, 3, "fleet alarm", "keeper"), letter(3, 2 + 61, "fleet alarm")];
  const v = L.mailView(mail, "unhandled", NOW);
  assert.deepEqual(v.rows.map((r) => [r.msg.id, r.count]), [["msg-1", 1], ["msg-2", 1], ["msg-3", 1]]);
});

test("a single letter is a row of one with its own age", () => {
  const v = L.mailView([letter(1, 5, "hello")], "unhandled", NOW);
  assert.equal(v.rows[0].count, 1);
  assert.equal(v.rows[0].ageText, "5m");
});
