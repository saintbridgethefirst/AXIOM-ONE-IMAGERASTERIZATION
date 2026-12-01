"""Sampling-rate study: robot scans vs twin scans. Every number and figure.

    python3 analyse_sampling.py [twin runs folder]   (default: analysis/twin_runs_sampling)

Robot: data/sampling_scans/pwm{30,40}_log{10,20,40,80}ms_rep{1,2}.csv.
Twin: one folder per job from make_jobs_sampling.py (rep00..csv).
Writes results/sampling_*.csv, report/report_numbers.tex and report/figures/*.pdf.
"""
import csv, glob, json, math, os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from scipy.optimize import curve_fit
from scipy.special import erf
from rebuild import load, rebuild, image, X0, Y0, W, H
from measure import row_offset, speed, picture
from edge import edge_samples, square_edges

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data', 'sampling_scans')
REPORT = os.path.join(HERE, '..', 'report')
FIG = os.path.join(REPORT, 'figures')
RES = os.path.join(HERE, 'results')
RUNS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'twin_runs_sampling')
os.makedirs(FIG, exist_ok=True)
GEOM = json.load(open(os.path.join(RES, 'geometry_sampling.json')))
CAL = json.load(open(os.path.join(RES, 'calibration.json')))
RATES = [10, 20, 40, 80]
REF = 'pwm30_log20ms_rep1'

# ------------------------------------------------------------------ style
plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'], 'axes.unicode_minus': False,
    'font.size': 7.5, 'axes.titlesize': 7.5, 'axes.labelsize': 7.5, 'legend.fontsize': 6.3,
    'xtick.labelsize': 6.8, 'ytick.labelsize': 6.8, 'axes.linewidth': 0.6,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
    'grid.color': '#e3e6ea', 'grid.linewidth': 0.5, 'legend.frameon': False,
    'lines.linewidth': 1.3, 'lines.markersize': 4, 'savefig.bbox': 'tight', 'savefig.pad_inches': 0.02,
    'pdf.fonttype': 42})
RATE_COL = {10: '#1b4f9c', 20: '#2a9d8f', 40: '#e9a23b', 80: '#d1495b'}
ROBOT, TWIN, IDEAL, GREY = '#222222', '#2c6fbb', '#9aa3ad', '#7f8c8d'
COLW = 3.35   # column width (in)


def save(name):
    plt.savefig(os.path.join(FIG, name + '.pdf'))
    plt.close()


# ------------------------------------------------------------------ helpers
YY, XX = np.mgrid[0:H, 0:W]
WX, WY = X0 + XX + 0.5, Y0 + YY + 0.5
AREA = (WX >= 41) & (WX <= 201) & (WY >= -9) & (WY <= 121)


def similarity(a, b):
    """1 - mean |darkness difference| over cells both rebuilds covered (1 = identical)."""
    m = AREA & ~np.isnan(a) & ~np.isnan(b)
    return 1 - float(np.abs(a[m] - b[m]).mean())


def esf_model(d, d0, s):
    return 0.5 * (1 + erf((d - d0) / (math.sqrt(2) * s)))


def fit_esf(E):
    p, _ = curve_fit(esf_model, E[:, 0], E[:, 1], p0=[1.5, 4])
    return float(p[0]), float(abs(p[1]))


def binned_esf(E, dx=1.0, half=15):
    b = np.arange(-half, half + dx, dx); i = np.digitize(E[:, 0], b)
    x = (b[:-1] + b[1:]) / 2
    y = np.array([E[i == k, 1].mean() if np.any(i == k) else np.nan for k in range(1, len(b))])
    return x, y


def band_width(E):
    """10-90 % width (mm) of the measured edge, read directly from the binned edge
    response (no model: a Gaussian fit is pulled wide by the robot's long tails)."""
    x, y = binned_esf(E)
    y = np.maximum.accumulate(np.nan_to_num(y))
    y = (y - y[:3].mean()) / (y[-3:].mean() - y[:3].mean())
    def cross(t):
        for k in range(len(x) - 1):
            if y[k] < t <= y[k + 1]:
                return x[k] + (t - y[k]) / (y[k + 1] - y[k]) * (x[k + 1] - x[k])
        return np.nan
    return float(cross(0.9) - cross(0.1))


