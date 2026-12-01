# Real robot vs digital twin: what limits a raster-scanned image?

A Pololu 3Pi+ with a StampC3 drives back-and-forth rows over a printed picture and rebuilds
it from its five downward reflectance sensors. A Processing **digital twin** runs the same
controller over a model of the same sheet. This folder holds everything behind our group
report: the robot scans, every twin run, the analysis, and the report, so that anyone can
**repeat the experiment and regenerate every figure and number**.

<p align="center">
  <img src="docs/img/scan_build.gif" width="680" alt="The real robot and the digital twin rebuilding the same picture, row by row">
  <br><sub>A real scan (left) and the twin's scan of the same sheet (right), row by row. Red and blue lines: the
  path from odometry. Circle: the robot. Squares: the five sensors. Both from <code>pwm30_log20ms_rep1</code>.</sub>
</p>

> **Status.** The report (`report/main.pdf`) is a draft: the student-number line still holds
> placeholders. Data, twin runs and analysis are complete.

## Watch it run

<table>
<tr>
<td width="34%" align="center"><img src="docs/img/robot_scan.gif" width="240" alt="The real robot raster-scanning the shapes sheet, 6x speed"><br>
<sub><b>The real robot scanning</b> (6× speed). Forward rows, reverse rows, never turning.
<a href="docs/video/robot_scan.mp4">Full video (57 s, mp4, no sound)</a>.</sub></td>
<td width="33%" align="center"><img src="docs/img/robot_photo_1.jpg" width="230" alt="The robot on the printed sheet"><br>
<sub>The test sheet: four shapes and a mm ruler, taped flat.</sub></td>
<td width="33%" align="center"><img src="docs/img/robot_photo_2.jpg" width="230" alt="The robot at the start of a scan"><br>
<sub>The 3Pi+ with the StampC3 board, at the start of a scan.</sub></td>
</tr>
</table>

<p align="center">
  <img src="docs/img/robot_dashboard.gif" width="300" alt="The robot scanning while the dashboard rebuilds the image live">
  <br><sub><b>Real robot and dashboard together</b> (real time): while the robot drives its rows on the sheet,
  the dashboard on the laptop rebuilds the shapes live from the samples it streams over WiFi (the end of the
  full video; browser tabs and laptop stickers pixelated).</sub>
</p>

