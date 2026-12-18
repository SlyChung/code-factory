// "I'm here" and the poke (v18.4, K6 and K7), on every page. Pure logic, no DOM: the time left, the fixed bodies the
// page sends (a length from the collector's list, an agent's name, nothing typed), and what a poke's answer means.
// static/app.js draws it; tests/presence_v18_4.test.js tests this file in node.
(function (root) {
  "use strict";

  // "You're here · 42 min left" while the window is open (whole minutes, rounded up); null otherwise
  function leftText(st, nowSec) {
    if (!st || !st.open || typeof st.until !== "number") return null;
    var min = Math.max(1, Math.ceil((st.until - nowSec) / 60));
    return "You're here · " + min + " min left";
  }
  function lengths(st) { return (st && Array.isArray(st.lengths)) ? st.lengths.slice() : []; }
  function hereBody(minutes) { return { minutes: minutes }; }
  function endBody() { return { end: true }; }
  function pokeBody(agent, anyway) { return anyway ? { agent: agent, anyway: true } : { agent: agent }; }
  // a poke's answer: {done, text}, {ask} (the usage gate is shut: the owner says yes first), or {error}
  function pokeResult(status, doc) {
    if (status === 200 && doc) return { done: true, text: doc.poke };
    if (status === 409 && doc && doc.ask) return { ask: doc.ask };
    if (doc && doc.error) return { error: doc.error };
    return { error: "not poked (" + status + ")" };
  }

  // V20 halt review, H-11: the words to show beside the Poke button, the refusal's (a 409's error, or the kit's own
  // "not poked: ..." line, the halt's included); v20.4 (K3): a poke done says what happened too, sent or not and why
  function pokeNote(r) {
    if (!r) return null;
    if (r.error) return r.error;
    return r.done && r.text ? r.text : null;      // v20.4 (K3): sent, or not sent and why, always said
  }

  // Package 19 (M-8): the halt read as lifted, from the page's last reading (before) to this one (after): halted
  // before, not now (a halt event or a snapshot without it). A refused poke's note clears then.
  function haltLifted(before, after) {
    return !!(before && before.halted) && !(after && after.halted);
  }

  var api = { leftText: leftText, lengths: lengths, hereBody: hereBody, endBody: endBody, pokeBody: pokeBody,
    pokeResult: pokeResult, pokeNote: pokeNote, haltLifted: haltLifted };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PresenceLogic = api;
})(this);
