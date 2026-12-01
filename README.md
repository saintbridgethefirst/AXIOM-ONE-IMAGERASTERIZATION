# ImageRaster: a 3Pi+ that scans pictures, with a live dashboard and a digital twin

The robot scans a printed picture in rows, logging its odometry pose and its five downward
surface sensors (DN1 to DN5). The StampC3 serves a **web dashboard** over its own WiFi that
rebuilds the image while the robot scans. A **Processing digital twin** runs the same controller
over a model of the same sheet, so robot and simulation can be compared scan for scan.

<table>
<tr>
<td width="50%" align="center"><img src="group_report/docs/img/robot_scan.gif" width="260" alt="The real robot scanning the shapes sheet"><br>
<sub><b>The real robot</b> scanning a sheet (6× speed): forward rows, reverse rows, it never turns.</sub></td>
<td width="50%" align="center"><img src="group_report/docs/img/robot_dashboard.gif" width="260" alt="The robot scanning while the dashboard rebuilds the image"><br>
<sub><b>Robot and dashboard together</b> (real time): the image is rebuilt live over WiFi.</sub></td>
</tr>
</table>

<p align="center">
  <img src="group_report/docs/img/scan_build.gif" width="640" alt="Real robot and digital twin rebuilding the same picture row by row">
  <br><sub>A real scan (left) and the digital twin's scan of the same sheet (right), row by row.
  <a href="group_report/docs/video/robot_scan.mp4">Full video (57 s, no sound)</a>.</sub>
</p>