**Contents:**
[Watch it run](#watch-it-run) ·
[Key findings](#key-findings) ·
[The setup](#the-setup) ·
[How it works](#how-it-works) ·
[Recreate it](#recreate-it-step-by-step) ·
[Data formats](#data-formats) ·
[Results gallery](#results-gallery) ·
[History and what we learned](#history-and-what-we-learned) ·
[Folder map](#folder-map)

---

## Key findings

| Question | Answer (from 16 robot scans and 241 twin runs) |
|---|---|
| Does the **sampling rate** set the black-to-white edge? | **No, not up to 40 ms.** The 10–90 % edge band is about **10 mm** (median 9.6 mm over 16 scans; 9.1–9.7 mm at 10–40 ms) at both speeds, and the four frequency responses agree to their 3 dB point. At 80 ms the band reads wider (12 mm) only because few readings fall near each edge. The **sensor's own blur** sets it. |
| What does slow sampling do then? | At **80 ms** the samples are 6–9 mm apart along a row, far wider than the 1 mm image cells, so most cells get no reading and the image **breaks into dots** instead of blurring. |
| Does the robot read late? | **Yes, about 16–17 ms.** Edges seen on forward and reverse rows are 2.7 mm apart at 78 mm/s and 3.6 mm apart at 114 mm/s. The shift grows with speed, so it's a reading delay, not gear backlash. |
| How close is the twin? | **91–92 % similar** to the robot at every rate (91.4–91.8 % at 30 PWM). That includes **91.2–92.3 % at 40 PWM, which the twin was never tuned on.** |
| When do we stop improving the twin? | The robot matches **itself at 96–97 %** between repeat scans. The best twin setting reached about **92 %**, so a gap remains. The twin's edge is **about 22 % narrower** than the robot's (7.5 vs 9.6 mm) and lacks the robot's **long tails** (5 % of the contrast still missing 15 mm from an edge, 2 % in the twin), and something not modelled remains (most likely the five sensors' different gains). |

<p align="center">
  <img src="docs/img/sampling.gif" width="680" alt="Robot and twin images at 10, 20, 40 and 80 ms sampling">
  <br><sub>The same picture logged every 10, 20, 40 and 80 ms (cycling). Up to 40 ms the image hardly changes; at
  80 ms both the robot and the twin break into dots along the rows.</sub>
</p>

---

## The setup

<p align="center"><img src="docs/img/setup.png" width="640" alt="Top view of the robot on the printed sheet"></p>

> **Paper used in every test: A4.** All robot scans and all twin runs in this study use the same
> **A4 page** (`data/shapes_template.png`: four shapes and a mm ruler, portrait). The **A3** test sheet
> in `DigitalTwin/` is the template's general-purpose sheet and was **not** used here.

- **Sheet:** the A4 shapes page, taped flat. It was printed from a phone image with no stored size, and
  appears in every scan at **0.90** of its nominal size (fitted from the scans). A ruler shows the
  print is true size (40.0 mm square), so the robot under-reports distance (wheel radius?).
- **Start:** this page has **no start cross**. The robot was placed by hand at the same spot beside the
  ruler, facing along the rows (photos above). The fitted sheet positions agree to about ±2 mm along the
  rows and ±4 mm across (1 Dec scans; the axle is placed on the printed ruler's 20 mm mark).
- **Path:** 17 rows of 160 mm, 7 mm apart, back and forth. Even rows go forward, odd rows in
  reverse, with a 50 mm run-in past each row end to change line. **The robot never turns on the spot.**
- **Sensors:** DN1–DN5 are not a straight bar. DN2–DN4 sit 40–41 mm ahead of the axle, 9 mm apart;
  DN1/DN5 sit 28 mm ahead, ±27 mm to the side.

<p align="center">
  <img src="docs/img/dashboard_compare.jpg" width="640" alt="The robot's dashboard comparing a scan with the template">
  <br><sub>The robot's web dashboard (served over its own WiFi) comparing a real scan with the template.</sub>
</p>

---

## How it works

### The controller (identical on the robot and in the twin)

```mermaid
stateDiagram-v2
    direction LR
    [*] --> WAITING
    WAITING --> SETTLING: start (button / dashboard)<br/>zero odometry
    SETTLING --> MARGIN: after 1 s<br/>row 0, dir +1
    MARGIN --> SCANNING_ROW: x enters 0..160 mm
    SCANNING_ROW --> MARGIN: x leaves 0..160 mm
    MARGIN --> SETTLING_ROW: 50 mm past the row end<br/>row += 1, dir = -dir
    SETTLING_ROW --> MARGIN: after 300 ms
    SCANNING_ROW --> FINISHED: last row reaches its edge
    SCANNING_ROW --> STOPPED: a row took > 10 s
    FINISHED --> [*]
```

Every 10 ms the controller reads the encoders, updates odometry and drives (30 PWM, heading
hold 60 PWM/rad, steering onto the row line with a 35 mm look-ahead). Every **Δt** (the
sampling period, 10/20/40/80 ms, a dashboard setting) it logs one sample.

### From scan to comparison

```mermaid
flowchart LR
    subgraph R[Real robot]
      R1[printed sheet] --> R2[sensor blur<br/>edge ≈ 10 mm, long tails] --> R3[reading delay<br/>≈ 16 ms] --> R4[log every Δt] --> R5[(scan CSV)]
    end
    subgraph T[Digital twin]
      T1[sheet image<br/>1 px/mm] --> T2[spot σ] --> T3[delay τ] --> T4[log every Δt] --> T5[(twin CSV<br/>+ true pose)]
    end
    R5 --> RB[rebuild: same code]
    T5 --> RB
    RB --> C{compare}
    C --> S[similarity S]
    C --> E[edge response<br/>band, delay, settling]
    C --> F[frequency response]
```

The **rebuild** puts each reading where the robot *believed* that sensor was (odometry pose +
measured sensor offset). It scales each sensor between its 2nd percentile (white) and 98th
(black) and spreads it on a 1 mm grid. Robot and twin scans go through the same rebuild, so
they're scored identically.

### The experiment pipeline

```mermaid
flowchart TD
    A[Earlier scan run4<br/>29 Nov, 50 Hz] -->|fit| B[Twin calibration<br/>motor gain 3.91, delay 20 ms]
    C[12 sampling scans<br/>30 PWM x 4 rates x 2<br/>40 PWM x 4 rates x 1] -->|fit sheet position only| D[Setup per scan]
    B --> E[Twin batch<br/>201 runs]
    D --> E
    C --> F[Analysis]
    E --> F
    F --> G[Figures + report_numbers.tex]
    G --> H[report/main.pdf]
    style A fill:#eef3fa
    style C fill:#f1f1f1
    style B fill:#fbf3e4
```

**Calibration is kept apart from evaluation.** The twin's speed and delay were fitted on one
earlier scan (`run4`) *before* the sampling scans existed. None of the 16 scans is used for
fitting, except to find where the printed sheet lay under the robot.

---

## Recreate it step by step

<details open>
<summary><b>1. Flash the robot</b></summary>

From the repository root (the folder must be called `ImageRaster` for Arduino):

```sh
arduino-cli compile --upload -p /dev/cu.usbserial-XXXX \
  --fqbn m5stack:esp32:m5stack_stamp_c3:CDCOnBoot=default,UploadSpeed=115200 .
```

If the upload fails at the default high speed, use `UploadSpeed=115200` as above. Set your own WiFi
name in `ImageRaster.ino` first. Then join the robot's WiFi and open **http://192.168.4.1:8080**.
Port 80 is raw telemetry, not the page.
</details>

<details open>
<summary><b>2. Scan</b></summary>

1. Print the A4 shapes page (`data/shapes_template.png`) at 100 % / Actual size, and measure the 40 mm
   square to check the scale. To get a start cross as well, load the picture in the twin with `I`, crop
   it to the shapes and print the PDF it writes (`DigitalTwin/sheets/<name>.pdf`, A4).
2. In the dashboard's **Scan settings**: Rows 17, Row length 160, Pitch 7, back and forth,
   **Scan PWM 30**, **Log every 10 ms**. Press **Send to robot**.
3. Place the robot at the same spot each time: beside the ruler like the photos, or with its axle on
   the cross if you printed one (better, and recommended). Press **Start scan**. When it finishes, press
   **Download CSV** and name it `pwm30_log10ms_rep1.csv`.
4. Repeat for 20, 40 and 80 ms, then run the whole round again (rep2). Do the same two rounds at 40 PWM.
   That's 16 scans, about 50 minutes (1 Dec set: 10→80 ms, then 80→10 ms, alternating speeds).

Tips: keep the laptop on the robot's WiFi (turn off auto-join for other networks), and charge the
battery before the 40 PWM round.
</details>

<details open>
<summary><b>3. Run the twin for every scan</b></summary>

```sh
cd group_report/analysis
python3 -m pip install -r requirements.txt
python3 fit_geometry_sampling.py             # where the sheet lay under each scan -> results/geometry_sampling.json
python3 make_jobs_sampling.py /tmp/batch     # writes /tmp/batch/batch_jobs.json and sheets/
```

Copy `DigitalTwin/` somewhere, add `twin_batch/Batch.pde`, and make its `draw()` call the batch
(as in the twin copy we used: `if (batch == null) batch = new Batch_c(); simulator.update();
batch.step(); simulator.draw();`). Put `batch_jobs.json` in that sketch folder and run it with
Processing 4. The batch only sets the twin's existing parameters and calls its own scan functions.
Copy the resulting `runs/` folder to `analysis/twin_runs_sampling/`.
</details>

<details open>
<summary><b>4. Regenerate every figure and number</b></summary>

```sh
cd group_report/analysis
python3 analyse_sampling.py     # figures 3-8 -> report/figures, numbers -> report/report_numbers.tex
python3 make_summary_table.py   # table 2
python3 make_diagram.py         # figure 2 (state machine + data flow)
python3 make_setup_fig.py       # figure 1 (photo + scan path)
cd ../docs && python3 make_media.py   # the README animations and setup diagram
cd ../report && tectonic main.tex     # or upload report/ to Overleaf
```
</details>

---

## Data formats

**Robot scan** (`data/sampling_scans/*.csv`, the dashboard's *Download CSV*):

| column | meaning |
|---|---|
| `seq` | sample number |
| `t_ms` | robot clock (ms); consecutive samples are Δt apart |
| `x_mm`, `y_mm`, `theta_rad` | odometry pose of the wheel-axle centre (start = 0, 0, 0) |
| `dn1`…`dn5` | sensor readings, higher = darker (white ≈ 450–875, black ≈ 1900–2400, per sensor) |
| `state` | controller mode: 2 = SCANNING_ROW (used in the image), 9 = MARGIN |
| `row` | row number, 0–16 |

```csv
seq,t_ms,x_mm,y_mm,theta_rad,dn1,dn2,dn3,dn4,dn5,state,row
0,482933,0.00,0.00,0.00000,775,675,525,625,850,2,0
1,482953,0.00,0.00,0.00000,725,625,500,600,800,2,0
```

**Twin scan** (`analysis/twin_runs*/<condition>/repNN.csv`) uses the same columns plus the pose
the twin knows to be true (`true_x_mm, true_y_mm, true_theta_rad`). Its first line is a `#`
comment with the model and scan settings.

**File names:** `pwm{30,40}_log{10,20,40,80}ms_rep{1,2}` for the robot. Twin folders are named
`<scan>_base` (no delay), `<scan>_delay` (20 ms), `sweep_*` (one twin setting varied) and
`pwm_*` (PWM sweep).

**Results:** `analysis/results/sampling_summary.csv` has one row per robot scan: speed, edge σ, lag,
row shift, and the twin's similarity before and after the delay. `sampling_vary.json` holds the
one-at-a-time sweeps; `calibration.json` and `geometry_sampling.json` hold the fitted values.

---

## Results gallery

<table>
<tr>
<td width="50%"><img src="docs/img/fig_bode.png" alt="Bode-style response"><br><sub><b>Edge frequency response.</b>
Measured from the edges: the robot's response (solid) is the same at every sampling period and is
3 dB down at 0.043 cycles/mm, before sampling alone would matter (dotted). The twin (dashed) is a
little sharper (0.047).</sub></td>
<td width="50%"><img src="docs/img/fig_step.png" alt="Step response"><br><sub><b>Edge as a step response.</b>
The robot (points) reaches 50 % 21 ms after the edge; the twin reaches it at 23 ms with its
20 ms delay and at 1 ms without it. The robot rises and settles more slowly: its wider edge and tails.</sub></td>
</tr>
<tr>
<td><img src="docs/img/fig_images.png" alt="Images"><br><sub><b>Reference, twin, robot and difference</b> at 10 ms
and 80 ms. Red rims: the twin is darker at shape edges because its band is narrower.</sub></td>
<td><img src="docs/img/fig_limit.png" alt="Similarity limit"><br><sub><b>How close the twin gets:</b> 91–92 %,
including the unseen 40 PWM scans, against the robot's 96–97 % with itself and the 95 % stop line.</sub></td>
</tr>
<tr>
<td><img src="docs/img/fig_vary.png" alt="Vary one setting"><br><sub><b>Which twin setting matters?</b>
Sampling period 0.4 points, delay 0.3, sensor footprint 2.1. Even a 6 mm footprint stays below 95 %.</sub></td>
<td><img src="docs/img/fig_pwm.png" alt="PWM choice"><br><sub><b>Why 30 PWM:</b> doubling PWM halves the scan
time but grows the forward/reverse edge offset from 2.8 to 7.2 mm, a whole row step.</sub></td>
</tr>
</table>

<p align="center"><img src="docs/img/fig_impl.png" width="520" alt="State machine and data flow"><br>
<sub>Report figure 2: the state machine and the robot/twin data flow.</sub></p>

---

## History and what we learned

```mermaid
%%{init: {'gitGraph': {'rotateCommitLabel': false}}}%%
gitGraph
    commit id: "firmware"
    commit id: "scan log"
    commit id: "twin"
    commit id: "any picture"
    commit id: "compare"
    commit id: "load scans"
    branch pr1
    commit id: "Retina fix"
    checkout main
    merge pr1 id: "#1"
    commit id: "#2"
    branch pr3
    commit id: "sheet fit"
    checkout main
    merge pr3 id: "#3"
    branch pr4
    commit id: "sampling"
    checkout main
    merge pr4 id: "#4"
    commit id: "#5-#8 report"
    commit id: "#9 charts"
    commit id: "#10 template"
    commit id: "#11 layout"
    commit id: "#12 review"
    branch pr13
    commit id: "TA fixes"
    commit id: "16 rescans"
    checkout main
    merge pr13 id: "#13"
```
<sub>4–5 Nov: firmware, streamed scan log, digital twin, any picture as a sheet, template compare,
twin loads robot scans. 28–30 Nov: pull requests #1–#8 (twin fixes, dashboard characters, sheet
fitting, sampling setting, report evidence, READMEs, A4 documentation). 30 Nov–1 Dec: #9–#13 (chart
overlaps, template cross-check, column layout, review fixes, the TA's feedback, all 16 scans redone,
footprint terminology, Table 2, evidence on page 4).</sub>

```mermaid
timeline
    title What changed our approach
    4 Nov : U-turns left rows 5-32 mm apart (14 commanded) : switched to back-and-forth rows, no turning
    5 Nov : the twin can load real scans : robot and twin rebuilds scored by the same code
    28 Nov : twin ran at 11 fps and drew sheets at 2x size on Retina Macs : fixed (55 fps, 1 px/mm), else every comparison is wrong
    29 Nov (a) : first real comparison, twin and robot images 25-34 % different : cause was the setup (print scale, start pose), not the robot : added sheet fitting (A key)
    29 Nov (b) : forward and reverse rows disagree by 2.4 mm : a 16 ms reading delay, now modelled in the twin
    29 Nov (c) : 12 scans at 4 sampling rates : the sensor footprint, not sampling, sets the edge up to 40 ms
    30 Nov : TA and peer feedback : 80 ms explanation corrected, IV/DV/CV defined, claims limited to the tested range
    1 Dec : all 16 scans redone (2 per period at 30 and 40 PWM), placement within ±2-4 mm : same findings; first set kept as sampling_scans_v1
```

**What we'd tell the next team:**
1. **Check the setup before blaming the model.** Our first twin-vs-robot gap was mostly the sheet
   fit (scale and position) and where the robot was placed, not the twin itself.
2. **Use a metric that sees the effect.** The 2.4 mm delay comb hardly moves whole-image similarity.
   A forward-vs-reverse edge shift shows it clearly.
3. **Calibrate on one scan, test on others.** It's the only way to show the twin *predicts* rather
   than just fits.
4. **Know when to stop.** Once the twin is within the robot's own repeat-to-repeat difference, more
   model detail can't be seen in the data.
5. **Open questions:** why the robot under-reports distance by 10 % (the print is true
   size; wheel radius?), and what the last 4 similarity points are (per-sensor gains?).

---

## Folder map

```
group_report/
├── README.md                ← this file
├── report/                  main.tex, main.pdf, group_report.docx, report_numbers.tex and
│                            table_sampling.tex (generated), figures/, word/ (Word build)
├── data/
│   ├── sampling_scans/      16 robot scans, 1 Dec (.csv) + dashboard images (.png)
│   ├── sampling_scans_v1/   the first 12 scans (29 Nov), kept for the record
│   ├── robot_scans/         3 earlier scans (run4 = twin calibration, new, run2 rotated)
│   └── shapes_template.png  the scanned picture (A4 page)
├── analysis/
│   ├── rebuild.py           scan CSV → image (same method as the twin and dashboard)
│   ├── measure.py           sheet position/scale fit, forward-reverse row shift, speed
│   ├── edge.py              black-to-white edge samples and widths
│   ├── analyse_sampling.py  every figure and number of the report
│   ├── make_diagram.py      figure 2 (state machine + data flow)
│   ├── make_setup_fig.py    figure 1 (photo + scan path)
│   ├── fit_geometry_sampling.py  sheet position and scale under each scan
│   ├── make_summary_table.py     table 2
│   ├── make_jobs_sampling.py  twin batch job list
│   ├── analyse_group.py, make_jobs.py   the earlier setup/speed/delay study
│   ├── results/             summaries and fitted values
│   ├── twin_batch/          Batch.pde (twin batch driver) + job lists
│   ├── twin_runs/           twin runs of the earlier study
│   ├── twin_runs_sampling/  twin runs of the sampling study (241 runs, 1 Dec scans)
│   └── twin_runs_sampling_v1/  twin runs for the first 12 scans
└── docs/
    ├── make_media.py        README animations and setup diagram
    ├── img/                 GIFs, figure PNGs, setup diagram, robot photos, dashboard screenshot
    └── video/robot_scan.mp4 the real robot scanning, then with the live dashboard (57 s, no sound)
```

The robot firmware, dashboard and twin live at the repository root (`Controller.cpp`,
`dashboard/`, `DigitalTwin/`); see the [main README](../README.md).