def scan_key(path):
    return os.path.basename(path)[:-4]


def parse(k):
    return int(k[3:5]), int(k.split('_log')[1][:2]), int(k[-1])


def template_image(g):
    """The printed picture's darkness on the rebuild grid at this scan's setup (no blur)."""
    pic = picture(0, blur=0)
    ph, pw = pic.shape
    s = g['scale']
    u = np.floor(pw / 2 + (WX - g['cx']) / s).astype(int)
    v = np.floor(ph / 2 + (WY - g['cy']) / s).astype(int)
    ok = (u >= 0) & (v >= 0) & (u < pw) & (v < ph)
    out = np.zeros((H, W)); out[ok] = pic[v[ok], u[ok]]
    return out


# ------------------------------------------------------------------ robot scans
robot = {}
for f in sorted(glob.glob(os.path.join(DATA, '*.csv'))):
    k = scan_key(f); S = load(f)
    pwm, ms, rep = parse(k)
    E = edge_samples(S, GEOM[k])
    d0, sig = fit_esf(E)
    off, pairs = row_offset(S)
    v = speed(S)
    dt = float(np.median(np.diff([s['t'] for s in S])))
    robot[k] = dict(S=S, img=image(*rebuild(S)), pwm=pwm, ms=ms, rep=rep, E=E, d0=d0, sigma=sig, band=band_width(E), v=v,
                    dt=dt, shift=off, pairs=len(pairs), dur=(S[-1]['t'] - S[0]['t']) / 1000, n=len(S))
    robot[k]['vs_template'] = similarity(robot[k]['img'], template_image(GEOM[k]))
    print(f"robot {k}: dt {dt:.0f} ms, v {v:.0f}, dur {robot[k]['dur']:.1f}, sigma {sig:.2f}, lag {d0:.2f} mm, shift {off:.2f}")

# repeatability: rep1 vs rep2 at each 30 PWM rate (the limit a twin can be judged against)
def map_scan(src, dst):
    """src's rebuild resampled into dst's frame so the same paper feature lands on the
    same cell (fitted picture centre and scale of each scan): placement removed."""
    gs, gd = GEOM[src], GEOM[dst]
    k = gs['scale'] / gd['scale']
    sx = gs['cx'] + (WX - gd['cx']) * k; sy = gs['cy'] + (WY - gd['cy']) * k
    i = np.floor(sx - X0).astype(int); j = np.floor(sy - Y0).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < W) & (j < H)
    out = np.full((H, W), np.nan); out[ok] = robot[src]['img'][j[ok], i[ok]]
    return out


repeat = {}
for ms in RATES:
    a, b = f'pwm30_log{ms:02d}ms_rep1', f'pwm30_log{ms:02d}ms_rep2'
    if a in robot and b in robot:
        repeat[ms] = similarity(map_scan(a, b), robot[b]['img'])
print('robot rep1 vs rep2 similarity:', {k: round(v, 3) for k, v in repeat.items()})

# ------------------------------------------------------------------ twin runs
twin = {}
for folder in sorted(glob.glob(os.path.join(RUNS, '*'))):
    job = os.path.basename(folder)
    reps = []
    for f in sorted(glob.glob(os.path.join(folder, 'rep*.csv'))):
        S = load(f)
        reps.append(dict(S=S, img=image(*rebuild(S)), v=speed(S), dur=(S[-1]['t'] - S[0]['t']) / 1000,
                         shift=row_offset(S)[0]))
    if reps: twin[job] = reps
    print('twin', job, len(reps))


def twin_vs(job, scan):
    sims = [similarity(r['img'], robot[scan]['img']) for r in twin[job]]
    return float(np.mean(sims)), float(np.std(sims, ddof=1))


def twin_esf(job, scan):
    E = np.vstack([edge_samples(r['S'], GEOM[scan]) for r in twin[job]])
    return E, fit_esf(E)


