// v18.2 (K7): an on-demand agent that is stopped reads "on demand", never "seen ... ago" (static/logic.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const L = require("../static/logic.js");
const S = require("./_samples.js");

const NOW = Date.parse("2026-11-23T10:00:00Z");
const ag = (over) => Object.assign({ id: "orchestrator", name: "orchestrator", kind: "core", parent: null, model: "Opus",
  state: "offline", last_update: "2026-11-23T08:00:00Z", state_since: "2026-11-23T08:00:00Z" }, over);

test("a stopped on-demand agent is on demand", () => {
  L.configure(Object.assign(S.factory(), { on_demand: ["orchestrator"] }));
  assert.equal(L.ageText(ag(), NOW, "lanes"), "on demand");
  assert.equal(L.ageText(ag({ id: "vault", name: "vault" }), NOW, "lanes"), "seen 2h 00m ago", "a standing one is offline");
  assert.equal(L.ageText(ag({ state: "idle", last_update: "2026-11-23T09:59:00Z" }), NOW, "lanes"), "1m 00s",
    "started, it reads as any agent");
});

test("no on_demand in the block, nothing changes", () => {
  L.configure(S.factory());
  assert.equal(L.ageText(ag(), NOW, "lanes"), "seen 2h 00m ago");
});
