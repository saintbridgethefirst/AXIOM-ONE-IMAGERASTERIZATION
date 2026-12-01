# ImageRaster Digital Twin

A Processing simulation of the raster scan, built on the unit's CW2026 Digital Twin
([paulodowd/RoboticsScienceAndSystems/DigitalTwin](https://github.com/paulodowd/RoboticsScienceAndSystems/tree/main/DigitalTwin)).
It runs the **same raster controller** as the robot (`Controller.pde` is a line-for-line port of
`Controller.cpp`), scans the **same printed sheet** (`surface.png`), and rebuilds the image the
same way, so the twin and the real robot can be compared run for run.

## Run it

1. Install [Processing 4](https://processing.org/download).
2. Open `DigitalTwin/DigitalTwin.pde` and press Run. Keep all the files in a folder called `DigitalTwin`.
3. The twin starts a scan at once (sandbox mode). The right panel shows the printed sheet, the twin's
   rebuild, and the real robot's rebuild.

| Key | Does |
|---|---|
| S / X | start / stop a twin scan |
| N | 10 repeats in a row (fast), for experiments |
| F | fast-forward on/off (sandbox only) |
| P | switch the physical model: **Nominal** (template assumptions) or **Calibrated** (your Phase 1 values) |
| C | copy the scan settings from the robot's dashboard (on the robot's WiFi) |
| M | sandbox / **live comparison** with the real robot |
| I | **load your own picture** as the sheet: rotate and crop it, then give its printed width (also writes a printable PDF) |
| E | rotate/crop that picture again |
| L | **load a robot scan** (the dashboard's *Download CSV*) into the "Real robot" panel |
| A | **fit the sheet to that robot scan**: finds the printed size and where the robot really started (see below) |
| O | lay the robot's (or the twin's) rebuilt image over the sheet |
| R / G | image rebuilds panel / telemetry graphs |
| T, +/-, arrows | track the robot, zoom, pan |

## The printed sheet

> **Our experiments used A4, not this A3 sheet.** Every robot scan and twin run in `group_report/`
> uses an A4 page with four shapes and a ruler, loaded with `I`. The A3 test sheet below is the twin's
> default surface and an optional extra (grey steps and resolution bars).

Print `test_sheet_A3.pdf` on **A3 at 100 % ("Actual size")**. Check the ruler: 0 to 200 should
measure 200 mm. Tape it flat. Put the robot's **wheel-axle centre on the cross**, facing the arrow,
with *Next row is on: the left* (rows go up the page). With the default settings (17 rows × 160 mm,
7 mm pitch) the scan covers all the test patches:

- four shapes, like our original sheet;
- grey steps 0–100 % (sensor response);
- bars **across** the rows, 1–6 mm (along-row resolution: sensor footprint, delay, speed);
- bars **along** the rows, 2–6 mm (across-row resolution: row pitch, pose error).

`surface.png` is the same sheet at 1 pixel per mm, and `surface.json` says where it sits and which
scan settings cover it. The twin reads both when it starts.

## Use your own picture

**In the twin (easiest):** press **I** and pick a PNG or JPG. A full-window editor opens first:

| In the editor | Does |
|---|---|
| drag | draw the crop; drag inside it to move it, drag a corner to resize |
| `[` / `]` | rotate 1° anticlockwise / clockwise (`{` / `}` = 0.1°) |
| R | rotate 90° |
| A | auto-crop: trim the white margins around the drawing |
| F | no crop (whole picture) |
| Enter / Esc | use it / cancel |

The rows run left to right across the picture as the editor shows it, so rotate it the way you
want the robot to scan it. Press Enter, then type how wide you want it printed (mm). The twin lays it out (start cross, wheel ticks, ruler), switches to it at once, and writes
`sheets/<name>.pdf` to print at 100 % plus the dashboard settings that cover it (Rows, Row length;
shown in the status line and printed on the sheet). You can also pick a sheet `.json` or
`_template.png` made by the script below. PDFs can't be loaded: export the page as PNG from Preview
first. The new sheet is saved as `surface.png`, so it is still there next time.

**With the script:** any picture works (a drawing, a logo, a photo). One command makes the printed
sheet and the twin's copy together, so they always match:

```
python3 tools/make_sheet.py my_picture.png --width 150          # grey levels kept
python3 tools/make_sheet.py my_picture.png --width 150 --bw     # pure black and white
python3 tools/make_sheet.py photo.jpg --rotate -3.5 --autocrop --bw   # straighten, trim margins
python3 tools/make_sheet.py scan.png --crop 120,80,1900,1300   # keep a pixel box (left,top,right,bottom)
python3 tools/make_sheet.py --use test_sheet                    # back to the test sheet
```

It writes `DigitalTwin/sheets/<name>.pdf` (print it at 100 %, "Actual size"), picks A4 or A3 for
you, and makes the picture the twin's sheet (restart the sketch). It also prints the **dashboard
settings** that cover the picture (Rows and Row length; they are printed on the sheet too):
type them into the dashboard's Scan settings and press *Send to robot*. The twin uses them
automatically. `sheets/example_house.pdf` is an example on A4. Each sheet also gets a `<name>_template.png`: load it in the dashboard's
*Compare with your template* panel to compare a real scan with it.

Tips: high-contrast pictures scan best (`--bw`); details smaller than about 3 mm blur away (the
sensor footprint); keep the picture under about 170 × 105 mm for A4, or up to about 290 × 190 mm on A3.
The robot itself needs about 10 cm of flat table beyond both ends of the rows.

`tools/make_test_sheet.py` regenerates the test sheet. You can also export any sheet from Inkscape
as PNG at **25.4 dpi** (= 1 px/mm) and set `SURFACE_OFFSET_X_MM/Y_MM` in `DigitalTwin.pde` by hand,
but then delete `surface.json` so it doesn't override them.

## Bring a robot scan into the twin

**After the scan (any time):**

1. On the dashboard, after a scan, press **Download CSV** (the page must be opened from the robot).
2. In the twin press **L** and pick that CSV. It shows in the *Real robot* panel and its path is
   drawn in orange on the sheet. The twin copies the scan's settings from the file (rows, row length,
   pitch, path).
3. Press **S**: the twin scans the same way, and when it finishes the panel shows **twin vs robot**
   (mean image difference) and writes it to `runs/summary.csv`.
4. Press **O** to lay the robot's rebuild over the sheet (press again for the twin's), to see where
   it lands relative to the printed shapes.

