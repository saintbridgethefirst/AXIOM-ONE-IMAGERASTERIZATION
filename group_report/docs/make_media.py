"""Makes the README's animations and setup diagram from the real scan data.

    cd group_report/docs && python3 make_media.py

Writes img/scan_build.gif, img/sampling.gif and img/setup.png.
"""
import glob, json, math, os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import Circle, Rectangle, FancyArrow

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'analysis'))
from rebuild import load, rebuild, image, X0, Y0, W, H, AHEAD, LEFT  # noqa: E402

DATA = os.path.join(HERE, '..', 'data', 'sampling_scans')
TWIN = os.path.join(HERE, '..', 'analysis', 'twin_runs_sampling')
GEOM = json.load(open(os.path.join(HERE, '..', 'analysis', 'results', 'geometry_sampling.json')))
IMG = os.path.join(HERE, 'img')
os.makedirs(IMG, exist_ok=True)
plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'], 'font.size': 9})
BG, INK, BLUE, RED = '#ffffff', '#222222', '#2c6fbb', '#d1495b'


def frame_axes(ax, g, title, col):
    ax.set_xlim(g['cx'] - 70, g['cx'] + 95); ax.set_ylim(g['cy'] - 75, g['cy'] + 70)
    ax.set_xticks([]); ax.set_yticks([]); ax.set_aspect('equal')
    for s in ax.spines.values(): s.set_color('#c9ced6')
    ax.set_title(title, color=col, fontsize=10, fontweight='bold', pad=4)


# ------------------------------------------------------------------ scan building up
key = 'pwm30_log20ms_rep1'
g = GEOM[key]
S_r = load(os.path.join(DATA, key + '.csv'))
S_t = load(sorted(glob.glob(os.path.join(TWIN, key + '_delay', 'rep*.csv')))[0])
rows = sorted(set(s['row'] for s in S_r if s['state'] == 2))
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.4), facecolor=BG)
plt.subplots_adjust(left=0.01, right=0.99, top=0.88, bottom=0.02, wspace=0.04)


def upto(S, r):
    last = max(i for i, s in enumerate(S) if s['row'] <= r)
    return S[:last + 1]


def draw(n):
    r = rows[min(n, len(rows) - 1)]
    for ax, S, name, col in ((axs[0], S_r, 'real robot', INK), (axs[1], S_t, 'digital twin', BLUE)):
        ax.clear()
        sub = upto(S, r)
        im = image(*rebuild(sub))
        ax.imshow(np.nan_to_num(1 - im, nan=0.93), cmap='gray', origin='lower', vmin=0, vmax=1,
                  extent=[X0, X0 + W, Y0, Y0 + H])
        xs = [s['x'] for s in sub]; ys = [s['y'] for s in sub]
        ax.plot(xs, ys, color=RED if col == INK else BLUE, lw=0.7, alpha=0.8)
        p = sub[-1]
        ax.add_patch(Circle((p['x'], p['y']), 47, fill=False, ec=col, lw=1.2, alpha=0.7))
        for i in range(5):
            c, s_ = math.cos(p['th']), math.sin(p['th'])
            ax.plot(p['x'] + AHEAD[i] * c - LEFT[i] * s_, p['y'] + AHEAD[i] * s_ + LEFT[i] * c, 's',
                    color=RED, ms=3)
        frame_axes(ax, g, f'{name}  row {r + 1}/17', col)
    return []


anim = FuncAnimation(fig, draw, frames=len(rows) + 4, blit=False)
anim.save(os.path.join(IMG, 'scan_build.gif'), writer=PillowWriter(fps=3), dpi=80)
plt.close(fig)
print('scan_build.gif')

# ------------------------------------------------------------------ sampling periods cycling
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.4), facecolor=BG)
plt.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.02, wspace=0.04)
frames = []
for ms in (10, 20, 40, 80):
    k = f'pwm30_log{ms:02d}ms_rep1'
    Sr = load(os.path.join(DATA, k + '.csv'))
    St = load(sorted(glob.glob(os.path.join(TWIN, k + '_delay', 'rep*.csv')))[0])
    frames.append((ms, GEOM[k], image(*rebuild(Sr)), image(*rebuild(St)), Sr))


