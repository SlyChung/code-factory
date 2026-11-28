// v18.7 (K1.5): the factory's MCP server on Health: up (no tone) or down (amber), since when, the last call, today's
// calls by tool. Its own kind, labelled for the summary.
const test = require("node:test");
const assert = require("node:assert/strict");
const H = require("../static/health-logic.js");

test("the server's line is a signal of its own kind, with its tone", () => {
  const up = H.signals({ mcp: { tone: "", text: "the MCP server: up since 09:00 · today 3 calls: status 3" } })
    .filter((s) => s.kind === "mcp");
  assert.equal(up.length, 1);
  assert.equal(up[0].tone, "");
  const down = H.signals({ mcp: { tone: "amber", text: "the MCP server: down since 09:10" } }).filter((s) => s.kind === "mcp");
  assert.equal(down[0].tone, "amber");
});

test("nothing without one", () => {
  assert.deepEqual(H.signals({}).filter((s) => s.kind === "mcp"), []);
});

test("its label", () => {
  assert.equal(H.KIND_LABEL.mcp, "the MCP server");
});
