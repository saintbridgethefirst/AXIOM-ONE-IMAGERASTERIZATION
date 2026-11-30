"""Group report analysis: robot scans vs twin scans (every number and figure).

    python3 analyse_group.py            (twin runs in analysis/twin_runs/)

Reads the three robot scans in ../data/robot_scans/ and the twin batch output
(one folder per condition, rep00..rep09.csv, written by the twin's batch
driver from make_jobs.py). Rebuilds robot and twin scans with the same code
(rebuild.py) and writes results/summary.csv, results/report_numbers.tex and
the figures in ../figures/.

Calibration vs evaluation: speed and delay were fitted on run4 only
(results/calibration.json). NEW (same print, new placement) and run2 (the
picture rotated 90 deg, printed on 5 Nov) are evaluation scans: nothing was
fitted on them except where the sheet lay (setup geometry, results/geometry.json).
"""
import csv, glob, json, os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from rebuild import load, rebuild, image, X0, Y0, W, H
from measure import row_offset, speed, picture

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data', 'robot_scans')
# The first study has its own output folder, so running it never touches the report's
# figures or report_numbers.tex (those come from analyse_sampling.py).
FIG = os.path.join(HERE, 'first_study')
RES = os.path.join(HERE, 'results')
os.makedirs(FIG, exist_ok=True)
RUNS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'twin_runs')

SCANS = {'run4': 'run4_20261129_calibration.csv', 'new': 'new_20261129_evaluation.csv',
         'run2': 'run2_20261105_rotated.csv'}
LABEL = {'run4': 'run4 (calibration)', 'new': 'NEW (evaluation)', 'run2': 'run2 (evaluation, rotated)'}
COND = ['C0_assumed', 'C1_setup', 'C2_speed', 'C3_delay', 'C4_calscale']
COND_LABEL = ['C0\nas assumed', 'C1\n+ setup', 'C2\n+ speed', 'C3\n+ delay', 'C4\nrun4 scale']
# Area scored: the rows' sensor tracks (x from the middle sensor's lead to the row end + lead).
XA, XB, YA, YB = 41, 201, -9, 121
GEOM = json.load(open(os.path.join(RES, 'geometry.json')))
CAL = json.load(open(os.path.join(RES, 'calibration.json')))

plt.rcParams.update({'font.size': 8, 'font.family': 'sans-serif', 'axes.linewidth': 0.6,
                     'xtick.major.width': 0.6, 'ytick.major.width': 0.6, 'legend.frameon': False})
C_ROBOT, C_TWIN, C_CAL = '#c0392b', '#2c6fbb', '#7f8c8d'


def area_mask():
    ys, xs = np.mgrid[0:H, 0:W]
    wx = X0 + xs + 0.5; wy = Y0 + ys + 0.5
    return (wx >= XA) & (wx <= XB) & (wy >= YA) & (wy <= YB)


AREA = area_mask()


def compare(a, b):
    """Twin vs robot: mean |darkness difference| (0-1) and Pearson r over cells both covered."""
    m = AREA & ~np.isnan(a) & ~np.isnan(b)
    d = np.abs(a[m] - b[m]).mean()
    r = np.corrcoef(a[m], b[m])[0, 1]
    return d, r


def pose_error(S):
    e = [np.hypot(s['x'] - s['tx'], s['y'] - s['ty']) for s in S if s['state'] == 2 and s['tx'] is not None]
    return float(np.mean(e)) if e else float('nan')


def duration(S):
    return (S[-1]['t'] - S[0]['t']) / 1000.0


# ---------------------------------------------------------------- robot scans
robot = {}
for k, f in SCANS.items():
    S = load(os.path.join(DATA, f))
    off, pairs = row_offset(S)
    robot[k] = dict(S=S, img=image(*rebuild(S)), speed=speed(S), offset=off, pairs=pairs, dur=duration(S),
                    samples=len(S))
    print(k, 'robot: speed %.1f mm/s, row offset %.2f mm (%d row pairs), %.1f s, %d samples'
          % (robot[k]['speed'], off, len(pairs), robot[k]['dur'], len(S)))

# ---------------------------------------------------------------- robot repeatability
def map_scan(src, dst):
    """src's rebuild resampled into dst's world frame, matching the picture under each
    (fitted centre and scale): the same paper feature lands on the same cell."""
    gs, gd = GEOM[src], GEOM[dst]
    ys, xs = np.mgrid[0:H, 0:W]
    wx = X0 + xs + 0.5; wy = Y0 + ys + 0.5
    k = gs['scale'] / gd['scale']
    sx = gs['cx'] + (wx - gd['cx']) * k; sy = gs['cy'] + (wy - gd['cy']) * k
    i = np.floor(sx - X0).astype(int); j = np.floor(sy - Y0).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < W) & (j < H)
    out = np.full((H, W), np.nan)
    out[ok] = robot[src]['img'][j[ok], i[ok]]
    return out


