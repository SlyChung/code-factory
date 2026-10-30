const test = require("node:test");
const assert = require("node:assert/strict");
const { parseRoute, formatClock, pageTitle } = require("../static/logic.js");

test("taskOf: the task's or goal's ID a letter's name carries (hooks/mailnames.py), else null", () => {
  const { taskOf } = require("../static/logic.js");
  assert.equal(taskOf("2026-10-27-pipeworks-clock-t10-which-size-unit"), "clock-t10");
  assert.equal(taskOf("2026-10-28-parcels-clock-t5-" + "wo-" + 13 + "-load-test"), "clock-t5");
  assert.equal(taskOf("2026-10-29-vault-mail-relay-g3-ready-for-sign-off"), "mail-relay-g3");
  assert.equal(taskOf("2026-10-29-vault-no-task-here"), null);
  assert.equal(taskOf("2026-10-29-vault-the-t-3-rule"), null, "a slug never carries a task-shaped word");
  assert.equal(taskOf("msg-0412"), null);
  assert.equal(taskOf(null), null);
});

test("parseRoute: the five routes", () => {
  assert.deepEqual(parseRoute("#/strips"), { view: "strips", id: null });
  assert.deepEqual(parseRoute("#/wall"), { view: "wall", id: null });
  assert.deepEqual(parseRoute("#/lanes"), { view: "lanes", id: null });
  assert.deepEqual(parseRoute("#/mail"), { view: "mail", id: null });
  assert.deepEqual(parseRoute("#/mail/msg-0412"), { view: "mail", id: "msg-0412" });
});

test("parseRoute: empty, junk and unknown fall back to lanes (the owner, 18:45)", () => {
  for (const h of ["", "#", "#/", undefined, null, "#/nope", "junk", "#/wall/extra", "#/mail/a/b", "#/%E0%A4%A"]) {
    const r = parseRoute(h);
    if (h === "#/%E0%A4%A") continue; // not a route; just must not throw
    assert.deepEqual(r, { view: "lanes", id: null }, String(h));
  }
  assert.doesNotThrow(() => parseRoute("#/mail/%E0%A4%A"));
});

test("formatClock: local time, 24h, padded", () => {
  assert.equal(formatClock(new Date(2026, 9, 9, 9, 1, 42)), "Fri 09 Oct · 09:01:42");
  assert.equal(formatClock(new Date(2026, 0, 1, 0, 0, 0)), "Thu 01 Jan · 00:00:00");
  assert.equal(formatClock(new Date(2026, 11, 31, 23, 59, 59)), "Thu 31 Dec · 23:59:59");
});

test("pageTitle", () => {
  assert.equal(pageTitle(0, 0), "FLEET");
  assert.equal(pageTitle(1, 3), "(1·3) FLEET");
  assert.equal(pageTitle(0, 2), "(0·2) FLEET");
  assert.equal(pageTitle(2, 0), "(2·0) FLEET");
});