rows = []
for k in robot:
    b, bs = twin_vs(k + '_base', k)
    u, us = twin_vs(k + '_delay', k)
    Eb, (d0b, sb) = twin_esf(k + '_base', k)
    Eu, (d0u, su) = twin_esf(k + '_delay', k)
    rows.append(dict(scan=k, pwm=robot[k]['pwm'], log_ms=robot[k]['ms'], rep=robot[k]['rep'],
                     robot_dt=robot[k]['dt'], robot_v=robot[k]['v'], robot_dur=robot[k]['dur'],
                     robot_sigma=robot[k]['sigma'], robot_lag_mm=robot[k]['d0'], robot_shift=robot[k]['shift'],
                     robot_vs_template=robot[k]['vs_template'],
                     twin_base_sim=b, twin_base_sim_sd=bs, twin_delay_sim=u, twin_delay_sim_sd=us,
                     twin_base_lag_mm=d0b, twin_delay_lag_mm=d0u, twin_sigma=su,
                     robot_band_mm=robot[k]['band'], twin_band_mm=band_width(Eu),
                     twin_shift=float(np.mean([r['shift'] for r in twin[k + '_delay']])),
                     twin_dur=float(np.mean([r['dur'] for r in twin[k + '_delay']]))))
with open(os.path.join(RES, 'sampling_summary.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader()
    for r in rows: w.writerow({a: (round(b, 4) if isinstance(b, float) else b) for a, b in r.items()})
R = {r['scan']: r for r in rows}

# ================================================================== FIGURES
# ---- Fig M: operating point (PWM): scan time and image fidelity, twin sweep + robot
pw = [20, 25, 30, 35, 40, 50, 60]
pw = [p for p in pw if f'pwm_{p}' in twin]
ref_tpl = template_image(GEOM[REF])
t_mean = [np.mean([r['dur'] for r in twin[f'pwm_{p}']]) for p in pw]
f_mean = [100 * np.mean([similarity(r['img'], ref_tpl) for r in twin[f'pwm_{p}']]) for p in pw]
c_mean = [np.mean([abs(r['shift']) for r in twin[f'pwm_{p}']]) for p in pw]
fig, ax = plt.subplots(figsize=(COLW, 2.05))
ax.plot(pw, t_mean, '-o', color=TWIN, label='scan time, twin')
rp = [30, 40]
ax.plot(rp, [np.mean([robot[k]['dur'] for k in robot if robot[k]['pwm'] == p]) for p in rp], 'D',
        color=ROBOT, ms=5, label='scan time, robot')
ax.set_xlabel('Scan PWM'); ax.set_ylabel('Scan time (s)', color=TWIN)
ax2 = ax.twinx(); ax2.spines['right'].set_visible(True); ax2.grid(False)
ax2.plot(pw, c_mean, '-s', color='#d1495b', label='comb (row shift), twin')
ax2.plot(rp, [np.mean([abs(robot[k]['shift']) for k in robot if robot[k]['pwm'] == p and not np.isnan(robot[k]['shift'])]) for p in rp],
         'X', color='#d1495b', mec=ROBOT, ms=6, label='comb, robot')
ax2.set_ylabel('Forward/reverse edge shift (mm)', color='#d1495b')
ax.axvspan(28, 42, color='#2a9d8f', alpha=0.08, lw=0)
ax.text(35, max(t_mean) * 0.97, 'tested', ha='center', fontsize=6.3, color='#2a9d8f')
h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, loc='upper center', ncol=2, fontsize=5.9)
ax.set_ylim(0, max(t_mean) * 1.35); ax2.set_ylim(0, max(c_mean) * 1.6)
save('fig_pwm')
PWM_T = dict(zip(pw, t_mean)); PWM_C = dict(zip(pw, c_mean)); PWM_F = dict(zip(pw, f_mean))

# ---- Fig B: Bode-like spatial frequency response of the edge (MTF, dB), measured only
def mtf_from_esf(E, dx=0.5, half=15, pad=2048):
    """Measured edge -> line spread (derivative) -> |FFT| (zero-padded for a smooth curve),
    normalised to 1 at zero frequency. Resolution is limited by the +-15 mm window."""
    x, y = binned_esf(E, dx=dx, half=half)
    ok = ~np.isnan(y)
    y = np.interp(x, x[ok], y[ok])
    from scipy.ndimage import gaussian_filter1d
    y = gaussian_filter1d(y, 1.0)
    lsf = np.gradient(y, dx) * np.hanning(len(x))
    F = np.abs(np.fft.rfft(lsf, n=pad)); F /= F[0]
    return np.fft.rfftfreq(pad, dx), F


fig, ax = plt.subplots(figsize=(COLW, 2.9))
db = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-5))
v30 = np.mean([robot[k]['v'] for k in robot if robot[k]['pwm'] == 30])
FMAX = 0.09     # beyond this the +-15 mm edge window is too short to measure
BODE = {}
for ms in RATES:
    ks = [k for k in robot if robot[k]['pwm'] == 30 and robot[k]['ms'] == ms]
    E = np.vstack([robot[k]['E'] for k in ks])
    Et = np.vstack([twin_esf(k + '_delay', k)[0] for k in ks])
    f, F = mtf_from_esf(E); ft, Ft = mtf_from_esf(Et)
    m = (f > 0.005) & (f <= FMAX)
    BODE[ms] = (f[m], F[m], Ft[m])
    ax.plot(f[m], db(F[m]), color=RATE_COL[ms], lw=1.5, label=f'robot, {ms} ms')
    dx = v30 * ms / 1000
    ff = np.linspace(0.005, FMAX, 300)
    ax.plot(ff, db(np.sinc(ff * dx)), color=RATE_COL[ms], lw=0.8, ls=(0, (1, 1.5)))
