"""Writes the twin batch: one sheet PNG per robot scan's setup and the job list.

Setup geometry ('as assumed' or 'fitted') is the only thing taken from a
robot scan for each job; model parameters (speed, delay, footprint) are fitted
on the calibration scan run4 ONLY and then held fixed for the other scans."""
import json, os, sys
import numpy as np
from PIL import Image
from measure import PIC, PX_PER_MM, CROP

OUT = sys.argv[1]            # batch output root
PHASE = sys.argv[2]          # which set of jobs
os.makedirs(OUT + "/sheets", exist_ok=True)
SETTINGS = {"rows": 17, "row_len": 160, "pitch": 7, "side": 1, "pattern": 0}

# Orientation of the print under each scan and the geometry fitted from it
# (measure.fit_geometry, see results/geometry.json).
GEOM = json.load(open(os.path.join(os.path.dirname(__file__), "results", "geometry.json")))
ASSUMED = dict(scale=1.0, cx=45 + 110.3 / 2, cy=110.3 / 2)   # twin layout: picture's bottom-left at (45, 0)


def sheet(name, rot, scale):
    im = Image.open(PIC).convert('L').crop(CROP)
    w = round(im.size[0] / PX_PER_MM * scale); h = round(im.size[1] / PX_PER_MM * scale)
    im = im.resize((w, h), Image.LANCZOS)
    a = np.rot90(np.asarray(im), rot)
    path = f"{OUT}/sheets/{name}.png"
    Image.fromarray(np.ascontiguousarray(a)).convert('RGB').save(path)
    return path


def job(name, scan, geom, reps=10, **model):
    g = GEOM[scan] if geom == 'fitted' else GEOM[scan + '_calscale'] if geom == 'calscale' else ASSUMED
    return dict(name=name, surface=sheet(f"{scan}_{geom}", GEOM[scan]['rot'], g['scale']),
                offx=g['cx'], offy=g['cy'], settings=SETTINGS, reps=reps, **model)


jobs = []
if PHASE == 'speed':
    jobs.append(job('run4_fitted_probe', 'run4', 'fitted', reps=3))
elif PHASE == 'calib':
    G = float(sys.argv[3])
    for d in (0, 10, 20, 30):
        jobs.append(job(f'run4_cal_delay{d}', 'run4', 'fitted', reps=5, gain=G, delay=d))
elif PHASE == 'calscale':
    cal = json.load(open(os.path.join(os.path.dirname(__file__), "results", "calibration.json")))
    for scan in ('new', 'run2'):
        jobs.append(job(f'{scan}_C4_calscale', scan, 'calscale', gain=cal['gain'], delay=cal['delay_ms']))
else:
    cal = json.load(open(os.path.join(os.path.dirname(__file__), "results", "calibration.json")))
    G, D = cal['gain'], cal['delay_ms']
    for scan in ('run4', 'new', 'run2'):
        jobs.append(job(f'{scan}_C0_assumed', scan, 'assumed'))
        jobs.append(job(f'{scan}_C1_setup', scan, 'fitted'))
        jobs.append(job(f'{scan}_C2_speed', scan, 'fitted', gain=G))
        jobs.append(job(f'{scan}_C3_delay', scan, 'fitted', gain=G, delay=D))
    # calibration sweeps on run4 only
    for d in cal['delay_sweep']:
        if d != D: jobs.append(job(f'run4_sweep_delay{d}', 'run4', 'fitted', gain=G, delay=d))
    for sg in (1.5, 4.5):
        jobs.append(job(f'run4_sweep_sigma{sg}', 'run4', 'fitted', gain=G, delay=D, sigma=sg))
json.dump(dict(out=OUT + "/runs", jobs=jobs), open(OUT + "/batch_jobs.json", "w"), indent=1)
for j in jobs: os.makedirs(OUT + "/runs/" + j['name'], exist_ok=True)
print(len(jobs), "jobs")
