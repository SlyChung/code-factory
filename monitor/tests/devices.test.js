// v16.4: remembered devices on the page. Pure logic (static/devices-logic.js): the lifetimes the login form and "Add a
// device" offer, each device's row on Health (name, this one, made, last seen, expiry, "never" for none), a pairing
// code as it is shown. No DOM. The login's own lines are tested in tests/login.test.js.
const test = require("node:test");
const assert = require("node:assert/strict");
const D = require("../static/devices-logic.js");

const NOW = Date.UTC(2026, 10, 7, 12, 0) / 1000;
const DAY = 86400;

test("the lifetimes offered, the factory's default first chosen", () => {
  assert.deepEqual(D.lifetimes({ lifetimes: [30, 90, 365, "never"], device_days: 90 }),
    [{ value: 30, label: "30 days", on: false }, { value: 90, label: "90 days", on: true },
      { value: 365, label: "1 year", on: false }, { value: "never", label: "Never", on: false }]);
  assert.equal(D.lifetimes({ lifetimes: [30, 90, 365, "never"], device_days: "never" })[3].on, true);
  assert.equal(D.lifetimes({ lifetimes: [30, 90, 365, "never"], device_days: 45 }).filter((o) => o.on).length, 0,
    "a default the form does not offer: none chosen, the server's default applies");
  assert.deepEqual(D.lifetimes(null).map((o) => o.value), [30, 90, 365, "never"]);
});

test("each device's row: this one marked, made, last seen, its expiry or never", () => {
  const rows = D.rows({ now: NOW, devices: [
    { id: "aaaaaaaaaaaa", name: "Safari on iPhone", made: NOW - 40 * DAY, seen: NOW - 3600, expires: null, this: false },
    { id: "bbbbbbbbbbbb", name: "the desk", made: NOW - 2 * DAY, seen: NOW, expires: NOW + 88 * DAY, this: true },
  ] }, { utc: true });
  assert.deepEqual(rows.map((r) => [r.name, r.this, r.made, r.seen, r.expires]), [
    ["Safari on iPhone", false, "2026-09-28", "1 h ago", "never"],
    ["the desk", true, "2026-11-05", "now", "2027-02-03"],
  ]);
  assert.deepEqual(rows.map((r) => r.label), ["Safari on iPhone", "the desk · this one"]);
});

test("last seen reads in plain words", () => {
  assert.equal(D.ago(NOW, NOW - 30), "now");
  assert.equal(D.ago(NOW, NOW - 5 * 60), "5 min ago");
  assert.equal(D.ago(NOW, NOW - 3 * 3600), "3 h ago");
  assert.equal(D.ago(NOW, NOW - 3 * DAY), "3 days ago");
});

test("a pairing code is shown in two fours, and read back however it is typed", () => {
  assert.equal(D.codeText("ABCD2345"), "ABCD 2345");
  assert.equal(D.codeLeft(NOW, NOW + 300), "valid 5 min");
  assert.equal(D.codeLeft(NOW, NOW + 61), "valid 2 min");
  assert.equal(D.codeLeft(NOW, NOW - 1), "expired");
});
