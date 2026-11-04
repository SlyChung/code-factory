"""Token efficiency (v15): the figures the Efficiency screen shows, computed from the ledger and the records, never
stored. Pure functions here; the collector feeds them. Standard library only.

K1 · Weighted tokens
  A weighted token is each kind of token times its weight (monitor.token_weights: input 1, output 5, cache read 0.1,
  cache write 1.25, the API's price ratios as a stand-in) times the model's (monitor.model_weights: Opus 5, Sonnet 3,
  Haiku 1). Applied here, when a figure is computed: changing a weight recomputes every week that has passed.

  The fit: weekly-limit points per million weighted tokens. Over each pair of consecutive meter readings in one week,
  the meter moved by Δ points while the fleet spent x weighted tokens in h hours:

      Δ = slope × x / 10^6 + rate × h

  fitted by least squares. `slope` is what a million of the fleet's weighted tokens costs of the week; `rate` soaks up
  the steady use outside the fleet (design and cloud sessions, which the plugin never sees) so it does not inflate the
  slope. r² and the number of intervals say how good it is; under MIN_READINGS intervals there is no fit, and the screen
  says why rather than guess.

  The residual: the meter's points minus slope × the fleet's tokens, the share outside the fleet. Shown as its own
  slice, never spread over the agents; when the fit gives the fleet more than the meter read, it reads 0 and says so.
"""
import math

KINDS = ("input", "output", "cache_read", "cache_write")
KIND_NAMES = {"input": "input", "output": "output", "cache_read": "cache read", "cache_write": "cache write"}
MODELS = ("opus", "fable", "sonnet", "haiku")
MIN_READINGS = 8


def model_weight(model, model_weights):
    w = model_weights or {}
    return float(w.get((model or "").lower(), w.get("default", 3)))


def weigh(row, token_weights, model_weights):
    """One ledger row ({model, input, output, cache_read, cache_write} or a weighted_only row with its `w`) -> weighted
    tokens."""
    if row.get("weighted_only"):
        return row.get("w") or 0
    kinds = sum(float(token_weights.get(k, 0)) * (row.get(k) or 0) for k in KINDS)
    return kinds * model_weight(row.get("model"), model_weights)


def _num(v):
    return ("%g" % v) if isinstance(v, (int, float)) else str(v)


def weights_text(token_weights, model_weights):
    """The weights in use, as the screen names them."""
    kinds = " · ".join("%s %s" % (KIND_NAMES[k], _num(token_weights.get(k, 0))) for k in KINDS)
    mw = model_weights or {}
    models = " · ".join("%s %s" % (m.capitalize(), _num(mw[m])) for m in MODELS if m in mw)
    other = (" · other %s" % _num(mw["default"])) if "default" in mw else ""
    return "%s; %s%s" % (kinds, models, other)


def intervals(samples, fleet_between):
    """samples: [(t, used_pct, week)] meter readings in time order (week: anything naming the week, its reset time);
    fleet_between(t0, t1) -> the fleet's weighted tokens in (t0, t1]. -> [(hours, weighted tokens, Δ points)], one per
    pair of consecutive readings in the same week (a pair across a reset says nothing about the fleet)."""
    out = []
    for (t0, u0, w0), (t1, u1, w1) in zip(samples, samples[1:]):
        if w0 != w1 or t1 <= t0:
            continue
        out.append(((t1 - t0) / 3600.0, float(fleet_between(t0, t1)), float(u1) - float(u0)))
    return out


def fit(ivs, min_n=MIN_READINGS):
    """Least squares Δ = slope × x/10^6 + rate × h. -> {slope, rate, r2, n, se} or {slope: None, n, reason}."""
    n = len(ivs)
    if n < min_n:
        return {"slope": None, "n": n, "reason": "too few readings to fit: %d of the %d needed" % (n, min_n)}
    xs = [x / 1e6 for _, x, _ in ivs]
    hs = [h for h, _, _ in ivs]
    ys = [y for _, _, y in ivs]
    if not any(xs):
        return {"slope": None, "n": n, "reason": "no fleet tokens in the readings' intervals"}
    sxx, shh, sxh = sum(x * x for x in xs), sum(h * h for h in hs), sum(x * h for x, h in zip(xs, hs))
    sxy, shy = sum(x * y for x, y in zip(xs, ys)), sum(h * y for h, y in zip(hs, ys))
    det = sxx * shh - sxh * sxh
    if abs(det) < 1e-12 * max(1.0, sxx * shh):
        # the fleet's tokens and the hours move together (every interval alike): the two cannot be told apart, so the
        # meter's movement is all given to the fleet
        slope, rate = sxy / sxx, 0.0
    else:
        slope = (sxy * shh - shy * sxh) / det
        rate = (shy * sxx - sxy * sxh) / det
    pred = [slope * x + rate * h for x, h in zip(xs, hs)]
    ss_res = sum((y - p) ** 2 for y, p in zip(ys, pred))
    mean = sum(ys) / n
    ss_tot = sum((y - mean) ** 2 for y in ys)
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else (1.0 if ss_res < 1e-12 else 0.0)
    se = None
    if n > 2 and abs(det) >= 1e-12 * max(1.0, sxx * shh):
        se = math.sqrt(max(0.0, ss_res / (n - 2)) * shh / det)
    return {"slope": slope, "rate": rate, "r2": r2, "n": n, "se": se}


def residual(meter_pct, fleet_weighted, f):
    """The meter's points minus what the fit gives the fleet's tokens: the share outside the fleet. Never below 0
    without saying so (`over`: the fit gives the fleet more than the meter read). None when there is no fit."""
    if not f or f.get("slope") is None:
        return None
    r = float(meter_pct) - f["slope"] * fleet_weighted / 1e6
    return {"pct": round(max(0.0, r), 6), "over": r < 0}


def share_of_week(weighted, f):
    """What `weighted` tokens cost of the weekly limit, in points, with the fit's quality: {pct, err, r2, n}; `err` is
    one standard error of the slope, in the same points. None when there is no fit."""
    if not f or f.get("slope") is None:
        return None
    se = f.get("se")
    return {"pct": f["slope"] * weighted / 1e6, "err": None if se is None else se * weighted / 1e6,
            "r2": f["r2"], "n": f["n"]}
