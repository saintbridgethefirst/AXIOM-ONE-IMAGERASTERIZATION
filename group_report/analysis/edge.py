"""Black-to-white transition width: 10-90 % distance across the square's left
and right edges, along the rows, in the rebuilt image (what the dashboard
shows) and in the raw readings (the sensor's step response)."""
import math
import numpy as np
from rebuild import X0, Y0, AHEAD, LEFT, SCANNING_ROW

# The square in the picture crop, mm from the crop's left / top at 100 % print.
SQ_L, SQ_R, SQ_T, SQ_B, HALF = 5.0, 44.7, 4.6, 44.7, 110.3 / 2


def square_edges(g):
    s, cx, cy = g['scale'], g['cx'], g['cy']
    return dict(left=cx + s * (SQ_L - HALF), right=cx + s * (SQ_R - HALF),
                top=cy + s * (HALF - SQ_T), bottom=cy + s * (HALF - SQ_B))


def width_10_90(x, d):
    """10-90 % distance of a monotonic-ish edge profile d(x), levels from its ends."""
    lo, hi = np.nanmedian(d[:4]), np.nanmedian(d[-4:])
    if abs(hi - lo) < 0.4: return np.nan
    t10, t90 = lo + 0.1 * (hi - lo), lo + 0.9 * (hi - lo)
    def cross(t):
        for i in range(len(d) - 1):
            a, b = d[i], d[i + 1]
            if np.isnan(a) or np.isnan(b): continue
            if (a - t) * (b - t) <= 0 and a != b:
                return x[i] + (t - a) / (b - a) * (x[i + 1] - x[i])
        return np.nan
    return abs(cross(t90) - cross(t10))


def image_edge_width(img, g, half=10):
    """Median 10-90 % width over grid rows through the middle half of the square."""
    e = square_edges(g)
    ys = np.arange(e['bottom'] + 0.25 * (e['top'] - e['bottom']), e['top'] - 0.25 * (e['top'] - e['bottom']), 1.0)
    out = []
    for y in ys:
        j = int(math.floor(y - Y0))
        for xe, sign in ((e['left'], 1), (e['right'], -1)):
            xs = np.arange(xe - half, xe + half + 0.01, 1.0)
            idx = np.floor(xs - X0).astype(int)
            prof = img[j, idx]
            if sign < 0: prof = prof[::-1]
            if np.isnan(prof).sum() > 4: continue
            # fill isolated gaps so the crossing search can step over them
            ok = ~np.isnan(prof)
            prof = np.interp(np.arange(len(prof)), np.nonzero(ok)[0], prof[ok])
            out.append(width_10_90(xs - xs[0], prof))
    out = np.array(out, float)
    return float(np.nanmedian(out)), int(np.sum(~np.isnan(out)))


def step_responses(samples, g, sensor=2, half=12):
    """Raw DN3 readings across the square's left edge, row by row: (distance from
    the edge in mm, darkness 0-1, row direction). Distance is along the row,
    positive = inside the square."""
    e = square_edges(g)
    v = np.sort([s['dn'][sensor] for s in samples if s['state'] == SCANNING_ROW])
    lo, hi = v[int(0.02 * (len(v) - 1))], v[int(math.ceil(0.98 * (len(v) - 1)))]
    pts = []
    for s in samples:
        if s['state'] != SCANNING_ROW: continue
        x = s['x'] + AHEAD[sensor] * math.cos(s['th'])
        y = s['y'] + AHEAD[sensor] * math.sin(s['th'])
        if not (e['bottom'] + 5 < y < e['top'] - 5): continue
        d = x - e['left']
        if abs(d) <= half:
            pts.append((d, min(1, max(0, (s['dn'][sensor] - lo) / (hi - lo))), 1 if s['row'] % 2 == 0 else -1))
    return np.array(pts)


def edge_samples(samples, g, sensors=(1, 2, 3), half=15.0):
    """Every reading near the square's two vertical edges, as (d, darkness, v):
    d = signed distance along the row from the edge in the robot's direction of
    travel (d > 0 = the sensor has entered the black), darkness 0-1 scaled per
    sensor, v = the row speed (mm/s). Crossing out of the square is folded in as
    1 - darkness, so every point describes the same white-to-black step."""
    e = square_edges(g)
    lo, hi = {}, {}
    for i in sensors:
        v = np.sort([s['dn'][i] for s in samples if s['state'] == SCANNING_ROW])
        lo[i], hi[i] = v[int(0.02 * (len(v) - 1))], v[int(math.ceil(0.98 * (len(v) - 1)))]
    rows = {}
    for s in samples:
        if s['state'] == SCANNING_ROW: rows.setdefault(s['row'], []).append(s)
    out = []
    for r, rs in rows.items():
        if len(rs) < 3: continue
        direction = 1 if rs[-1]['x'] > rs[0]['x'] else -1
        v = abs(rs[-1]['x'] - rs[0]['x']) / max(1e-3, (rs[-1]['t'] - rs[0]['t']) / 1000)
        for s in rs:
            for i in sensors:
                c, sn = math.cos(s['th']), math.sin(s['th'])
                x = s['x'] + AHEAD[i] * c - (LEFT[i] * sn)
                y = s['y'] + AHEAD[i] * sn + LEFT[i] * c
                if not (e['bottom'] + 4 < y < e['top'] - 4): continue
                dk = min(1, max(0, (s['dn'][i] - lo[i]) / (hi[i] - lo[i])))
                for xe, inside in ((e['left'], +1), (e['right'], -1)):
                    d = (x - xe) * inside            # > 0 inside the square
                    if abs(d) > half: continue
                    entering = (direction * inside) > 0
                    if entering:
                        out.append((d, dk, v))
                    else:
                        out.append((-d, 1 - dk, v))   # leaving: time-reverse
    return np.array(out)
