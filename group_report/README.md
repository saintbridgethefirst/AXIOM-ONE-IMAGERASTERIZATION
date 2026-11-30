# Group report: robot vs digital twin

Evidence for the Assessment 2 group report, *Does sampling rate set the black-to-white
transition? A raster-scanning robot and its digital twin*. The report is a **draft**: the
student-number line still holds placeholders.

| Folder | What |
|---|---|
| `report/` | `main.tex` (template `cw2026-paper.sty`), `main.pdf`, `report_numbers.tex` (every number in the text, written by the analysis), `figures/` |
| `data/sampling_scans/` | The sampling-rate study, 29 Nov: `pwm{30,40}_log{10,20,40,80}ms_rep{1,2}.csv` (dashboard *Download CSV*, one per scan) and the dashboard's `.png` of each. 30 PWM: 2 scans per sampling period; 40 PWM: 1. |
| `data/robot_scans/` | Earlier scans of the same picture (50 Hz, 30 PWM): `run4` (29 Nov, used to calibrate the twin's speed and delay), `new` (29 Nov), `run2` (5 Nov, picture printed rotated). |
| `data/shapes_template.png` | The scanned picture (four shapes, an A4 page). |
| `analysis/` | Scripts (below), `results/` (summaries and fitted values), `twin_runs*/` (every twin scan, one folder per condition, same CSV format as the robot plus the true pose), `twin_batch/` (the twin's batch driver and the job lists). |

## Reproduce the figures and numbers

```sh
cd group_report/analysis
python3 -m pip install -r requirements.txt
python3 analyse_sampling.py      # report figures 3-7, report/report_numbers.tex
python3 make_diagram.py          # figure 1 (state machine and data flow)
```

`analyse_group.py` reproduces the first study (setup, speed and delay, on `data/robot_scans`).

## How the pieces fit

- `rebuild.py`: rebuilds an image from any scan CSV the way the twin and dashboard do, so robot
  and twin scans are scored by the same code.
- `measure.py`: fits where the printed picture lay under a scan (scale and position) and the
  forward/reverse row shift.
- `edge.py`: the black-to-white edge response from every reading near the square's edges.
- `analyse_sampling.py`: similarity, edge band, Bode-style response, step response, all figures.
- `make_jobs_sampling.py` writes the twin batch (`twin_batch/batch_jobs_sampling.json`): each
  robot scan's settings and sheet position, the twin with and without the 20 ms delay, and the
  one-at-a-time sweeps. Run it with `Batch.pde` added to a copy of `DigitalTwin/` (it only sets
  the twin's existing parameters and calls its own scan functions).

Calibration and evaluation are separate: the twin's motor gain (3.91) and 20 ms delay were fitted
on `run4` only (`results/calibration.json`), before the sampling-rate scans were taken.
