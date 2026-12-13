// V20 addendum (package 20), K2: Health's Devices panel gives the Serve command and the address for the port in use
// (static/devices-logic.js phoneRoute, from GET /api/devices' route {public_host, public_port, port}); on 443, or with
// no public_port at all (a collector before package 20), it reads as today.
const test = require("node:test");
const assert = require("node:assert/strict");
const D = require("../static/devices-logic.js");

const HOST = "monitor.example-tailnet.invalid";

test("with public_port 8766: the command and the address carry it", () => {
  const r = D.phoneRoute({ public_host: HOST, public_port: 8766, port: 8799 });
  assert.equal(r.address, "https://" + HOST + ":8766/login");
  assert.deepEqual(r.steps, ["Run this once, yourself: tailscale serve --bg --https=8766 http://127.0.0.1:8799"]);
});

test("with 443 or none: today's text", () => {
  for (const route of [{ public_host: HOST, public_port: 443, port: 8799 }, { public_host: HOST, port: 8799 }]) {
    const r = D.phoneRoute(route);
    assert.equal(r.address, "https://" + HOST + "/login");
    assert.deepEqual(r.steps, ["Run this once, yourself: tailscale serve --bg --https=443 http://127.0.0.1:8799"]);
  }
  const today = D.phoneRoute({ public_host: null, port: 8799 });
  assert.deepEqual(D.phoneRoute({ public_host: null, public_port: 443, port: 8799 }), today);
  assert.match(today.steps.join("\n"), /--https=443 http:\/\/127\.0\.0\.1:8799/);
});

test("still nothing secret, and never Funnel", () => {
  const s = JSON.stringify(D.phoneRoute({ public_host: HOST, public_port: 8766, port: 8799 }));
  assert.doesNotMatch(s, /login#|token|cookie|funnel/i);
});
