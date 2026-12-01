"""Twin batch for the sampling-rate study.

    python3 make_jobs_sampling.py <out folder>

Every robot scan in data/sampling_scans gets a twin with the same settings
(PWM, sampling period) and the same setup (where the printed picture lay,
results/geometry_sampling.json, fitted from that scan's image). Model
parameters were calibrated BEFORE these scans, on the 29 Nov run4 scan
(results/calibration.json): motor gain 3.91 and a 20 ms reading delay.

Jobs (n = 5 repeats each):
  <scan>_base     twin as first calibrated: no reading delay
  <scan>_delay    + the 20 ms reading delay (the updated twin)
  sweep_*         on the reference scan pwm30_log20ms_rep1 only: the twin's
                  sampling period, delay and sensor footprint varied one at a time
  pwm_*           PWM sweep (20-60) for the operating-point chart
"""
import json, os, sys, glob
import numpy as np
from PIL import Image
from measure import PIC, PX_PER_MM, CROP

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]
os.makedirs(OUT + "/sheets", exist_ok=True)
GEOM = json.load(open(os.path.join(HERE, "results", "geometry_sampling.json")))
CAL = json.load(open(os.path.join(HERE, "results", "calibration.json")))
G, DELAY = CAL['gain'], CAL['delay_ms']
REF = 'pwm30_log20ms_rep1'


def sheet(name, scale):
    im = Image.open(PIC).convert('L').crop(CROP)
    w = round(im.size[0] / PX_PER_MM * scale); h = round(im.size[1] / PX_PER_MM * scale)
    path = f"{OUT}/sheets/{name}.png"
    im.resize((w, h), Image.LANCZOS).convert('RGB').save(path)
    return path


def settings(pwm, log_ms):
    return {"rows": 17, "row_len": 160, "pitch": 7, "side": 1, "pattern": 0, "scan_pwm": pwm, "log_ms": log_ms}


def job(name, scan, pwm, log_ms, reps=5, **model):
    g = GEOM[scan]
    return dict(name=name, surface=sheet(scan, g['scale']), offx=g['cx'], offy=g['cy'],
                settings=settings(pwm, log_ms), reps=reps, gain=G, **model)


jobs = []
for f in sorted(glob.glob(os.path.join(HERE, '..', 'data', 'sampling_scans', '*.csv'))):
    scan = os.path.basename(f)[:-4]
    pwm = int(scan[3:5]); log_ms = int(scan.split('_log')[1][:2])
    jobs.append(job(f'{scan}_base', scan, pwm, log_ms, delay=0))
    jobs.append(job(f'{scan}_delay', scan, pwm, log_ms, delay=DELAY))
for ms in (10, 20, 40, 80):
    jobs.append(job(f'sweep_log{ms:02d}', REF, 30, ms, delay=DELAY))
for d in (0, 10, 30):
    jobs.append(job(f'sweep_delay{d}', REF, 30, 20, delay=d))
for sg in (1.5, 2.0, 4.0, 5.0, 6.0):
    jobs.append(job(f'sweep_sigma{sg}', REF, 30, 20, delay=DELAY, sigma=sg))
for pwm in (20, 25, 30, 35, 40, 50, 60):
    jobs.append(job(f'pwm_{pwm}', REF, pwm, 20, reps=3, delay=DELAY))
json.dump(dict(out=OUT + "/runs", jobs=jobs), open(OUT + "/batch_jobs.json", "w"), indent=1)
for j in jobs: os.makedirs(OUT + "/runs/" + j['name'], exist_ok=True)
print(len(jobs), "jobs,", sum(j['reps'] for j in jobs), "runs")
