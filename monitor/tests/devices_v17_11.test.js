// v17.11 (K5): the dashboard says how to open it on a phone (static/devices-logic.js phoneRoute).
const test = require("node:test");
const assert = require("node:assert/strict");
const D = require("../static/devices-logic.js");

test("with monitor.public_host unset: the README's steps, this factory's port, and the factory.toml line to add", () => {
  const r = D.phoneRoute({ public_host: null, port: 8799 });
  assert.equal(r.address, null);
  const all = r.steps.join("\n");
  assert.match(all, /\[monitor\]\npublic_host = "<this server's MagicDNS name>"/);
  assert.match(all, /tailscale serve --bg --https=443 http:\/\/127\.0\.0\.1:8799/);
  for (const needle of ["HTTPS", "MagicDNS", "Tailscale app", "same tailnet", "Add a device", "restart the monitor"])
    assert.ok(all.includes(needle), needle);
});

test("with it set: the phone's address and the one tailscale serve line", () => {
  const r = D.phoneRoute({ public_host: "monitor.example-tailnet.invalid", port: 8799 });
  assert.equal(r.address, "https://monitor.example-tailnet.invalid/login");
  assert.deepEqual(r.steps, ["Run this once, yourself: tailscale serve --bg --https=443 http://127.0.0.1:8799"]);
});

test("nothing secret: no token, no cookie, nothing but the host and the port", () => {
  for (const host of [null, "monitor.example-tailnet.invalid"]) {
    const s = JSON.stringify(D.phoneRoute({ public_host: host, port: 8799 }));
    assert.doesNotMatch(s, /login#|token|cookie/i);
  }
  assert.equal(D.phoneRoute(null), null);
});
