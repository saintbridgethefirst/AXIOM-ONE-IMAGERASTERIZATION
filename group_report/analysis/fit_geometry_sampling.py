"""Where the printed picture lay under each sampling scan (scale, centre, rotation).

    python3 fit_geometry_sampling.py      # writes results/geometry_sampling.json

Every scan in data/sampling_scans is rebuilt and correlated with the picture at
each quarter-turn; the best fit is kept. Used by make_jobs_sampling.py (twin
setup) and analyse_sampling.py (aligning robot and twin images)."""
import glob, json, os
from rebuild import load, rebuild, image
from measure import picture, fit_geometry

HERE = os.path.dirname(os.path.abspath(__file__))
out = {}
for f in sorted(glob.glob(os.path.join(HERE, '..', 'data', 'sampling_scans', '*.csv'))):
    k = os.path.basename(f)[:-4]
    img = image(*rebuild(load(f)))
    best = None
    for rot in range(4):
        g = fit_geometry(img, picture(rot))
        if best is None or g['r'] > best['r']:
            best = dict(rot=rot, **{q: round(v, 3) for q, v in g.items()})
    out[k] = best
    print(k, best)
json.dump(out, open(os.path.join(HERE, 'results', 'geometry_sampling.json'), 'w'), indent=1)