ftw = BODE[10][0]
ax.plot(ftw, db(np.mean([v[2] for v in BODE.values()], axis=0)), color=TWIN, lw=1.5, ls='--',
        label='twin (all periods)')
ax.axhline(-3, color=GREY, lw=0.6)
ax.text(FMAX * 0.99, -2.7, '-3 dB', fontsize=5.6, color=GREY, ha='right', va='bottom')
ax.set_xlim(0, FMAX); ax.set_ylim(-16, 1.5)
ax.set_xlabel('Spatial frequency along the row (cycles/mm)'); ax.set_ylabel('Magnitude (dB)')
from matplotlib.lines import Line2D
h, l = ax.get_legend_handles_labels()
h += [Line2D([], [], color='k', lw=0.8, ls=(0, (1, 1.5)))]
l += ['sampling alone (sinc), same colours']
ax.legend(h, l, loc='upper center', bbox_to_anchor=(0.5, -0.17), fontsize=5.4, ncol=3, columnspacing=0.8, handlelength=1.8)
save('fig_bode')

# ---- Fig I: reference | twin | robot | twin - robot, at 10 ms and 80 ms (30 PWM, rep 1)
def show(ax, img, cmap='gray_r', vmin=0, vmax=1, title=None, g=None):
    g = g or GEOM[REF]
    ax.imshow(np.where(np.isnan(img), np.nan, img), cmap=cmap, origin='lower', vmin=vmin, vmax=vmax,
              extent=[X0, X0 + W, Y0, Y0 + H], interpolation='nearest')
    ax.set_xlim(g['cx'] - 58, g['cx'] + 58); ax.set_ylim(g['cy'] - 58, g['cy'] + 58)
    ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
    for s in ax.spines.values(): s.set_visible(True); s.set_color('#c9ced6'); s.set_linewidth(0.5)
    if title: ax.set_title(title, fontsize=6.8, pad=2)