rr = map_scan('run4', 'new')
ROBOT_VS_ROBOT = compare(rr, robot['new']['img'])
print('robot run4 vs robot NEW (aligned on the picture): diff %.1f %%, r %.2f' % (100 * ROBOT_VS_ROBOT[0], ROBOT_VS_ROBOT[1]))

# ---------------------------------------------------------------- twin runs
rows = []
cache = {}
for folder in sorted(glob.glob(os.path.join(RUNS, '*'))):
    name = os.path.basename(folder)
    scan = name.split('_')[0]
    if scan not in robot: continue
    for f in sorted(glob.glob(os.path.join(folder, 'rep*.csv'))):
        S = load(f)
        img = image(*rebuild(S))
        d, r = compare(img, robot[scan]['img'])
        off, _ = row_offset(S)
        row = dict(job=name, scan=scan, rep=os.path.basename(f)[3:5], diff=d, r=r, offset=off, speed=speed(S),
                   dur=duration(S), pose_err=pose_error(S))
        rows.append(row)
        cache.setdefault(name, []).append(img)
    print(name, len(cache.get(name, [])), 'runs')

with open(os.path.join(RES, 'twin_runs.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)


def stat(job, key):
    v = np.array([r[key] for r in rows if r['job'] == job])
    return v.mean(), v.std(ddof=1), len(v)


summary = []
for job in sorted(set(r['job'] for r in rows)):
    e = dict(job=job)
    for key in ('diff', 'r', 'offset', 'speed', 'dur', 'pose_err'):
        m, s, n = stat(job, key)
        e[key] = m; e[key + '_sd'] = s; e['n'] = n
    summary.append(e)
with open(os.path.join(RES, 'summary.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(summary[0].keys()))
    w.writeheader()
    for e in summary: w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in e.items()})
S_ = {e['job']: e for e in summary}

# ---------------------------------------------------------------- Figure: difference ladder
# Two panels instead of an inset, so nothing is drawn over the data: all conditions on
# the left, C1-C4 enlarged on the right. Legend below both.
fig, (ax, ins) = plt.subplots(1, 2, figsize=(3.4, 2.5), gridspec_kw=dict(width_ratios=[1.25, 1], wspace=0.35))
SC = [('run4', 'o', -0.15), ('new', 's', 0), ('run2', '^', 0.15)]
COLS = [C_CAL, C_TWIN, '#16a085']
for i, (scan, mk, dx) in enumerate(SC):
    cs = [c for c in COND if f'{scan}_{c}' in S_]
    xi = np.array([COND.index(c) for c in cs])
    ax.errorbar(xi + dx, [100 * S_[f'{scan}_{c}']['diff'] for c in cs], yerr=[100 * S_[f'{scan}_{c}']['diff_sd'] for c in cs],
                marker=mk, ms=4, lw=1, capsize=2, label=LABEL[scan], color=COLS[i], mfc='white' if scan == 'run4' else None)
    cs1 = [c for c in COND[1:] if f'{scan}_{c}' in S_]
    xi1 = np.array([COND.index(c) for c in cs1])
    ins.errorbar(xi1 + dx, [100 * S_[f'{scan}_{c}']['diff'] for c in cs1], yerr=[100 * S_[f'{scan}_{c}']['diff_sd'] for c in cs1],
                 marker=mk, ms=3.5, lw=0.9, capsize=1.5, color=COLS[i], mfc='white' if scan == 'run4' else None)
for a in (ax, ins):
    a.axhspan(0, 100 * ROBOT_VS_ROBOT[0], color=C_ROBOT, alpha=0.10, lw=0)
    a.grid(axis='y', lw=0.3, alpha=0.5)
ax.set_xticks(range(len(COND))); ax.set_xticklabels([c.split('_')[0] for c in COND], fontsize=6.5)
ax.set_ylim(0, None); ax.set_ylabel('Twin vs robot difference (%)')
ax.set_title('all conditions', fontsize=6.8, pad=3)
ins.set_xticks(range(1, len(COND))); ins.set_xticklabels([c.split('_')[0] for c in COND[1:]], fontsize=6.5)
ins.set_ylim(4, 8.5); ins.set_title('C1-C4 enlarged', fontsize=6.8, pad=3)
ins.text(4.3, 100 * ROBOT_VS_ROBOT[0] - 0.25, 'robot vs robot', color=C_ROBOT, fontsize=5.8, ha='right', va='top')
fig.legend(*ax.get_legend_handles_labels(), loc='lower center', ncol=3, fontsize=5.8, bbox_to_anchor=(0.5, -0.02),
           columnspacing=0.8, handlelength=1.6)
fig.text(0.5, 0.115, 'C0 as assumed  ·  C1 + setup  ·  C2 + speed  ·  C3 + delay  ·  C4 run4 scale', ha='center',
         fontsize=5.6, color='#555555')
plt.subplots_adjust(left=0.13, right=0.98, top=0.9, bottom=0.3)
plt.savefig(os.path.join(FIG, 'first_ladder.pdf'), bbox_inches='tight', pad_inches=0.02)

# ---------------------------------------------------------------- Figure: row offset vs delay
fig, (a1, a2) = plt.subplots(1, 2, figsize=(3.4, 2.1), gridspec_kw=dict(width_ratios=[1.35, 1]))
dl = [0, 10, 20, 30]
jobs = {0: 'run4_C2_speed', 10: 'run4_sweep_delay10', 20: 'run4_C3_delay', 30: 'run4_sweep_delay30'}
m = [S_[jobs[d]]['offset'] for d in dl]; s = [S_[jobs[d]]['offset_sd'] for d in dl]
a1.errorbar(dl, m, yerr=s, marker='o', ms=3.5, color=C_TWIN, lw=1, capsize=2, label='twin (run4 setup)')
a1.axhline(robot['run4']['offset'], color=C_ROBOT, lw=1, ls='--', label='robot run4')
a1.set_xlabel('Twin sensor delay (ms)'); a1.set_ylabel('Row shift, reverse - forward (mm)', fontsize=7)
a1.legend(fontsize=6, loc='lower left'); a1.grid(lw=0.3, alpha=0.5)
# right: robot vs twin (C2 no delay, C3 20 ms) on every scan
for i, scan in enumerate(['run4', 'new', 'run2']):
    a2.plot(i, robot[scan]['offset'], 'x', color=C_ROBOT, ms=6, mew=1.5, label='robot' if i == 0 else None)
    for c, col, mk, lab in [('C2_speed', C_CAL, 'o', 'twin, 0 ms'), ('C3_delay', C_TWIN, 's', 'twin, 20 ms')]:
        e = S_[f'{scan}_{c}']
        a2.errorbar(i + (0.18 if c == 'C3_delay' else -0.18), e['offset'], yerr=e['offset_sd'], marker=mk, ms=3.5,
                    color=col, lw=1, capsize=2, label=lab if i == 0 else None)
a2.set_xticks([0, 1, 2]); a2.set_xticklabels(['run4\n(cal.)', 'NEW', 'run2'], fontsize=6.5)
a2.set_ylim(a1.get_ylim()); a2.set_yticklabels([]); a2.grid(axis='y', lw=0.3, alpha=0.5)
a2.legend(fontsize=5.8, loc='lower left')
plt.tight_layout(pad=0.4, w_pad=0.4)
plt.savefig(os.path.join(FIG, 'first_delay.pdf'), bbox_inches='tight', pad_inches=0.02)

# ---------------------------------------------------------------- Figure: images, evaluation scan NEW
def show(ax, img, title, xlim=(35, 205)):
    ax.imshow(np.nan_to_num(1 - img, nan=0.82), cmap='gray', origin='lower', vmin=0, vmax=1,
              extent=[X0, X0 + W, Y0, Y0 + H])
    ax.set_xlim(*xlim); ax.set_ylim(-15, 128); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(title, fontsize=7, pad=2)


def diffmap(ax, a, b, title):
    m = AREA & ~np.isnan(a) & ~np.isnan(b)
    d = np.full(a.shape, np.nan); d[m] = a[m] - b[m]
    ax.imshow(d, cmap='RdBu_r', origin='lower', vmin=-0.8, vmax=0.8, extent=[X0, X0 + W, Y0, Y0 + H])
    ax.set_xlim(35, 205); ax.set_ylim(-15, 128); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(title, fontsize=7, pad=2)


def median_run(job):
    """The twin run whose difference is the median of its condition (a typical run)."""
    rs = [r for r in rows if r['job'] == job]
    order = np.argsort([r['diff'] for r in rs])
    return cache[job][order[len(order) // 2]]


fig, ax = plt.subplots(2, 3, figsize=(3.4, 2.45))
show(ax[0, 0], robot['new']['img'], 'robot (NEW)')
t0, t3 = median_run('new_C0_assumed'), median_run('new_C3_delay')
show(ax[0, 1], t0, 'twin C0 (as assumed)')
show(ax[0, 2], t3, 'twin C3 (all fixes)')
ax[1, 0].axis('off')
ax[1, 0].text(0.5, 0.5, 'difference\ntwin - robot\nred = twin darker\nblue = robot darker', ha='center',
              va='center', fontsize=6.3, transform=ax[1, 0].transAxes)
diffmap(ax[1, 1], t0, robot['new']['img'], 'C0: %.0f%%' % (100 * compare(t0, robot['new']['img'])[0]))
diffmap(ax[1, 2], t3, robot['new']['img'], 'C3: %.0f%%' % (100 * compare(t3, robot['new']['img'])[0]))
plt.tight_layout(pad=0.2, h_pad=0.3, w_pad=0.2)
plt.savefig(os.path.join(FIG, 'first_images.pdf'), bbox_inches='tight', pad_inches=0.02)

# ---------------------------------------------------------------- Figure: setup (geometry fit)
fig, ax = plt.subplots(1, 3, figsize=(3.4, 1.75))
for a, scan in zip(ax, ['run4', 'new', 'run2']):
    show(a, robot[scan]['img'], LABEL[scan].replace(' (', '\n('), xlim=(-8, 205))
    g = GEOM[scan]; s = g['scale'] * 110.3
    a.add_patch(plt.Rectangle((100.15 - 55.15, 0), 110.3, 110.3, fill=False, ec=C_CAL, lw=0.8, ls='--'))
    a.add_patch(plt.Rectangle((g['cx'] - s / 2, g['cy'] - s / 2), s, s, fill=False, ec=C_ROBOT, lw=0.9))
    a.plot(0, 0, '+', color='k', ms=7, mew=1.2)
plt.tight_layout(pad=0.2, w_pad=0.2)
plt.savefig(os.path.join(FIG, 'first_setup.pdf'), bbox_inches='tight', pad_inches=0.02)

# ---------------------------------------------------------------- numbers for the LaTeX
def pct(x, nd=1): return f'{100 * x:.{nd}f}'


N = {}
N['NTwin'] = str(S_['run4_C0_assumed']['n'])
for scan, tag in [('run4', 'Cal'), ('new', 'New'), ('run2', 'Rot')]:
    for c, ct in zip(COND, ['A', 'B', 'C', 'D', 'E']):
        if f'{scan}_{c}' not in S_: continue
        e = S_[f'{scan}_{c}']
        N[f'Diff{tag}{ct}'] = pct(e['diff']); N[f'Diff{tag}{ct}SD'] = pct(e['diff_sd'])
        N[f'R{tag}{ct}'] = f"{e['r']:.2f}"
        N[f'Off{tag}{ct}'] = f"{e['offset']:.2f}"; N[f'Off{tag}{ct}SD'] = f"{e['offset_sd']:.2f}"
        N[f'Dur{tag}{ct}'] = f"{e['dur']:.1f}"; N[f'Speed{tag}{ct}'] = f"{e['speed']:.0f}"
        N[f'Pose{tag}{ct}'] = f"{e['pose_err']:.1f}"
    N[f'RobotOff{tag}'] = f"{robot[scan]['offset']:.2f}"
    N[f'RobotPairs{tag}'] = str(len(robot[scan]['pairs']))
    N[f'RobotSpeed{tag}'] = f"{robot[scan]['speed']:.0f}"
    N[f'RobotDur{tag}'] = f"{robot[scan]['dur']:.1f}"
    N[f'Scale{tag}'] = f"{GEOM[scan]['scale']:.3f}"
    N[f'GeomR{tag}'] = f"{GEOM[scan]['r']:.2f}"
N['RobotRobotDiff'] = pct(ROBOT_VS_ROBOT[0]); N['RobotRobotR'] = f'{ROBOT_VS_ROBOT[1]:.2f}'
for k, job in [('SigLo', 'run4_sweep_sigma1.5'), ('SigHi', 'run4_sweep_sigma4.5')]:
    N[f'Diff{k}'] = pct(S_[job]['diff']); N[f'Diff{k}SD'] = pct(S_[job]['diff_sd'])
with open(os.path.join(FIG, 'first_study_numbers.tex'), 'w') as fh:
    fh.write('% Written by analysis/analyse_group.py. Do not edit by hand.\n')
    for k, v in N.items():
        fh.write('\\newcommand{\\N%s}{%s}\n' % (k, v))
print(json.dumps(N, indent=0))
