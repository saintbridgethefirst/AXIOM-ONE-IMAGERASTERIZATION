"""Setup figure for the report: photo of the robot on the printed sheet (a)
next to the scan-path diagram (b). Writes report/figures/fig_setup.pdf."""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.image import imread

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, '..', 'docs', 'img')
OUT = os.path.join(HERE, '..', 'report', 'figures', 'fig_setup.pdf')

plt.rcParams.update({'font.family': 'sans-serif',
                     'font.sans-serif': ['Arial', 'DejaVu Sans'],
                     'font.size': 7.5, 'pdf.fonttype': 42})

photo = imread(os.path.join(IMG, 'robot_photo_2.jpg'))[170:700, 40:455]
diagram = imread(os.path.join(IMG, 'setup.png'))

fig, (a, b) = plt.subplots(1, 2, figsize=(3.35, 1.55),
                           gridspec_kw={'width_ratios': [0.78, 1.56]})
for ax, im, tag in ((a, photo, '(a)'), (b, diagram, '(b)')):
    ax.imshow(im)
    ax.set_axis_off()
    ax.text(0.0, 1.02, tag, transform=ax.transAxes, fontsize=7.5,
            fontweight='bold', va='bottom')
plt.subplots_adjust(wspace=0.04, left=0, right=1, top=0.92, bottom=0)
plt.savefig(OUT, bbox_inches='tight', pad_inches=0.02, dpi=300)
print('wrote', OUT)