**If the overlay doesn't line up, press A.** Two things make the robot's image land off the
sheet: the paper was printed at another size (a printer's "fit to page" shrinks it), or the robot
was placed somewhere other than the printed cross. **A** tries sheet sizes from 60 % to 140 % and
shifts of up to 60 mm, and keeps the one whose darkness best matches what the robot's sensors saw
(correlation, shown before and after). It saves the fitted sheet as `surface.png`/`surface.json`
(with `fitted_scale` and `fitted_to`), reloads the scan and rescans the twin the same way. Example:
a page printed at 90 % and a robot started 18.5 mm off the cross went from match 0.32 to 0.95 and
twin vs robot from 23 % to 7 %. To print a sheet that matches the twin exactly next time, print its
PDF at 100 % and start on the cross; `I` or `make_sheet.py --use` puts the original sheet back.

The twin also loads its own `runs/*_robot.csv` files and the template's 14-column Serial/TCP log.
The sheet in the twin must be the one you scanned (see *Use your own picture*).

## Live comparison with the real robot

1. Upload the latest firmware (it now drops the telemetry *signal* to 0 when a scan ends, which the
   twin needs to see each new scan).
2. Join the robot's WiFi with the laptop running Processing. Press **M**. The status line shows
   "armed" once the robot's telemetry arrives (TCP port 80), and the twin copies the robot's scan
   settings from the dashboard.
3. Start a scan from the dashboard (or the robot's button). The twin starts at the same moment, from
   the same start pose. The orange ghost and trail are the robot's own odometry.
4. When both finish, the twin saves both runs and the **twin vs robot** image difference.

The twin records the robot from its 20 Hz telemetry, which is enough for the comparison. Keep the
dashboard's **Download CSV** (50 Hz) as your main robot data.

## Update the twin with Phase 1 (`ModelParameters.pde`)

Everything physical is in one file, in two sets: `nominalModel()` (the template's ideal robot, keep
it unchanged as your "before") and `calibratedModel()` (your measured robot). The controller never
sees these numbers: like the real robot it only gets encoder counts and sensor readings, and it uses
its own *beliefs* about the wheels from the scan settings. The gap between the two is what produces
pose error in the image.

| Parameter | What to measure |
|---|---|
| wheel radii, separation, rotation efficiency | ruler distance test, straight-line drift, 360° spin |
| motor gain, deadband, time constant, right/left scale | speed vs PWM, smallest PWM that moves, step response |
| sensor positions | underside of the robot (already measured: DN1 28/27, DN2 40/9, DN3 41/0, DN4 40/−9, DN5 28/−27 mm) |
| sensor white/black levels, noise | readings on white paper and black ink, robot still |
| sensor footprint (spot sigma), delay | scan across a sharp edge (the bars), dashboard Auto-calibrate |
| placement error | put the robot on the start cross 10 times |

Values marked `MEASURED` come from our robot; `ESTIMATE` and `PHASE 1` still need your data.

## Results (`runs/`)

Each run writes, in the sketch folder's `runs/`:

- `<run>_twin_<model>.csv`: the dashboard's CSV format (the dashboard and the notebooks can load it),
  plus `true_x_mm, true_y_mm, true_theta_rad`, which only a simulation knows;
- `<run>_robot.csv`: the real robot's run from its telemetry (live comparison);
- PNG images of each rebuild;
- `summary.csv`: one line per run with coverage, **error vs sheet** (mean darkness error over the
  scan area, 0–100 %), **twin vs robot** difference, pose error (mean and max, twin only) and the
  final heading error.

## Experiment ideas for Assessment 2

- **Does updating the twin make it predict the robot?** Same scan, real robot vs twin with
  *Nominal* and with *Calibrated*: compare *twin vs robot* (10 repeats each).
- **Path spacing:** row pitch 5 / 7 / 10 / 13.5 mm against the *bars along rows*.
- **Speed:** scan PWM 20 / 30 / 45 against the *bars across rows* (sensor delay and footprint).
- **Pose error:** back and forth vs U-turns; wrong vs calibrated wheel geometry.