def median_run(job, scan):
    sims = [similarity(r['img'], robot[scan]['img']) for r in twin[job]]
    return twin[job][int(np.argsort(sims)[len(sims) // 2])]['img']


fig, axs = plt.subplots(2, 4, figsize=(COLW, 2.2))
for row, ms in enumerate((10, 80)):
    k = f'pwm30_log{ms:02d}ms_rep1'
    t = median_run(k + '_delay', k); r_ = robot[k]['img']
    g = GEOM[k]
    show(axs[row, 0], template_image(g), title='reference' if row == 0 else None, g=g)
    show(axs[row, 1], t, title='digital twin' if row == 0 else None, g=g)
    show(axs[row, 2], r_, title='real robot' if row == 0 else None, g=g)
    d = np.where(AREA, t - r_, np.nan)
    show(axs[row, 3], d, cmap='RdBu_r', vmin=-0.7, vmax=0.7, title='twin $-$ robot' if row == 0 else None, g=g)
    axs[row, 0].set_ylabel(f'{ms} ms', fontsize=7, rotation=0, ha='right', va='center', labelpad=4)
    axs[row, 3].text(0.97, 0.04, f'{100 * similarity(t, r_):.0f}%', transform=axs[row, 3].transAxes,
                     ha='right', fontsize=6.2, color='#333333')
plt.subplots_adjust(wspace=0.05, hspace=0.12)
save('fig_images')

# ---- Fig S: step response in time: ideal, twin (no delay, with delay), robot, first-order fit
k10 = [k for k in robot if robot[k]['pwm'] == 30 and robot[k]['ms'] == 10]
E = np.vstack([robot[k]['E'] for k in k10])
t_r = 1000 * E[:, 0] / E[:, 2]                    # ms after the sensor reached the edge
bins = np.arange(-160, 260, 10)
idx = np.digitize(t_r, bins)
tb = np.array([(bins[i - 1] + bins[i]) / 2 for i in range(1, len(bins)) if np.sum(idx == i) >= 5])
yb = np.array([np.mean(E[idx == i, 1]) for i in range(1, len(bins)) if np.sum(idx == i) >= 5])
eb = np.array([np.std(E[idx == i, 1]) / math.sqrt(np.sum(idx == i)) for i in range(1, len(bins)) if np.sum(idx == i) >= 5])


def first_order(t, L, T, t0):
    """Dead time L, then a first-order rise with time constant T, from an onset t0 (spot entry)."""
    tt = np.maximum(t - t0 - L, 0)
    return 1 - np.exp(-tt / T)


def twin_step(job_suffix):
    Et = np.vstack([edge_samples(r['S'], GEOM[k]) for k in k10 for r in twin[k + job_suffix]])
    tt = 1000 * Et[:, 0] / Et[:, 2]
    idx = np.digitize(tt, bins)
    xs = np.array([(bins[i - 1] + bins[i]) / 2 for i in range(1, len(bins)) if np.sum(idx == i) >= 5])
    ys = np.array([np.mean(Et[idx == i, 1]) for i in range(1, len(bins)) if np.sum(idx == i) >= 5])
    return xs, ys


def crossing(xs, ys, level):
    for i in range(len(xs) - 1):
        if ys[i] < level <= ys[i + 1]:
            return xs[i] + (level - ys[i]) / (ys[i + 1] - ys[i]) * (xs[i + 1] - xs[i])
    return float('nan')


def step_metrics(xs, ys):
    from scipy.ndimage import uniform_filter1d
    y = np.maximum.accumulate(uniform_filter1d(ys, 3))      # monotone for crossing times
    y = (y - y[0]) / (y[-1] - y[0])
    return dict(t50=crossing(xs, y, 0.5), rise=crossing(xs, y, 0.9) - crossing(xs, y, 0.1),
                settle=crossing(xs, y, 0.95))


tx_d, ty_d = twin_step('_delay'); tx_b, ty_b = twin_step('_base')
SR, ST, SB = step_metrics(tb, yb), step_metrics(tx_d, ty_d), step_metrics(tx_b, ty_b)
L_fit, T_fit = SR['t50'], SR['rise'] / 2.2
t_settle = SR['settle']
fig, ax = plt.subplots(figsize=(COLW, 2.75))
tt = np.linspace(-160, 260, 800)
tau = CAL['delay_ms']
ax.plot(tt, (tt >= 0).astype(float), color=IDEAL, lw=1.5, label='ideal unit step')
ax.plot(tt, (tt >= tau).astype(float), color=IDEAL, lw=1.0, ls='--', label=f'delayed step ({tau} ms)')
for T_, a_ in ((25, 0.9), (50, 0.65), (100, 0.4)):
    ax.plot(tt, np.where(tt >= tau, 1 - np.exp(-(tt - tau) / T_), 0), color='#8e6c8a', lw=0.9, alpha=a_)
ax.plot([], [], color='#8e6c8a', lw=0.9, label='1st order after delay, T = 25/50/100 ms')
ax.plot(tx_b, ty_b, color=TWIN, lw=1.0, ls=':', label='twin, no delay')
ax.plot(tx_d, ty_d, color=TWIN, lw=1.5, label=f'twin, {tau} ms delay')
ax.errorbar(tb, yb, yerr=eb, fmt='o', ms=2.8, color=ROBOT, elinewidth=0.6, capsize=0, label='robot (10 ms sampling)')
ax.axhline(0.95, color=GREY, lw=0.5, ls=':')
ax.axvline(t_settle, color='#d1495b', lw=0.7, ls='--')
ax.text(t_settle - 4, 1.04, f'robot 95% at {t_settle:.0f} ms', fontsize=5.6, color='#d1495b', ha='right')
ax.set_xlabel('Time from reaching the edge (ms)'); ax.set_ylabel('Normalised darkness')
ax.set_xlim(-160, 260); ax.set_ylim(-0.05, 1.1)
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=5.4, columnspacing=1.0, handlelength=1.8)
save('fig_step')

# ---- Fig L: similarity to the robot: twin before/after update, vs robot repeatability and 95 % target
fig, ax = plt.subplots(figsize=(COLW, 2.6))
x = np.arange(len(RATES))
for key, lab, col, mk, ls in [('twin_base_sim', 'twin as first calibrated', '#9aa3ad', 'o', '--'),
                              ('twin_delay_sim', 'twin + 20 ms delay', TWIN, 's', '-')]:
    m = [100 * np.mean([R[f'pwm30_log{ms:02d}ms_rep{r}'][key] for r in (1, 2)]) for ms in RATES]
    ax.plot(x, m, marker=mk, color=col, ls=ls, label=lab + ', 30 PWM')
    m40 = [100 * R[f'pwm40_log{ms:02d}ms_rep1'][key] for ms in RATES]
    ax.plot(x, m40, marker=mk, color=col, ls=':', mfc='white', label=lab + ', 40 PWM (unseen)')
ax.plot(x, [100 * repeat[ms] for ms in RATES], 'D-', color=ROBOT, label='robot vs its own repeat')
ax.axhline(95, color='#d1495b', lw=0.9, ls='--'); ax.text(-0.15, 94.85, 'stop: 95 %', color='#d1495b', fontsize=6, ha='left', va='top')
ax.set_xticks(x); ax.set_xticklabels([f'{ms} ms\n({1000 / ms:g} Hz)' for ms in RATES])
ax.set_xlabel('Sampling period (robot and twin set alike)'); ax.set_ylabel('Similarity to robot scan (%)')
ax.set_ylim(90.3, 97.6)
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.22), fontsize=5.4, ncol=2, columnspacing=0.8, handlelength=1.8)
save('fig_limit')