def draw2(n):
    ms, g_, ir, it, Sr = frames[n % 4]
    for ax, im, name, col in ((axs[0], ir, 'real robot', INK), (axs[1], it, 'digital twin', BLUE)):
        ax.clear()
        ax.imshow(np.nan_to_num(1 - im, nan=0.93), cmap='gray', origin='lower', vmin=0, vmax=1,
                  extent=[X0, X0 + W, Y0, Y0 + H], interpolation='nearest')
        frame_axes(ax, g_, name, col)
    spacing = 77 * ms / 1000
    fig.suptitle(f'log every {ms} ms ({1000 / ms:g} Hz): samples {spacing:.1f} mm apart', fontsize=11,
                 fontweight='bold', color=RED if ms == 80 else INK, y=0.985)
    return []


anim = FuncAnimation(fig, draw2, frames=4, blit=False)
anim.save(os.path.join(IMG, 'sampling.gif'), writer=PillowWriter(fps=0.7), dpi=80)
plt.close(fig)
print('sampling.gif')

# ------------------------------------------------------------------ setup diagram (top view)
fig, ax = plt.subplots(figsize=(7.2, 3.6), facecolor=BG)
ax.set_aspect('equal'); ax.axis('off')
ax.add_patch(Rectangle((-60, -40), 297, 210 - 40, fc='#fbfbfb', ec='#bbbbbb', lw=1))   # A4 landscape (part)
ax.text(232, -36, 'A4 shapes page (twin layout)', ha='right', fontsize=8, color='#777777')
pic = plt.imread(os.path.join(HERE, '..', 'data', 'shapes_template.png'))
crop = pic[497:1087, 269:861]
s = 110.3
ax.imshow(crop, extent=[45, 45 + s, 0, s], cmap='gray', zorder=1)
for r in range(17):
    y = 7 * r
    ax.plot([0, 160], [y, y], color=RED if r % 2 == 0 else BLUE, lw=0.6, alpha=0.6, zorder=2)
    ax.annotate('', xy=(160 if r % 2 == 0 else 0, y), xytext=(150 if r % 2 == 0 else 10, y),
                arrowprops=dict(arrowstyle='->', color=RED if r % 2 == 0 else BLUE, lw=0.7))
ax.plot(0, 0, '+', color=INK, ms=16, mew=2, zorder=5)
ax.add_patch(Circle((0, 0), 47, fill=False, ec=INK, lw=1.6, zorder=5))
for yw in (41.25, -41.25):
    ax.add_patch(Rectangle((-16, yw - 4), 32, 8, fc='#444444', zorder=5))
for i in range(5):
    ax.plot(AHEAD[i], LEFT[i], 's', color=RED, ms=6, zorder=6)
    if i in (0, 4):
        ax.text(AHEAD[i] - 5, LEFT[i], f'DN{i + 1}', fontsize=7, va='center', ha='right', zorder=6,
                bbox=dict(fc='white', ec='none', pad=0.6))
ax.text(AHEAD[2] + 5, 0, 'DN2-DN4', fontsize=7, va='center', zorder=6, bbox=dict(fc='white', ec='none', pad=0.5))
ax.add_patch(FancyArrow(-30, 0, 22, 0, width=1.5, head_width=7, color=BLUE, zorder=6))
ax.text(-2, -55, 'start (0, 0): robot axle, facing +x', ha='center', va='top', fontsize=8)
ax.text(171, 60, '17 rows,\n7 mm apart\n\nred: forward\nblue: reverse\n(never turns)', fontsize=8, va='center',
        bbox=dict(fc='#fbfbfb', ec='none', pad=1))
ax.text(80, 122, 'scan area 160 x 112 mm', ha='center', fontsize=8)
ax.set_xlim(-65, 240); ax.set_ylim(-70, 132)
plt.savefig(os.path.join(IMG, 'setup.png'), dpi=130, bbox_inches='tight')
print('setup.png')
