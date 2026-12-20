// v21.1 (K2, K3): Health's Devices panel says how this browser is signed in (by the front door, with the user's name,
// or as a remembered device), whether the front door is on and why not, and that the devices record could not be read.
// Pure logic (static/devices-logic.js); static/health.js draws these lines. Never a secret or a header's name.
const test = require("node:test");
const assert = require("node:assert/strict");
const D = require("../static/devices-logic.js");

test("signed in by the front door, with the user's name", () => {
  assert.equal(D.signedIn({ signed_in: { by: "front door", user: "owner@example.invalid" } }),
    "This browser: signed in by the front door as owner@example.invalid");
});

test("signed in as a remembered device, by its name", () => {
  assert.equal(D.signedIn({ signed_in: { by: "device", name: "the desk" } }),
    "This browser: a remembered device, the desk");
  assert.equal(D.signedIn({}), null, "an older collector: no line");
});

test("the front door: on, or off and why", () => {
  assert.deepEqual(D.frontDoor({ front_door: { on: true, why: null } }), { text: "Front door: on", fail: false });
  assert.deepEqual(D.frontDoor({ front_door: { on: false, why: "off: the secret file is readable by others (mode 640; it must be 600)" } }),
    { text: "Front door: off: the secret file is readable by others (mode 640; it must be 600)", fail: true });
  assert.deepEqual(D.frontDoor({ front_door: { on: false, why: "off: not set (monitor.front_door_users)" } }),
    { text: "Front door: off: not set (monitor.front_door_users)", fail: false }, "not set is no fault");
  assert.deepEqual(D.frontDoor({ front_door: { on: false, why: "off: no users are listed (monitor.front_door_users)" } }),
    { text: "Front door: off: no users are listed (monitor.front_door_users)", fail: false });
  assert.equal(D.frontDoor({}), null);
});

test("a devices record that could not be read is said", () => {
  assert.equal(D.recordLine({ record: { ok: true, why: null } }), null);
  assert.equal(D.recordLine({ record: { ok: false, why: "the devices record x could not be read (ValueError)" } }),
    "the devices record x could not be read (ValueError)");
  assert.equal(D.recordLine({}), null);
});