# ---- Fig V: vary one twin aspect at a time against the 20 ms reference scan
def sim_job(job):
    s = [similarity(r['img'], robot[REF]['img']) for r in twin[job]]
    return 100 * np.mean(s), 100 * np.std(s, ddof=1)


VARY = {}
VARY['log'] = [(ms, *sim_job(f'sweep_log{ms:02d}')) for ms in RATES if f'sweep_log{ms:02d}' in twin]
VARY['delay'] = [(d, *sim_job(j)) for d, j in [(0, 'sweep_delay0'), (10, 'sweep_delay10'), (20, 'sweep_log20'), (30, 'sweep_delay30')] if j in twin]
VARY['sigma'] = [(s, *sim_job(j)) for s, j in [(1.5, 'sweep_sigma1.5'), (2.0, 'sweep_sigma2.0'), (3.0, 'sweep_log20'), (4.0, 'sweep_sigma4.0')] if j in twin]
VARY['sigma'] += [(s_, *sim_job(j)) for s_, j in [(5.0, 'sweep_sigma5.0'), (6.0, 'sweep_sigma6.0')] if j in twin]
json.dump(VARY, open(os.path.join(RES, 'sampling_vary.json'), 'w'), indent=1)
fig, ax = plt.subplots(figsize=(COLW, 2.2))
names = [('log', 'twin sampling period', 'ms'), ('delay', 'twin reading delay', 'ms'), ('sigma', 'twin sensor footprint $\\sigma$', 'mm')]
for i, (key, lab, unit) in enumerate(names):
    vals = VARY[key]; ms_ = [v[1] for v in vals]
    ax.plot([min(ms_), max(ms_)], [i, i], color='#c9ced6', lw=6, solid_capstyle='round', zorder=1)
    for x_, m_, s_ in vals:
        ax.plot(m_, i, 'o', color=TWIN, ms=3.6, zorder=2, mec='white', mew=0.4)
    lo_v = min(vals, key=lambda v: v[1]); hi_v = max(vals, key=lambda v: v[1])
    if hi_v[1] - lo_v[1] > 0.6:
        ax.text(lo_v[1], i - 0.36, f'{lo_v[0]:g}', ha='center', va='top', fontsize=5.6, color='#444444')
        ax.text(hi_v[1], i - 0.36, f'{hi_v[0]:g}', ha='center', va='top', fontsize=5.6, color='#444444')
    else:
        ax.text((lo_v[1] + hi_v[1]) / 2, i - 0.36, ', '.join(f'{v[0]:g}' for v in vals), ha='center', va='top', fontsize=5.4, color='#444444')
    ax.text(min(ms_) - 0.15, i, f'{lab} ({unit})', ha='right', va='center', fontsize=6.4)
    ax.text(max(ms_) + 0.15, i, f'{max(ms_) - min(ms_):.1f} pts', ha='left', va='center', fontsize=6, color='#d1495b')
