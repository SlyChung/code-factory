// The toy factory the page tests run against, and the sample data drawn for it (monitor/samples/, as tests/_samples.py).
const fs = require("node:fs");
const path = require("node:path");

const SAMPLES = path.join(__dirname, "..", "samples");
const TOY_ROSTER = [["vault", "core"], ["orchestrator", "core"], ["inspector", "core"], ["pipeworks", "trade"],
  ["parcels", "trade"], ["dragline", "daemon"], ["sandpit", "daemon"], ["trove", "memory"], ["graph", "memory"]];
const TOY_OWNER = "amelia";
const TOY_OWNER_NAME = "Amelia";
const TOY_SESSIONS = ["claude_alpha", "claude_beta", "claude_gamma", "claude_sigma"];

// A sample file's path (parts under samples/).
const file = (...parts) => path.join(SAMPLES, ...parts);
// A sample, decoded.
const load = (...parts) => JSON.parse(fs.readFileSync(file(...parts), "utf8"));
// A sample text file (reference markup).
const text = (...parts) => fs.readFileSync(file(...parts), "utf8");

// The toy factory as the collector's snapshot `factory` block.
function factory() {
  return { name: "Toyworks", title: "FLEET", owner: { name: TOY_OWNER_NAME, mailbox: TOY_OWNER },
    roster: TOY_ROSTER.map(([name, kind]) => ({ name, kind })) };
}

module.exports = { SAMPLES, TOY_ROSTER, TOY_OWNER, TOY_OWNER_NAME, TOY_SESSIONS, file, load, text, factory };
