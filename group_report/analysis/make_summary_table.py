"""Table 2 of the report: edge band and twin similarity for each sampling period.

    python3 make_summary_table.py     # reads results/sampling_summary.csv, writes report/table_sampling.tex
"""
import csv, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, 'results', 'sampling_summary.csv'))))
out = []
for ms in (10, 20, 40, 80):
    r = [x for x in rows if int(x['log_ms']) == ms]
    gap = {p: np.mean([float(x['robot_v']) * float(x['robot_dt']) / 1000 for x in r if x['pwm'] == p]) for p in ('30', '40')}
    rb = np.median([float(x['robot_band_mm']) for x in r])
    tb = np.median([float(x['twin_band_mm']) for x in r])
    s = [100 * float(x['twin_delay_sim']) for x in r]
    out.append(f"{ms} & {gap['30']:.1f} / {gap['40']:.1f} & {rb:.1f} & {tb:.1f} & {min(s):.1f}--{max(s):.1f} \\\\")
open(os.path.join(HERE, '..', 'report', 'table_sampling.tex'), 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
