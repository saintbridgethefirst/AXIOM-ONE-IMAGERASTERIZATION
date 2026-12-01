"""State-transition diagram of the back-and-forth raster controller (Controller.cpp,
runRaster/runBackAndForth; identical in the twin's Controller.pde), plus the rebuild
that both systems share. Writes ../report/figures/fig_impl.pdf."""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({'font.family': 'sans-serif', 'mathtext.fontset': 'dejavusans'})
fig = plt.figure(figsize=(3.4, 3.05))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 100); ax.set_ylim(0, 92); ax.axis('off')

BLUE, GREY, AMBER, INK = '#2c6fbb', '#666666', '#b9770e', '#333333'
TS, SS, LS = 6.0, 4.9, 4.8          # title, sub-text and label sizes (pt)


def box(x, y, w, h, title, sub='', fc='#eef3fa', ec=BLUE, ls='-'):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=1.5',
                                fc=fc, ec=ec, lw=0.8, ls=ls))
    ax.text(x + w / 2, y + h - 1.4, title, ha='center', va='top', fontsize=TS, fontweight='bold')
    if sub:
        ax.text(x + w / 2, y + h - 5.2, sub, ha='center', va='top', fontsize=SS, linespacing=1.2)


def arrow(p, q, rad=0.0, color=INK, lw=0.8):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle='-|>', mutation_scale=6, lw=lw, color=color,
                                 connectionstyle=f'arc3,rad={rad}', shrinkA=0, shrinkB=0))


def label(x, y, s, ha='center', color=INK):
    ax.text(x, y, s, fontsize=LS, ha=ha, va='center', color=color, linespacing=1.15)


# ---- states
box(2, 78, 18, 11, 'WAITING', 'motors off')
box(38, 78, 22, 11, 'SETTLING', '1 s start delay')
box(77, 78, 21, 11, 'FINISHED', 'motors off', fc='#f3f3f3', ec=GREY)
box(2, 44, 28, 20, 'MARGIN', 'axle $x<0$ or $x>160$ mm\n30 PWM, sign = dir\nsteer onto $y = 7\\,$row mm\n(35 mm look-ahead)')
box(42, 44, 28, 20, 'SCANNING_ROW', '$0 \\leq x \\leq 160$ mm\nsame drive and steering\nreadings used in\nthe image', fc='#d6e6f7')
box(77, 50, 21, 12, 'SETTLING', '300 ms, motors off')
box(77, 31, 21, 10, 'STOPPED', 'a row took > 10 s', fc='#f3f3f3', ec=GREY)

# ---- transitions
arrow((20, 83.5), (38, 83.5))
label(29, 87.0, 'start')
label(29, 80.0, 'zero\nodometry')
arrow((44, 78), (18, 64), rad=0.2)
label(2.5, 71.0, 'row 0, dir +1', ha='left')
arrow((30, 57), (42, 57)); label(36, 59.6, 'enter')
arrow((42, 50), (30, 50)); label(36, 47.4, 'leave')
arrow((26, 64), (80, 62), rad=-0.32)
label(53, 67.3, '$x$ 50 mm past the row end:\nrow += 1, dir = $-$dir')
arrow((84, 50), (14, 44), rad=-0.45)
label(43, 37.8, 'next row, other direction')
arrow((66, 64), (82, 78), rad=-0.15)
label(88, 70.0, 'last row\nreaches its\nimage edge')
arrow((70, 47), (80, 41), color=GREY)

# ---- data flow: robot and twin pipelines into one comparison
def chip(x, y, w, t, fc, ec):
    ax.add_patch(FancyBboxPatch((x, y), w, 6.4, boxstyle='round,pad=0,rounding_size=1.2', fc=fc, ec=ec, lw=0.7))
    ax.text(x + w / 2, y + 3.2, t, ha='center', va='center', fontsize=SS, linespacing=1.05)


lanes = [(15.5, 'robot', ['printed\nsheet', 'sensor\nfootprint', 'reading\ndelay', 'log every\n$\\Delta t$', 'rebuild'], '#f1f1f1', '#555555'),
         (5.5, 'twin', ['sheet image\n1 px/mm', 'footprint $\\sigma$', 'delay $\\tau$', 'log every\n$\\Delta t$', 'rebuild'], '#eef3fa', BLUE)]
xs = [11, 26, 40, 54, 68]; wd = [13, 12, 12, 12, 11]
for y, name, steps, fc, ec in lanes:
    ax.text(1.5, y + 3.2, name, fontsize=TS, fontweight='bold', va='center')
    for i, (x, w, t) in enumerate(zip(xs, wd, steps)):
        chip(x, y, w, t, fc, ec)
        if i: arrow((xs[i - 1] + wd[i - 1], y + 3.2), (x, y + 3.2))
    arrow((79, y + 3.2), (84.5, 13.6 if name == 'robot' else 12.2), color=AMBER)
ax.add_patch(FancyBboxPatch((84.5, 8.5), 13.5, 8.8, boxstyle='round,pad=0,rounding_size=1.2', fc='#fbf3e4', ec=AMBER, lw=0.8, ls='--'))
ax.text(91.25, 12.9, 'compare:\nsimilarity,\nedges', ha='center', va='center', fontsize=SS, linespacing=1.1)
ax.text(1.5, 26.5, 'each 10 ms: encoders $\\rightarrow$ odometry $\\rightarrow$ drive;  each $\\Delta t$: log $t, x, y, \\theta$, DN1-DN5, state, row',
        fontsize=SS, va='center')
arrow((66, 44), (66, 29), color=AMBER)

out = os.path.join(HERE, '..', 'report', 'figures', 'fig_impl.pdf')
plt.savefig(out)
print('wrote', out)
