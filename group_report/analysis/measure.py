"""Measurements taken from scans (robot or twin), shared by the analysis.

fit_geometry: where the printed picture sits under a scan and at what scale
  (correlation of the scan's darkness with the picture, blurred like the sensor).
row_offset:  x offset between forward and reverse rows over the same features
  (cross-correlation of adjacent rows' DN2-DN4 profiles). A reading delay tau
  at speed v moves features by +v*tau on forward rows and -v*tau on reverse
  rows, so the offset is 2*v*tau."""
import math
import numpy as np
from scipy import ndimage
from PIL import Image
from rebuild import AHEAD, LEFT, X0, Y0, W, H, SCANNING_ROW

import os
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
PIC = os.path.join(DATA, "shapes_template.png")   # the printed picture (WhatsApp copy, A4 page)
PX_PER_MM = 1131 / 210.0          # the picture is an A4 page (its printed ruler agrees)
CROP = (269, 497, 861, 1087)       # the four shapes plus ~5 mm white border


def picture(rot90=0, blur=3.0):
    """Darkness 0..1 of the cropped picture at 1 px per mm, blurred by a 3 mm sensor footprint."""
    im = Image.open(PIC).convert('L').crop(CROP)
    w, h = im.size
    im = im.resize((round(w / PX_PER_MM), round(h / PX_PER_MM)), Image.LANCZOS)
    a = 1 - np.asarray(im, float) / 255.0          # row 0 = top of the picture
    a = np.rot90(a, rot90)
    a = a[::-1, :]                               # row 0 = bottom (y up), like the rebuild grid
    return ndimage.gaussian_filter(a, blur) if blur > 0 else a


def fit_geometry(img, pic, scales=np.arange(0.70, 1.301, 0.005)):
    """Best (scale, cx, cy, r): the picture's centre in world mm, its printed
    scale, and the Pearson correlation between the scan's darkness and the
    picture over the cells the scan covered. Every shift is tested at once with
    FFT cross-correlation, for each scale."""
    from scipy.signal import fftconvolve
    M = (~np.isnan(img)).astype(float)
    D = np.nan_to_num(img) * M
    n = M.sum(); sD = D.sum(); sDD = (D * D).sum()
    best = (-2, None)
    for s in scales:
        T = ndimage.zoom(pic, s, order=1)
        Tf = T[::-1, ::-1]
        sP = fftconvolve(M, Tf, mode='full'); sPP = fftconvolve(M, (T * T)[::-1, ::-1], mode='full')
        sDP = fftconvolve(D, Tf, mode='full')
        num = sDP - sD * sP / n
        den = np.sqrt(np.maximum((sDD - sD * sD / n) * (sPP - sP * sP / n), 1e-12))
        r = num / den
        r[sP < 0.2 * T.sum()] = -2          # most of the picture off the scanned area
        k = np.unravel_index(np.argmax(r), r.shape)
        if r[k] > best[0]:
            # full-mode index k: template's top-left at grid (k - T.shape + 1); grid row = y
            j0 = k[0] - T.shape[0] + 1; i0 = k[1] - T.shape[1] + 1
            # img row index increases with y; the picture's row 0 is its TOP, so flip
            best = (r[k], (s, j0, i0, T.shape))
    r, (s, j0, i0, shp) = best
    cx = X0 + i0 + shp[1] / 2.0
    cy = Y0 + j0 + shp[0] / 2.0
    return dict(scale=float(s), cx=float(cx), cy=float(cy), r=float(r))


def row_profiles(samples, sensors=(1, 2, 3)):
    """For each scanned row: darkness along x on a 0.5 mm grid (mean of DN2-DN4)."""
    lo = {}; hi = {}
    for i in sensors:
        v = np.sort([s['dn'][i] for s in samples if s['state'] == SCANNING_ROW])
        lo[i] = v[int(0.02 * (len(v) - 1))]; hi[i] = v[int(math.ceil(0.98 * (len(v) - 1)))]
    grid = np.arange(0, 220, 0.5)
    prof = {}
    for row in sorted(set(s['row'] for s in samples if s['state'] == SCANNING_ROW)):
        rs = [s for s in samples if s['state'] == SCANNING_ROW and s['row'] == row]
        if len(rs) < 20: continue
        acc = []
        for i in sensors:
            x = np.array([s['x'] + AHEAD[i] * math.cos(s['th']) for s in rs])
            d = np.clip(np.array([(s['dn'][i] - lo[i]) / (hi[i] - lo[i]) for s in rs]), 0, 1)
            o = np.argsort(x)
            acc.append(np.interp(grid, x[o], d[o], left=np.nan, right=np.nan))
        prof[row] = np.nanmean(acc, axis=0)
    return grid, prof


def row_offset(samples, max_shift=8.0):
    """Median x shift (mm) of reverse rows relative to the forward rows beside them,
    over row pairs that cross dark features. Positive = reverse rows see features
    further along +x."""
    grid, prof = row_profiles(samples)
    rows = sorted(prof)
    shifts = []
    for a in rows:
        b = a + 1
        if b not in prof: continue
        fwd, rev = (prof[a], prof[b]) if a % 2 == 0 else (prof[b], prof[a])
        ok = ~np.isnan(fwd) & ~np.isnan(rev)
        if ok.sum() < 100 or np.nanmax(fwd[ok]) < 0.5 or np.nanmax(rev[ok]) < 0.5: continue
        f = fwd[ok] - fwd[ok].mean(); r = rev[ok] - rev[ok].mean()
        lags = np.arange(-int(max_shift / 0.5), int(max_shift / 0.5) + 1)
        cc = [np.sum(f[max(0, -k):len(f) - max(0, k)] * r[max(0, k):len(r) - max(0, -k)]) for k in lags]
        k = int(np.argmax(cc))
        if 0 < k < len(lags) - 1:   # parabolic peak
            y0, y1, y2 = cc[k - 1], cc[k], cc[k + 1]
            frac = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0
        else:
            frac = 0
        shifts.append((lags[k] + frac) * 0.5)
    return (float(np.median(shifts)) if shifts else float('nan')), shifts


def speed(samples):
    """Median |dx/dt| along rows (mm/s)."""
    v = []
    rs = [s for s in samples if s['state'] == SCANNING_ROW]
    for a, b in zip(rs, rs[1:]):
        if a['row'] == b['row'] and b['t'] > a['t']:
            v.append(abs(b['x'] - a['x']) / ((b['t'] - a['t']) / 1000))
    return float(np.median(v))
