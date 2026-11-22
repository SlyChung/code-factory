// v17.11 (K2): one outlier does not set a chart's scale. The one rule every chart of one value per day or per hour uses
// (Health's daily panel and sparklines, Efficiency's daily chart and lines); a chart of shares or percentages does not.
// No DOM. Browser: window.ScaleLogic; node: module.exports.
(function () {
  "use strict";
  // The rule's numbers (one edit undoes each): when the window's largest value is more than `factor` times `room` x the
  // `percentile` of the rest of the window (without it), the axis tops out at that `room` x `percentile`, rounded up
  // to the chart's next step. From four values up.
  var OUTLIER = { factor: 2, percentile: 0.95, room: 1.5 };

  // The p-th percentile by linear interpolation between the closest ranks.
  function percentile(values, p) {
    var s = values.slice().sort(function (a, b) { return a - b; }), n = s.length;
    if (!n) return 0;
    var pos = p * (n - 1), lo = Math.floor(pos), hi = Math.min(n - 1, lo + 1);
    return s[lo] + (pos - lo) * (s[hi] - s[lo]);
  }
  // -> {top, clipped, max}: round(max) as before, or with an outlier the robust ceiling, round(room x percentile).
  // round: the chart's own "next step up" (its nice top). full: the chart's "full scale" switch, as before.
  function ceiling(values, round, full) {
    var vs = (values || []).filter(function (v) { return typeof v === "number" && isFinite(v) && v >= 0; });
    var max = vs.reduce(function (m, v) { return v > m ? v : m; }, 0);
    var before = { top: round(max), clipped: false, max: max };
    if (full || vs.length < 4) return before;
    // #32's follow-up 1: the largest value is judged against the rest of the window without it, so a short series
    // (14 points, a 7-day window) is clipped too; two far values still set the scale (the rest holds one of them)
    var rest = vs.slice().sort(function (a, b) { return a - b; }).slice(0, -1);
    var robust = OUTLIER.room * percentile(rest, OUTLIER.percentile);
    if (!(robust > 0) || max <= OUTLIER.factor * robust) return before;
    return { top: round(robust), clipped: true, max: max };
  }
  // A value on an axis that tops out at top: its height as a fraction (at most 1), whether it is over the top, and the
  // real number to draw beside its break mark. format: the chart's number format.
  function mark(v, top, format) {
    var over = top > 0 && v > top;
    return { y: top > 0 ? Math.min(1, v / top) : 0, over: over,
      label: over ? (format ? format(v) : Number(v).toLocaleString("en-US")) : null };
  }

  var api = { OUTLIER: OUTLIER, percentile: percentile, ceiling: ceiling, mark: mark };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.ScaleLogic = api;
})();
