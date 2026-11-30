"""Rebuild a raster scan image from a dashboard-format CSV, the same way as the
twin's RasterView.pde: each reading is placed where the robot believed that
sensor was, scaled per sensor (2nd percentile = white, 98th = black) and
splatted over 1 mm cells with a Gaussian (sigma 1 mm).

Used for robot scans and twin scans alike, so both are scored identically."""
import csv, math
import numpy as np

# Sensor positions (mm ahead of the axle, mm to the left), DigitalTwin/ModelParameters.pde
AHEAD = [28.0, 40.0, 41.0, 40.0, 28.0]
LEFT = [27.0, 9.0, 0.0, -9.0, -27.0]
SCANNING_ROW, OVERRUN = 2, 8
X0, Y0, W, H = -10, -45, 230, 200      # common world grid (mm): x -10..220, y -45..155


def load(path):
    rows = list(csv.DictReader(l for l in open(path) if not l.startswith('#')))
    out = []
    for r in rows:
        out.append(dict(t=float(r['t_ms']), x=float(r['x_mm']), y=float(r['y_mm']), th=float(r['theta_rad']),
                        dn=[float(r['dn%d' % i]) for i in range(1, 6)], state=int(float(r['state'])),
                        row=int(float(r['row'])),
                        tx=float(r['true_x_mm']) if 'true_x_mm' in r and r['true_x_mm'] not in ('', 'NaN') else None,
                        ty=float(r['true_y_mm']) if 'true_y_mm' in r and r['true_y_mm'] not in ('', 'NaN') else None))
    return out


def rebuild(samples, sensors=range(5)):
    """Returns (darkness, weight) arrays [H, W] on the common grid; row 0 = y0."""
    hits = [(s, i) for s in samples if s['state'] in (SCANNING_ROW, OVERRUN) for i in sensors]
    lo, hi = [0] * 5, [1] * 5
    for i in sensors:
        v = np.sort([s['dn'][i] for s in samples if s['state'] in (SCANNING_ROW, OVERRUN)])
        lo[i] = v[int(math.floor(0.02 * (len(v) - 1)))]
        hi[i] = v[int(math.ceil(0.98 * (len(v) - 1)))]
        if hi[i] - lo[i] < 50:
            hi[i] = lo[i] + 50
    dark = np.zeros((H, W)); wt = np.zeros((H, W))
    for s, i in hits:
        c, sn = math.cos(s['th']), math.sin(s['th'])
        wx = s['x'] + AHEAD[i] * c - LEFT[i] * sn
        wy = s['y'] + AHEAD[i] * sn + LEFT[i] * c
        d = min(1, max(0, (s['dn'][i] - lo[i]) / (hi[i] - lo[i])))
        gx, gy = wx - X0 - 0.5, wy - Y0 - 0.5
        cx, cy = round(gx), round(gy)
        for j in range(cy - 2, cy + 3):
            if j < 0 or j >= H: continue
            for k in range(cx - 2, cx + 3):
                if k < 0 or k >= W: continue
                w = math.exp(-((k - gx) ** 2 + (j - gy) ** 2) / 2)
                dark[j, k] += w * d; wt[j, k] += w
    return dark, wt


def image(dark, wt):
    out = np.full(dark.shape, np.nan)
    m = wt > 0.05
    out[m] = dark[m] / wt[m]
    return out