**Contents:**
[How it works](#how-it-works) ·
[Quick start](#quick-start) ·
[Set up and upload](#set-up-and-upload) ·
[Run a scan](#run-a-scan) ·
[Experiment variables](#things-the-dashboard-lets-you-vary-good-experiment-variables) ·
[Troubleshooting](#if-something-looks-wrong) ·
[Bigger scans](#scanning-a-bigger-area) ·
[Digital twin](#digital-twin) ·
[Compare with your template](#compare-the-scan-with-your-template) ·
[Group report](#group-report-real-robot-vs-digital-twin) ·
[History](#project-history)

---

## How it works

### The path: back and forth, no turns

<p align="center"><img src="group_report/docs/img/setup.png" width="600" alt="Top view of the robot on the printed sheet"></p>

**Back and forth (default, sharper).** The robot never turns. It drives row 0 forwards, row 1 in
reverse, and so on, always facing the same way. It steers gently onto the next row line during
a short run-in past each end of the image:

```
 row 2   ~~-------------------->~~
 row 1   ~~<--------------------~~    <-- driven in reverse
 row 0     o------------------->~~    o = start, robot facing right
         |  run-in |  image  | run-in |
```

**U-turns (option).** The robot turns 90°, shifts sideways, and turns 90° again at each row end.
Turning on the spot makes the wheels slip, which spaced our rows 5–32 mm apart instead of 14 mm,
so we switched to back and forth for imaging. Keep U-turns as a comparison for your report.

### The system

```mermaid
flowchart LR
    subgraph ROBOT[3Pi+ robot]
      P[3Pi+ base<br/>motors, encoders,<br/>DN1-DN5 sensors] <-->|I2C| S[StampC3<br/>raster controller<br/>100 Hz, scan log]
    end
    S -->|WiFi :8080| D[Web dashboard<br/>live rebuild, settings,<br/>Download CSV, template compare]
    S -->|WiFi :80<br/>14-column telemetry| T[Digital twin<br/>Processing]
    D -->|scan CSV| T
    D -->|scan CSV| A[Analysis<br/>group_report/analysis]
    T -->|twin CSV| A
```

### The controller (same on the robot and in the twin)

```mermaid
stateDiagram-v2
    direction LR
    [*] --> WAITING
    WAITING --> SETTLING: start (button / dashboard)
    SETTLING --> MARGIN: after 1 s
    MARGIN --> SCANNING_ROW: x enters the image
    SCANNING_ROW --> MARGIN: x leaves the image
    MARGIN --> SETTLING_ROW: 50 mm past the row end<br/>next row, reverse direction
    SETTLING_ROW --> MARGIN: after 300 ms
    SCANNING_ROW --> FINISHED: last row done
    SCANNING_ROW --> STOPPED: a row took > 10 s
```

Each sample (`t, x, y, θ, DN1–DN5, state, row`) is logged every **Δt**: 10, 20 (default), 40 or 80 ms,
set in the dashboard. The dashboard rebuilds the image by placing each reading at the sensor's
position from odometry.

---

## Quick start

```sh
# 1. flash (folder must be called ImageRaster; set your WiFi name in ImageRaster.ino first)
arduino-cli compile --upload -p /dev/cu.usbserial-XXXX \
  --fqbn m5stack:esp32:m5stack_stamp_c3:CDCOnBoot=default,UploadSpeed=115200 .
```

2. Join the robot's WiFi and open **http://192.168.4.1:8080** (port 80 is raw telemetry, not the page).
3. Print a sheet at 100 % / Actual size and put the robot's wheel-axle centre on its start mark. Our
   tests all used an **A4** sheet (four shapes, axle on the printed ruler's 20 mm mark, see `group_report/`); make one from any picture with
   `tools/make_sheet.py` or the twin's `I` key. The **A3** test sheet (`DigitalTwin/test_sheet_A3.pdf`)
   is optional. Press **Start scan**.
4. Press **Download CSV** when it finishes. Load it into the twin with **L** to compare.

<p align="center"><img src="group_report/docs/img/dashboard_compare.jpg" width="620" alt="The dashboard comparing a scan with the template"><br>
<sub>The dashboard comparing a real scan with the printed template.</sub></p>

---

## What changed from the template

| File | Status |
|---|---|
| `ImageRaster.ino` | Template `.ino` plus the dashboard. **Change the WiFi name here.** |
| `Controller.h / .cpp` | Line follower replaced by the raster state machine. Same public shape (`update()`, `setSignal()`, `odometry`). The 14-column Serial/TCP telemetry is unchanged, so the Digital Twin still reads it. The scan log period is a setting (`log_interval_ms`). |
| `ScanLog.h / .cpp` | New: ring buffer of the current run (up to 5000 samples, reserved before WiFi starts). The dashboard downloads it while the robot scans, so scans can be longer. |
| `WebDashboard.h / .cpp` | New: web server on port **8080** (port 80 stays the template's telemetry). |
| `dashboard_html.h` | Generated from `dashboard/dashboard.html`. Do not edit by hand. |
| `dashboard/` | Dashboard source and `make_header.py`. The Arduino IDE ignores this folder. |
| `DigitalTwin/` | The Processing Digital Twin of this scan (see below). The Arduino IDE ignores it. |
| `tools/` | `make_sheet.py` (any picture → print sheet + twin surface), `make_test_sheet.py`, `sensor_layout_check.py`. |
| `group_report/` | Scans, twin runs, analysis and the group report (see below). |
| Everything else | Unchanged files from the SEMTM0043 StampC3 template ([paulodowd/RoboticsScienceAndSystems](https://github.com/paulodowd/RoboticsScienceAndSystems)). |

## Set up and upload

1. Arduino IDE with the **esp32 by Espressif** package (3.x), plus the **LSM6** and **LIS3MDL** libraries by Pololu.
2. Keep all files in a folder called `ImageRaster` and open `ImageRaster.ino`.
3. In `ImageRaster.ino`, set your own WiFi name (unique in the lab) and a password of 8+ characters.
4. Board: **M5StampC3** (M5Stack board package, as in the course's Getting Started page).
   Set **USB CDC On Boot: Disabled** (the StampC3 talks over a USB-serial chip). Upload speed 115200 on macOS.
5. Switch the robot on, then upload. The Serial Monitor (115200) prints the dashboard address.

This compiles cleanly (about 88% of flash).

## Before the first scan

- **Check the sensor positions.** The 3Pi+ sensors are not a straight bar. DN2, DN3 and DN4 sit
  about 9 mm apart near the front (about 40 mm ahead of the axle). DN1 and DN5 sit further out
  (about 27 mm left/right) and further back (about 28 mm ahead). The dashboard's *Image settings →
  Sensor positions* table holds these (measured from a photo, ±2 mm). Check them with a ruler.
  The axle centre is midway between the two wheel centres. A wrong layout smears each shape into
  stripes. The table is remembered by your browser.
- **Row pitch.** The default is 7 mm, ¾ of the ~9 mm DN2–DN3 spacing. The middle sensor tracks of
  neighbouring rows then interleave every ~2.3 mm. 13.5 mm gives ~4.5 mm detail at half the time.
  The dashboard shows these options under the sensor table, and estimates whether a scan fits the
  robot's memory.
- **Wheel separation.** 82.5 mm is the value we calibrated (the template's 90 mm made every U-turn
  over-rotate and the scan drift off the paper). Wheel radii are still the nominal 16 mm.
- **Place the robot** facing along the first row, with DN3 (front centre) at the start edge of
  the image, just above the top of the shapes. With *Next row is on: the left*, the image must
  extend to the robot's left. Leave about 10 cm of free table behind the robot and past the far
  end of the image, for the reverse rows and run-ins.

## Run a scan

1. Join the robot's WiFi on a laptop or phone and open **http://192.168.4.1:8080**.
   Turn off auto-join for other networks: the robot's WiFi has no internet and laptops tend to leave it.
2. Press **Start scan** (or the StampC3 button: the black module with the LED, not the ON/OFF
   button). The robot waits 1 s, then scans.
3. **Stop** (or the StampC3 button again) stops the robot at any time.
4. Press **Download CSV** after each run. This is your raw data for the submission.

The dashboard also loads CSV files: its own exports, or the template's 14-column Serial log.
When it is not connected to a robot it shows a simulated scan so you can explore the controls.

## Things the dashboard lets you vary (good experiment variables)

<p align="center"><img src="group_report/docs/img/sampling.gif" width="560" alt="Robot and twin images at four sampling rates"><br>
<sub>Sampling rate as a variable: the same picture logged every 10, 20, 40 and 80 ms (robot left, twin right).</sub></p>

- **Path**: back and forth vs U-turns. Compare the *Row gaps* readout and the image: same sensors,
  different pose error.
- **Row pitch** (path spacing): gaps, overlap or even interleaving between rows.
- **Scan PWM**: speed against image sharpness (motor lag, sensor timing). Measured: about 77 mm/s
  at 30 PWM and 114 mm/s at 40 PWM.
- **Sampling** (*Log every* 10/20/40/80 ms): how often a sample is logged. Up to 40 ms the image
  hardly changes (the sensor footprint sets the sharpness); at 80 ms the rows break into dots.
- **Brightness scaling**: *each sensor to its own range* vs *one shared range*. The shared range
  shows stripes where sensors differ in offset and gain (your reflectance characterisation).
- **Sensor footprint**: how wide each reading is spread when the image is rebuilt.
- **Auto-calibrate from this scan**: readings that land in the same place should agree. This
  button fits the sensor delay (readings describe where the robot was a few ms earlier) and the
  DN1/DN5 and DN2/DN4 positions so they do, with DN3 as the reference. It writes the result into
  the sensor table. In simulation it recovered a known layout to within ±0.5 mm and a 30 ms delay
  exactly.
- **Deblur**: each reflectance sensor sees a spot several mm wide, which softens every edge.
  Deblur undoes this with Richardson–Lucy deconvolution, using *Sensor blur σ* (default 3 mm)
  plus the footprint. If halos appear, lower σ. It is skipped while a scan is running.
- **Use** column in the sensor table: leave sensors out of the image (for example DN1/DN5) to see
  what each one contributes.
- **Tone**: smooth (raw tones), high contrast, or black and white (threshold at 50%).
- **Wheel geometry**: rerun with nominal vs calibrated values and compare the rows' alignment.

## If something looks wrong

| Symptom | Likely cause |
|---|---|
| "Turn timed out" (U-turns) | *Turn min* PWM is inside the motor deadband. Raise it (the robot now also boosts a stalled turn by itself). |
| *Row gaps* far from the target | Wheel slip or wrong wheel geometry. Use back and forth, and check the separation. |
| "Row timed out" | Scan PWM too low to move the robot. |
| Shapes smeared into horizontal stripes | The sensor position table doesn't match the robot. |
| Rows shifted against each other | Wheel radius / separation not calibrated, or the sensor positions are wrong. |
| Shape edges look comb-like (forward and reverse rows offset) | The robot's ~16 ms reading delay: edges shift by about 2 × speed × delay (2.6 mm at 30 PWM). *Auto-calibrate* fits it. |
| The image is mirrored or stretched | Sensor positions are wrong, or *Next row is on* is the wrong side. |
| "...samples were overwritten" | The scan was bigger than the robot's memory and the page wasn't downloading (closed, or the laptop left the robot's WiFi). Keep the page open for big scans. |
| The page does not load, or "No reply from the robot" | Check you are on the robot's WiFi (laptops switch back to networks with internet) and include `:8080` in the address. |
| The button does nothing | Use the StampC3's own button (the black module), not ON/OFF; check the batteries' direction. |

## Scanning a bigger area

<details>
<summary>Settings for A4/A3 and what to know for long scans</summary>

The scan area is set entirely from **Scan settings**, with no code changes:

- **Width** (along the rows) = **Row length**. Make it the template width + about 20 mm.
- **Height** (across the rows) = (**Rows** − 1) × **Row pitch** + about 18 mm (the DN2–DN4 span).
  So **Rows** = (height − 18) / pitch + 1.
- The estimate under the pattern settings shows the time and the number of samples.

| Template (area scanned) | Row length | Pitch | Rows | Time at ~58 mm/s (our robot later measured ~77 mm/s at 30 PWM, so expect less) |
|---|---|---|---|---|
| Your current sheet (~160 × 130 mm) | 160 | 7 | 17 | ~1.5 min (measured: 67 s) |
| Full A4 page (~200 × 270 mm) | 200 | 7 | 37 | ~3.5 min |
| Full A4, faster | 200 | 13.5 | 19 | ~1.8 min |
| A3 landscape (~400 × 280 mm) | 400 | 13.5 | 20 | ~3 min |

Things to know for big scans:

- **Keep the dashboard open on the robot's WiFi until the scan ends.** The robot only holds
  about 4000 samples (about 80 s at 50 Hz) and the page downloads them as it goes. If the page is
  closed, the oldest samples are overwritten and the page says how many were lost.
- **Table space.** The robot drives the run-in (50 mm) plus its own radius (~50 mm) past both
  ends of every row, so leave ~10 cm of flat table on both sides of the template. Leave ~6 cm
  beyond the first and last rows.
- **Odometry error grows with distance.** On a large area, calibrate the wheels:
  - *Distance:* scan 1 row of 400 mm along a ruler. If the robot really travelled D mm, set both
    wheel radii to 16 × D / 400.
  - *Straightness:* in the same run, measure how far the robot ended up to the side, e (mm,
    positive if it drifted left). Multiply the right radius by (1 + e × separation / D²) and the
    left by (1 − e × separation / D²).
- **Paper.** Tape all corners flat. A curled sheet changes the sensor height and the readings.
  Fresh batteries help the robot keep a steady speed on long runs.
</details>

## Digital Twin

`DigitalTwin/` is the unit's Processing Digital Twin with this raster controller ported into it
(`Controller.pde` mirrors `Controller.cpp`), an optional printable A3 test sheet that matches its default
surface (our tests used an A4 sheet instead; see below),
a physical model to update with your Phase 1 results (`ModelParameters.pde`), and a live comparison
mode that runs the twin alongside the real robot and compares the two rebuilt images.
`tools/make_sheet.py` turns any picture into a matching print sheet + twin surface, and tells
you the dashboard settings (Rows, Row length) that cover it.
See [DigitalTwin/README.md](DigitalTwin/README.md).

> **Which paper size?** All our robot scans and twin runs (the group report) use an **A4** page: four
> shapes and a mm ruler. The twin opens on the **A3** test sheet by default; switch it to your sheet with
> `I` (any picture) or `python3 tools/make_sheet.py --use <name>`. The A3 sheet is only needed if you
> want its grey steps and resolution bars.

| Key | Does | Key | Does |
|---|---|---|---|
| S / X | start / stop a twin scan | L | load a robot scan (dashboard CSV) |
| N | 10 repeats (fast) | A | fit the sheet's size and position to that scan |
| F | fast-forward | O | overlay robot/twin rebuild on the sheet |
| P | nominal / calibrated model | C | copy settings from the robot (on its WiFi) |
| M | sandbox / live comparison | I / E | load / re-crop your own picture as the sheet |

The firmware's telemetry *signal* column (column 14) is 1 only while a scan runs, so the twin can
start and end with each robot scan.

The template code (StampC3 and Digital Twin) is from the unit's repository, which is licensed under
GPL-3.0; files derived from it carry that licence when shared.

## Compare the scan with your template

The dashboard's **Compare with your template** panel shows your printed picture, the robot's scan
and a difference map side by side, with an error score (mean darkness difference, the same measure
the Digital Twin uses) and a correlation.

1. **Load template…** and pick the picture you printed (PNG, JPG or SVG).
   - Sheets from `tools/make_sheet.py`: load `DigitalTwin/sheets/<name>_template.png`. It knows
     where it was printed relative to the start cross, so it lines up by itself.
   - Any other picture: the panel reads the printed size from the file if it can, otherwise type the
     **printed width** in mm.
   - A PDF: open it in Preview, *File > Export*, PNG, 150 pixels/inch, and load the PNG (the robot's
     WiFi has no internet, so the page can't open PDFs itself).
2. Press **Auto-align**. It finds where the picture sits under the scan and, with *Fit scale too*,
   how much the scan is stretched. If the printed size is known, a scale away from 1.000 along the
   rows points at the wheel radius, and the panel suggests a corrected value.
3. Red in the difference map is ink the scan shows but the template doesn't; blue is ink the scan
   missed. *Blur template like the sensor* compares against what an ideal sensor would see, which
   separates position errors from the sensor's own blur.

The template is remembered by this browser.

## Getting a crisp image (no re-scan needed)

1. After a scan, press **Auto-calibrate from this scan**.
2. Set **Deblur → Strong** (the default), with **Sensor blur σ** around 3 mm.
3. For outlines, set **Tone → Black and white**. Keep **Smooth pixels** on with a 1 mm cell.

## Editing the dashboard

Edit `dashboard/dashboard.html`, then run `python3 dashboard/make_header.py` and upload again.

---

## Group report: real robot vs digital twin

[`group_report/`](group_report/README.md) holds our experiments: 15 robot scans, about 390 twin runs,
the analysis that makes every figure, and the report. It explains how sampling rate, a ~16 ms reading
delay and the sensor footprint shape the image, and how close the twin gets, with step-by-step
instructions to repeat it.

<table>
<tr>
<td width="50%"><img src="group_report/docs/img/fig_limit.png" alt="Twin vs robot similarity"><br>
<sub>The twin matches the robot at 91–92 %, including speeds it was never tuned on; the robot
matches itself at 96–97 %.</sub></td>
<td width="50%"><img src="group_report/docs/img/fig_step.png" alt="Edge step response"><br>
<sub>A black/white edge as a step response: the robot reads about 20 ms late and rises more slowly
than the twin (a wider edge with long tails).</sub></td>
</tr>
</table>

## Project history

```mermaid
timeline
    title ImageRaster
    4 Nov : raster firmware and live dashboard : streamed scan log : digital twin with the same controller
    5 Nov : any picture as a sheet (make_sheet.py) : dashboard template compare : twin loads real scans
    28 Nov : twin fixed for Retina Macs (5x faster, correct sheet size)
    29 Nov : sheet fitting in the twin : sampling rate as a setting : 12 sampling-rate scans
    30 Nov : group report evidence, README with video and animations
```

Pull requests: [#1](https://github.com/saintbridgethefirst/AXIOM-ONE-IMAGERASTERIZATION/pull/1) twin speed and
picture loading · [#2](https://github.com/saintbridgethefirst/AXIOM-ONE-IMAGERASTERIZATION/pull/2) dashboard
characters · [#3](https://github.com/saintbridgethefirst/AXIOM-ONE-IMAGERASTERIZATION/pull/3) fit sheet to scan ·
[#4](https://github.com/saintbridgethefirst/AXIOM-ONE-IMAGERASTERIZATION/pull/4) sampling-rate setting ·
[#5](https://github.com/saintbridgethefirst/AXIOM-ONE-IMAGERASTERIZATION/pull/5) group report evidence.