ax.axvline(100 * repeat[20], color=ROBOT, lw=0.8, ls='--')
ax.text(100 * repeat[20] - 0.1, 2.55, 'robot vs its\nown repeat', fontsize=5.6, ha='right', va='center', color=ROBOT)
ax.set_yticks([]); ax.set_ylim(-0.75, 2.95); ax.axvline(95, color='#d1495b', lw=0.8, ls='--'); ax.text(95.05, -0.62, '95 %', fontsize=5.6, color='#d1495b'); ax.spines['left'].set_visible(False)
lo = min(v[1] for vv in VARY.values() for v in vv); hi = max(max(v[1] for vv in VARY.values() for v in vv), 100 * repeat[20])
ax.set_xlim(lo - 2.6, hi + 0.9)
ax.set_xlabel('Similarity to the 20 ms robot scan (%)')
save('fig_vary')
print('vary:', VARY)

# ================================================================== NUMBERS
N = {}
def put(k, v): N[k] = v
r30 = [k for k in robot if robot[k]['pwm'] == 30]; r40 = [k for k in robot if robot[k]['pwm'] == 40]
put('NScans', str(len(robot))); put('NTwin', str(len(twin[REF + '_delay'])))
put('SpeedThirty', f"{np.mean([robot[k]['v'] for k in r30]):.0f}"); put('SpeedForty', f"{np.mean([robot[k]['v'] for k in r40]):.0f}")
put('DurThirty', f"{np.mean([robot[k]['dur'] for k in r30]):.0f}"); put('DurForty', f"{np.mean([robot[k]['dur'] for k in r40]):.1f}")
put('SigmaRobot', f"{np.mean([robot[k]['sigma'] for k in robot]):.1f}"); put('SigmaRobotSD', f"{np.std([robot[k]['sigma'] for k in robot], ddof=1):.1f}")
put('SigmaTwin', f"{np.mean([R[k]['twin_sigma'] for k in R]):.1f}")
put('BandRobot', f"{np.median([robot[k]['band'] for k in robot]):.1f}")
put('BandRobotLo', f"{min(robot[k]['band'] for k in robot):.0f}"); put('BandRobotHi', f"{max(robot[k]['band'] for k in robot):.0f}")
put('BandTwin', f"{np.median([R[k]['twin_band_mm'] for k in R]):.1f}")
put('BandTwinLo', f"{min(R[k]['twin_band_mm'] for k in R):.0f}"); put('BandTwinHi', f"{max(R[k]['twin_band_mm'] for k in R):.0f}")
put('BandRatio', f"{100 * (1 - np.median([R[k]['twin_band_mm'] for k in R]) / np.median([robot[k]['band'] for k in robot])):.0f}")   # twin narrower by
x_, y_ = binned_esf(np.vstack([robot[k]['E'] for k in robot]))
put('TailRobot', f"{100 * np.nanmean(np.r_[y_[:3], 1 - y_[-3:]]):.0f}")
x_, y_ = binned_esf(np.vstack([edge_samples(r['S'], GEOM[k]) for k in robot for r in twin[k + '_delay']]))
put('TailTwin', f"{100 * np.nanmean(np.r_[y_[:3], 1 - y_[-3:]]):.0f}")
f_, F_, Ft_ = BODE[20]
def f3(F):
    i = np.argmax(db(F) < -3); return f_[i]
