// The snapshot's `factory` block: the page names the owner and orders each section by it, with generic fallbacks
// until one arrives (static/logic.js and static/health-logic.js configure()). Own process: configure is module state.
const test = require("node:test");
const assert = require("node:assert/strict");
const L = require("../static/logic.js");
const H = require("../static/health-logic.js");
const S = require("./_samples.js");

const agent = (name, kind) => ({ id: name, name, kind, state: "idle", state_since: "2026-10-09T09:00:00-04:00",
  last_update: "2026-10-09T09:00:00-04:00" });
const names = (sec) => sec.items.map((i) => i.agent.name);
const AGENTS = [agent("orchestrator", "core"), agent("vault", "core"), agent("parcels", "trade"), agent("pipeworks", "trade"),
  agent("sandpit", "daemon"), agent("dragline", "daemon")];

test("without a factory block: core roles in their usual order, everyone else by name, the owner is 'owner'", () => {
  const s = L.sections(AGENTS);
  assert.deepEqual(s.map(names), [["vault", "orchestrator"], ["parcels", "pipeworks"], ["dragline", "sandpit"]]);
  assert.deepEqual(L.owner(), { mailbox: "owner", name: "Owner" });
  assert.equal(H.GROUPS[H.GROUPS.length - 1], "owner");
  assert.equal(H.METRICS.toA.label, "Letters to Owner per working day");
  assert.equal(L.pageTitle(0, 0), "FLEET");
});

test("with one: the roster's order within each section, the owner's mailbox and name everywhere", () => {
  const f = S.factory();
  L.configure(f);
  H.configure(f);
  assert.deepEqual(L.sections(AGENTS).map(names), [["vault", "orchestrator"], ["pipeworks", "parcels"], ["dragline", "sandpit"]]);
  assert.deepEqual(L.owner(), { mailbox: "amelia", name: "Amelia" });
  assert.equal(H.GROUPS.length, 7);
  assert.equal(H.GROUPS[6], "amelia");
  assert.equal(H.SHORT.amelia, "amelia");
  assert.equal(H.SHORT.owner, undefined);
  assert.equal(H.METRICS.toA.label, "Letters to Amelia per working day");
  assert.equal(H.METRICS.wA.label, "Words to Amelia per day with any");
  L.configure({ title: "TOYS" });
  assert.equal(L.pageTitle(0, 0), "TOYS");
  assert.equal(L.pageTitle(2, 1), "(2·1) TOYS");
  L.configure({ title: "FLEET" });
});

test("a block without a roster or owner, or none at all, keeps what was set", () => {
  L.configure(undefined);
  L.configure({ owner: { mailbox: "" } });
  H.configure({});
  assert.deepEqual(L.owner(), { mailbox: "amelia", name: "Amelia" });
  assert.equal(H.GROUPS[6], "amelia");
  L.configure({ owner: { mailbox: "zed" } });     // no name: the mailbox, capitalised
  assert.deepEqual(L.owner(), { mailbox: "zed", name: "Zed" });
});