put('FthreeRobot', f"{f3(F_):.3f}"); put('FthreeTwin', f"{f3(Ft_):.3f}")
put('LagThirty', f"{np.mean([robot[k]['d0'] for k in r30]):.1f}"); put('LagForty', f"{np.mean([robot[k]['d0'] for k in r40]):.1f}")
put('LagMsThirty', f"{1000 * np.mean([robot[k]['d0'] / robot[k]['v'] for k in r30]):.0f}")
put('LagMsForty', f"{1000 * np.mean([robot[k]['d0'] / robot[k]['v'] for k in r40]):.0f}")
sh30 = [robot[k]['shift'] for k in r30]; sh40 = [robot[k]['shift'] for k in r40 if not np.isnan(robot[k]['shift'])]
put('ShiftThirty', f"{np.mean(sh30):.1f}"); put('ShiftForty', f"{np.mean(sh40):.1f}")
put('TauThirty', f"{1000 * np.mean([-robot[k]['shift'] / (2 * robot[k]['v']) for k in r30]):.0f}")
put('TauForty', f"{1000 * np.mean([-robot[k]['shift'] / (2 * robot[k]['v']) for k in r40 if not np.isnan(robot[k]['shift'])]):.0f}")
for ms in RATES:
    put(f'Rep{ms}', f"{100 * repeat[ms]:.1f}")
    b = [R[f'pwm30_log{ms:02d}ms_rep{r}']['twin_base_sim'] for r in (1, 2)]
    u = [R[f'pwm30_log{ms:02d}ms_rep{r}']['twin_delay_sim'] for r in (1, 2)]
    put(f'Base{ms}', f"{100 * np.mean(b):.1f}"); put(f'Upd{ms}', f"{100 * np.mean(u):.1f}")
    put(f'UpdForty{ms}', f"{100 * R[f'pwm40_log{ms:02d}ms_rep1']['twin_delay_sim']:.1f}")
    put(f'BaseForty{ms}', f"{100 * R[f'pwm40_log{ms:02d}ms_rep1']['twin_base_sim']:.1f}")
for nm, M in (('Robot', SR), ('Twin', ST), ('TwinBase', SB)):
    put(f'Step{nm}Half', f"{M['t50']:.0f}"); put(f'Step{nm}Rise', f"{M['rise']:.0f}"); put(f'Step{nm}Settle', f"{M['settle']:.0f}")
for name, vals in VARY.items():
    for x_, m_, s_ in vals:
        put(f'Vary{name}{str(x_).replace(".", "p")}', f'{m_:.1f}')
put('PwmTThirty', f'{PWM_T[30]:.0f}'); put('PwmTSixty', f'{PWM_T[60]:.0f}')
put('PwmCThirty', f'{PWM_C[30]:.1f}'); put('PwmCSixty', f'{PWM_C[60]:.1f}')
put('GeomScale', f"{np.mean([GEOM[k]['scale'] for k in robot]):.2f}")
with open(os.path.join(REPORT, 'report_numbers.tex'), 'w') as fh:
    fh.write('% Written by analysis/analyse_sampling.py. Do not edit by hand.\n')
    for a, b in N.items():
        fh.write('\\newcommand{\\N%s}{%s}\n' % (a.replace('0', 'Z').replace('1', 'O').replace('2', 'T').replace('3', 'H')
                                                .replace('4', 'F').replace('5', 'V').replace('6', 'S').replace('8', 'E')
                                                .replace('9', 'N').replace('7', 'X'), b))
print(json.dumps(N, indent=0))
