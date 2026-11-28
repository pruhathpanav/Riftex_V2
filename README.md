# Riftex_V2 — Road Irregularity Finding and Tracking Expert V2

An AI-powered road-inspection prototype for the **Raspberry Pi 5** that:

- 📷 **Detects potholes** with the Raspberry Pi AI Camera (Sony IMX500 intelligent vision sensor — inference runs on the sensor itself)
- 📸 **Takes a photo of every confirmed pothole** (annotated frame with bounding box + a clean raw frame)
- 📏 **Estimates pothole depth** with a VL53L0X laser Time-of-Flight sensor
- 🛰️ **Records the GPS location** of every detection with a NEO-6M module
- 💾 **Stores everything in a SQLite database** and serves a **live liquid-glass (iOS-style) web dashboard** from the Pi
- 🗺️ **Shows every GPS-tagged pothole on a Leaflet + OpenStreetMap map** (light theme) — click a pin to see the pothole id, photo, depth, severity and coordinates

This is a personal prototype. Everything runs locally on the Pi — no cloud services are needed.

---

## 1. How a pothole gets recorded

```
AI Camera (IMX500)          VL53L0X (I2C)          NEO-6M (UART)
     │  pothole seen             │  distance            │  lat/lon
     │  in frame N               │  to surface          │
     ▼                           ▼                      ▼
┌──────────────────────────────────────────────────────────────────┐
│ Raspberry Pi 5 — Riftex_V2 application                           │
│  • start-up: lidar MEASURES the road baseline on the flat road   │
│  • pothole seen in 3+ consecutive frames  → CONFIRMED            │
│  • several potholes? → the one NEAREST the lidar beam is taken   │
│  • system WAITS until the lidar reads that pothole's depth       │
│    (photo + record are completed at that moment)                 │
│  • cooldown timer avoids re-shooting the same pothole            │
│  • saves  pothole_<id>_annotated.jpg + pothole_<id>_raw.jpg      │
│    (named after the database record id: pothole #1 → pothole_1…) │
│  • inserts one SQLite row (time, GPS, depth, severity, conf, …)  │
│  • dashboard updates the live feed, counters and pothole log     │
└──────────────────────────────────────────────────────────────────┘
```

There is **no permanent road baseline**. On every start the lidar samples the
surface under the rig for ~2.5 s (keep it on the flat road!) and the median
becomes the live baseline; the dashboard can also trigger a re-measurement
anytime with the **Recalibrate** button.

Depth estimate = median-filtered sensor distance − measured baseline.
Example from the foam-road prototype: baseline **100 mm** measured over flat
foam, sensor reads **135 mm** over a white depression → estimated depth
**35 mm** (severity *Moderate*).

A confirmed pothole is **held pending until the lidar actually measures it**:
the system waits (up to `TOF_WAIT_SEC`, default 4 s) for a fresh reading with
`depth ≥ DEPTH_MIN_MM` — i.e. the beam is over the pictured depression — and
only then takes the photo and writes the record with that depth attached.
If the beam misses the hole (or no sensor is connected) the event is still
recorded after the timeout, marked *Unknown* severity with a note in the
`notes` column.

Severity classes (configurable in `config.py`):

| Estimated depth        | Severity |
| ---------------------- | -------- |
| < 10 mm (noise floor)  | treated as flat surface |
| 10 – 24 mm             | Shallow  |
| 25 – 59 mm             | Moderate |
| ≥ 60 mm                | Severe   |
| no valid reading       | Unknown  |

---

## 2. Hardware

| Component | Role | Interface |
| --------- | ---- | --------- |
| Raspberry Pi 5 (4/8 GB) | main computer, dashboard, storage | — |
| Raspberry Pi AI Camera (IMX500) | pothole detection on-sensor | CSI cam connector |
| VL53L0X ToF laser sensor | depth estimation | I²C (addr `0x29`) |
| NEO-6M GPS module | geographical tracking | UART `9600` baud |
| microSD card (32 GB+), 5 V/5 A PSU | storage & power | — |

The VL53L0X and NEO-6M are **optional** — the app starts fine without them and the dashboard shows them as *not connected*. Wire them whenever they arrive.

### Wiring (Pi 5 header)

**VL53L0X → Pi (I²C)**

| VL53L0X pin | Pi 5 pin | Signal |
| ----------- | -------- | ------ |
| VIN | 1 | 3V3 |
| GND | 6 | GND |
| SDA | 3 | GPIO2 / I²C SDA |
| SCL | 5 | GPIO3 / I²C SCL |

**NEO-6M → Pi (UART)**

| NEO-6M pin | Pi 5 pin | Signal |
| ---------- | -------- | ------ |
| VCC | 1 | 3V3 (check your module — some accept 5 V) |
| GND | 9 | GND |
| TX  | 10 | GPIO15 / RXD ← data into the Pi |
| RX  | 8  | GPIO14 / TXD |

> The Pi GPIO header is **3.3 V logic** — never connect a 5 V-logic TX line directly to GPIO15.

Enable the interfaces once:

```bash
sudo raspi-config nonint do_i2c 0          # enable I2C
sudo raspi-config nonint do_serial_hw 0    # enable UART on the GPIO header
sudo raspi-config nonint do_serial_con 1   # disable the login shell over serial
sudo reboot
```

On the Pi 5 the GPIO-header UART appears as **`/dev/ttyAMA0`** (the default in `config.py`).

---

## 3. Software installation

```bash
# system packages (picamera2 must come from apt — it matches system libcamera)
sudo apt update
sudo apt install -y python3-picamera2 python3-opencv
sudo apt install -y imx500-all          # IMX500 firmware + stock model zoo
sudo reboot

# project + python dependencies
cd ~
# copy the Riftex_V2 folder here, then:
cd Riftex_V2
python3 -m venv --system-site-packages ~/riftex-env
source ~/riftex-env/bin/activate
pip install -r requirements.txt
```

### Run

```bash
source ~/riftex-env/bin/activate
cd ~/Riftex_V2
python3 riftex_main.py
```

Then open the dashboard from any device on the same network:

```
http://<raspberry-pi-ip>:5000
```

The dashboard is laid out for the Raspberry Pi display: the **live camera
feed, the pothole map and every sensor readout (GPS, lidar gauge, session)
fill one full screen with no scrolling**. The full **pothole log sits just
below the fold** — scroll down to see the detection records, photo
thumbnails and the CSV export. The log has a **Clear all** button that
deletes every record together with its `pothole_<id>_*.jpg` photos and
resets the numbering, so the next pothole becomes **#1** again (a confirm
dialog asks before deleting).

The map shows one severity-coloured pin per pothole (click a pin or a log
row to see the id, photo, depth and coordinates). (Vehicle speed is
intentionally not shown or stored.)

> The map library (Leaflet) is bundled with the project and works offline,
> but the **map tiles themselves come from openstreetmap.org** — the Pi (or
> the device you open the dashboard from) needs internet for the background
> map. Without internet the pins, ids and popups still work and a notice is
> shown instead of the tiles.

### Demo without hardware

```bash
python3 riftex_main.py --simulate
```

Synthetic road frames with a drifting white depression, simulated GPS and a
simulated depth sensor — perfect for testing the dashboard on a laptop or
before the sensors are wired. All simulated values are flagged on screen.

### Useful CLI options

```
--model PATH      load a specific .rpk        --labels PATH   custom labels.txt
--threshold 0.55  detection confidence        --port 5000     dashboard port
--no-gps          disable GPS reader          --no-tof        disable depth sensor
--simulate        hardware-free demo          --debug         verbose errors
```

---

## 4. Where the data lives

```
Riftex_V2/
├── riftex_main.py            ← start here
├── config.py                 ← every setting (thresholds, ports, paths…)
├── riftex/                   ← application modules
│   ├── camera.py             ← IMX500 pipeline + simulated camera
│   ├── detector.py           ← 3-frame confirmation + cooldown logic
│   ├── tof.py                ← VL53L0X depth sensor
│   ├── gps.py                ← NEO-6M NMEA reader
│   ├── storage.py            ← SQLite database
│   ├── dashboard.py          ← Flask server / MJPEG / API / map data
│   └── imaging.py            ← box drawing, JPEG encode/save
├── templates/  static/       ← dashboard UI (offline, no CDNs)
│   └── static/vendor/        ← bundled Leaflet map library
├── tools/                    ← test_camera / test_tof / test_gps /
│                               calibrate_tof / export_csv
├── models/                   ← put your custom pothole .rpk here
└── data/                     ← created at runtime
    ├── riftex_v2.db          ← SQLite database (all detections)
    └── photos/               ← pothole_<id>_annotated.jpg / _raw.jpg
```

**Photo naming = pothole id.** Every confirmed pothole gets a database row
`#1, #2, #3, …` and its photos are saved as
`pothole_1_annotated.jpg` / `pothole_1_raw.jpg`, `pothole_2_annotated.jpg`,
and so on. The CSV export (`/export.csv` or `tools/export_csv.py`) contains
the same ids in the `id` column and exactly these filenames in the
`image_annotated` / `image_raw` columns — so a photo can always be matched
to its database record and to its map pin.

Export the whole database as CSV anytime:

```bash
python3 tools/export_csv.py              # -> riftex_v2_export.csv
# or simply open  http://<pi-ip>:5000/export.csv
```

**Clearing the log.** The **Clear all** button in the pothole log (or
`POST /api/events/clear`) deletes every record and its photos and resets
the id counter — the next confirmed pothole is **#1** again.

---

## 5. Road baseline calibration (automatic)

The baseline is **measured, not configured** — the mounting height and the
surface decide it, so it changes from setup to setup:

1. Mount the VL53L0X rigidly, pointing straight down at the surface
   (100–300 mm above it works well).
2. Start the app with the rig sitting on the **flat / normal road**. During
   the first ~2.5 s the sensor samples the surface and the dashboard shows
   `CALIBRATING`; then the baseline appears in the depth card
   (e.g. `101 mm · auto`).
3. Wrong surface, bumped the rig, or want to re-zero? Press
   **↻ Recalibrate road baseline** on the dashboard (same 2.5 s sampling).
4. If the surface is not stable during calibration (spread > 12 mm), the app
   retries twice and then falls back to `TOF_BASELINE_FALLBACK_MM`, clearly
   flagged as `fallback` on the dashboard.

`python3 tools/calibrate_tof.py` is no longer needed for calibration — it
stays as a **sensor health check** (prints median + spread of your mounting).
`python3 tools/test_tof.py` shows the live calibrated pipeline.

Keep in mind: on a real moving vehicle, suspension movement, inclination and
vibration all influence the reading — rigid mounting is the practical answer
for the prototype stage.

---

## 6. Building your own pothole model — from zero to `.rpk`

The stock **YOLO11n** model that ships with the IMX500 model zoo is only a
**pipeline-test** model — it detects COCO objects (people, cars…), not
potholes. This section walks you through the whole chain **click by click**,
assuming you have never used Roboflow or packed a model before:

```
 your photos ──► Roboflow (web) ──► dataset zip ──► YOLO11n training ──► best.pt
                  annotate + split   (YOLO format)   on your Linux PC     │
                                                                          ▼
 Riftex_V2/models/pothole_yolo11n.rpk ◄── imx500-package ◄── packerOut.zip
        + labels.txt                        (on the Pi)     (INT8 export)
```

**Where each step runs:**

| Step | Where | Needs internet? |
| ---- | ----- | --------------- |
| 1–2 Collect + upload photos | your phone / PC | yes (upload) |
| 3–6 Roboflow annotate, generate, export | any browser | yes |
| 7 Train YOLO11n | **Linux PC** (or free Roboflow/Colab GPU) | no, after download |
| 8 IMX500 INT8 export → `packerOut.zip` | **Linux PC** with Java 17 | no |
| 9 Pack `.rpk` with `imx500-package` | **Raspberry Pi** | no |
| 10 Deploy into Riftex_V2 + test | Raspberry Pi | no |

> ⚠️ Step 8 (the IMX500 export) only works on **Linux x86 with Java 17+ and
> Python 3.10–3.12** — it does **not** run on the Pi, Windows or macOS.
> Everything else (Roboflow, packing, deploying) is OS-independent.

---

### 6.1 What you need

- A free [Roboflow](https://app.roboflow.com) account (sign up with e-mail or
  Google — the free plan is enough for a few hundred images).
- A normal web browser (Roboflow works on Windows, macOS, Linux, even a tablet).
- For training + IMX export: a **Linux PC** (Ubuntu/Debian) with Python
  3.10–3.12 and ~5 GB free disk. A GPU speeds training up but is **not**
  required for YOLO11n at 640 px (a few hours on CPU, ~30–60 min on a laptop GPU).
- The Raspberry Pi with the AI Camera connected, `imx500-tools` installed
  (step 9 below).

### 6.2 Step 1 — Collect pothole photos

The model can only be as good as the pictures it sees.

- **Target: 150–400 images.** Fewer than ~100 makes the model fragile.
- Mix in **all three sources**:
  1. your **foam-road rig** (black foam sheet + white depressions) shot from
     many angles, heights (30–120 cm) and distances;
  2. **real potholes** — walk around with your phone, or use the Riftex rig;
  3. pictures from the web of damaged roads (watch licences if you ever publish).
- Vary lighting: sunny, cloudy, dusk, indoor. Vary angle: straight down,
  oblique, close-up, wide.
- Add **~10 % background images with NO pothole** (plain road, kerb, grass).
  These teach the model what *not* to detect and strongly reduce false
  positives. Don't skip them.
- Phone JPEGs are fine (any resolution ≥ 640 px). No renaming needed —
  Roboflow handles names.

Put them all in one folder on your PC, e.g. `pothole_photos/`.

### 6.3 Step 2 — Create the Roboflow project (click by click)

1. Open **https://app.roboflow.com** and sign up / log in.
2. First visit: it asks for a **Workspace** name. Type `riftex`, choose the
   **Free** plan, pick "Personal/other" when asked what you're building.
3. Click the blue **＋ Create Project** button (top-left of the dashboard).
4. Fill the dialog:
   - **Project Name:** `pothole-detector`
   - **Project Type:** choose **Object Detection** ← important, not
     Classification or Segmentation
   - **Project Group:** leave default / `riftex`
   - Press **Create Project**.
5. A project page opens with a big **Upload** area. Keep it open — next step.

> **Naming rule:** the first class you create in the annotation step (6.5)
> becomes class index **0**. It MUST be named exactly `pothole` (lowercase,
> no spaces) — `config.py` matches detections by that name
> (`POTHOLE_CLASS_NAMES = ("pothole",)`).

### 6.4 Step 3 — Upload the images

1. Inside the project, drag the whole `pothole_photos/` folder onto the
   upload area (or click **Upload** → *Select files / Select folder*).
2. A dialog shows the upload queue and asks for an **assignment**: choose
   **Batch Annotate → Annotate** (not "skip" — you want them in the
   annotation queue).
3. When the progress bars finish, press **Finish Uploading → Save and Continue**.
4. You land on the **Annotate** view: every image is listed with status
   `None` (unannotated).

### 6.5 Step 4 — Annotate (draw the boxes)

This is the part that decides model quality. Take your time here.

1. Click the first image. The **annotation editor** opens.
2. The left panel lists labels. The first time, click **Annotate →** the
   **bounding-box tool**, then click **"+ Add Label"** (or the label input
   box) and type **`pothole`** exactly (lowercase). From now on it's the
   only class you'll ever pick in this project.
3. **Click and drag** a rectangle around the pothole. Rules for a good box:
   - **tight** — the box edge should touch the broken/cracked rim, with as
     little healthy road inside as possible;
   - **complete** — the whole hole including its shadowed rim, but not the
     shadow 20 cm away from it;
   - draw **one box per pothole** — two holes side by side = two boxes,
     even if they almost touch;
   - a huge collapsed road section = one big box is fine.
4. Press **Save** (bottom) then **→** (or `Save and Next`) to move to the
   next image. The keyboard shortcuts are listed right inside the editor —
   use them, annotating 200 images goes much faster.
5. **Background images** (the ones with no pothole): just open them, add
   **no boxes**, press **Save / Mark as Reviewed → No findings**. An image
   with zero boxes is a valid "negative" example — do not delete it.
6. When every image is annotated, the Annotate page shows **0 unannotated**.

> Quality checklist before you continue: open 10 random images and ask —
> are the boxes tight? did I miss small potholes? did I accidentally draw a
> box on a shadow/oil stain? Fixing 5 minutes here saves hours of
> "why does it detect my shadow" later.

### 6.6 Step 5 — Generate the dataset (version 1)

"Generate" bakes your raw annotations into a training-ready dataset version
with preprocessing, augmentation and splits applied.

1. In the project's left sidebar click **Generate** → **Create Generated Version**.
2. **Preprocessing** (keep it minimal):
   - ✅ **Auto-Orient** — strips confusing EXIF rotation from phone photos;
   - ✅ **Resize: Stretch to 640 × 640** — matches the YOLO11n / IMX500 input;
   - leave everything else off (no tile, no grayscale, no static crop).
3. **Augmentation** — creates modified copies so the model generalises.
   Click **Add Augmentation** and enable:
   - **Flip: Horizontal**
   - **Brightness: between −25 % and +25 %**
   - **Blur: up to 2.5 px**
   - **Cutout: 0–5 boxes** (little masked patches — teaches robustness)
   - Leave **everything else off**. No vertical flip, no 90° rotations, no
     shear — a road seen upside-down is not a road your camera will ever show.
   - If asked "how many augmentations per image", 1–2× is enough.
4. Train/valid/test **split**: keep the default **70 % / 20 % / 10 %**
   (Roboflow assigns images randomly — good enough).
5. Press **Generate** and wait ~1 min. You now have **Version 1**.

### 6.7 Step 6 — Export the dataset to your PC

1. Open **Versions → v1** and press **Download Dataset**.
2. **Format:** choose **YOLOv11** (Ultralytics). If your workspace doesn't
   offer YOLOv11 yet, **YOLOv8 PyTorch** is the identical folder format —
   pick it, it trains with YOLO11 exactly the same.
3. Choose **Download zip to computer** (or copy the `curl` link they show
   and run it on the PC).
4. Unzip on your **Linux PC**, e.g. into `~/datasets/pothole/`. You'll find:

   ```
   ~/datasets/pothole/
   ├── data.yaml            ← class names + paths (this file matters later!)
   ├── train/
   │   ├── images/          ← ~70 % of the photos
   │   └── labels/          ← one .txt per image:  "0 cx cy w h" (normalised)
   ├── valid/images/ + labels/    ← 20 %
   └── test/images/  + labels/    ← 10 %
   ```

   Each label line means: `class_id centre_x centre_y width height`, all
   0…1 relative to image size. Every class id `0` = `pothole` (check
   `data.yaml` — the first `names:` entry must be `pothole`).

### 6.8 Step 7 — Train YOLO11n on the Linux PC

```bash
# one-time setup
python3 -m venv ~/yolo-env && source ~/yolo-env/bin/activate
pip install ultralytics          # pulls PyTorch etc. (few minutes)

# download the starter weights (~5 MB, auto-happens on first use too)
wget https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt

# train!
yolo detect train \
  data=$HOME/datasets/pothole/data.yaml \
  model=yolo11n.pt \
  imgsz=640 \
  epochs=100 \
  batch=16
```

- `epochs=100` means "study the whole dataset 100 times". Watch the console:
  `box_loss`/`cls_loss` should fall steadily.
- On CPU expect a few hours; on any CUDA GPU, under an hour.
- Results land in **`runs/detect/train/`**:
  - `weights/best.pt` ← **the model you want**
  - `weights/last.pt` (final epoch, usually slightly worse than best)
  - `results.png` (loss/mAP curves), `confusion_matrix.png`
- Sanity-check: `yolo detect predict model=runs/detect/train/weights/best.pt
  source=$HOME/datasets/pothole/test/images` writes annotated previews into
  `runs/detect/predict/`. Open a few: are the boxes tight and complete?
- On clean foam-road data you should reach **mAP50 ≳ 0.90**; on messy real
  road data 0.6–0.8 is already workable.

### 6.9 Step 8 — Convert for the IMX500 sensor (`packerOut.zip`)

The IMX500 cannot run a `.pt` file — it needs an **INT8-quantised** network
package. Ultralytics builds it for you, but only on **Linux x86 + Java 17**:

```bash
sudo apt update && sudo apt install -y openjdk-17-jdk   # if Java is missing
java -version                                            # must print 17+

# in the same venv as step 7 (ultralytics already installed)
source ~/yolo-env/bin/activate
python3 - <<'PY'
from ultralytics import YOLO
YOLO("runs/detect/train/weights/best.pt").export(
    format="imx",
    data="/home/YOURNAME/datasets/pothole/data.yaml",  # absolute path — required
    imgsz=640,
)
PY
```

- The `data=` argument is **mandatory** for `format="imx"`: the exporter
  replays a few hundred of your real training images through the network to
  calibrate the INT8 quantisation ("Post-Training Quantisation").
- Expect **10–40 minutes** and a lot of console output. The final line ends
  with something like `imx model exported to …/best_imx_model`.
- The output you need is:

  ```
  runs/detect/train/weights/best_imx_model/packerOut.zip
  ```

> 💡 **No Linux PC at all?** Train on a free **Google Colab** notebook
> (Linux VM with GPU) and run the same two steps there, then download
> `packerOut.zip`.

### 6.10 Step 9 — Pack the `.rpk` on the Raspberry Pi

`packerOut.zip` is Sony's raw compiler output; the Pi tool `imx500-package`
turns it into the `.rpk` the camera firmware actually loads.

1. Copy the zip from the PC to the Pi (from the PC, adjust the hostname/IP):

   ```bash
   scp runs/detect/train/weights/best_imx_model/packerOut.zip \
       riftex@<pi-ip>:~/
   ```

2. On the **Pi**:

   ```bash
   sudo apt update
   sudo apt install -y imx500-tools          # provides imx500-package

   imx500-package -i ~/packerOut.zip -o ~/pothole_rpk
   ```

   → creates `~/pothole_rpk/network.rpk` (plus logs).

3. Install it into the project — **keep "pothole" in the filename**, the
   auto-detector in `riftex/camera.py` prefers any `models/*pothole*.rpk`:

   ```bash
   mkdir -p ~/Riftex_V2/models
   cp ~/pothole_rpk/network.rpk  ~/Riftex_V2/models/pothole_yolo11n.rpk
   ```

4. **Create the labels file.** Custom rpks do **not** embed class names, and
   without labels the confirm-logic can never match `pothole`:

   ```bash
   echo "pothole" > ~/Riftex_V2/models/labels.txt
   ```

   (one line, exactly `pothole`, lowercase, no trailing spaces)

5. Point `config.py` at both files (open `config.py`, section *Camera / AI
   model*):

   ```python
   MODEL_PATH = os.path.join(BASE_DIR, "models", "pothole_yolo11n.rpk")
   LABELS_PATH = os.path.join(BASE_DIR, "models", "labels.txt")  # line: pothole
   ```

### 6.11 Step 10 — Verify before the full app

```bash
cd ~/Riftex_V2 && python3 tools/test_camera.py
```

Expected output:

```
model path      : /home/<you>/Riftex_V2/models/pothole_yolo11n.rpk
labels_loaded=1 ... label=pothole conf=0.87 box=[...]
confirm 1/3 ... 2/3 ... 3/3  →  photo saved to data/photos/
```

`labels_loaded=1` (not 0) and `label=pothole` are the two things to check —
if they're wrong, nothing will ever be confirmed (see table below). Then
start the real app: `python3 riftex_main.py`.

### 6.12 Model-pipeline troubleshooting

| Symptom | Likely cause / fix |
| ------- | ------------------ |
| `export(format="imx")` errors about Java | Java 17 missing on the PC — `sudo apt install openjdk-17-jdk` |
| Export says `data` is required | you forgot `data=…/data.yaml` (needed for INT8 calibration), or the path is relative — use the absolute path |
| Export fails on Windows / macOS / the Pi | expected — the IMX exporter only runs on Linux x86; use a Linux PC or Google Colab |
| `imx500-package: command not found` | `sudo apt install imx500-tools` on the **Pi** |
| `network.rpk` missing in the output dir | the `-o` directory must not exist beforehand or must be empty; re-run with a fresh directory name |
| Dashboard shows `labels_loaded=0` | `LABELS_PATH` empty or wrong path — set it to the `labels.txt` you created in 6.10 |
| Model loads, detections appear, but confirm stays `0/3` | the label isn't matching: the first class in Roboflow must be exactly `pothole`; check `labels.txt` content and `POTHOLE_CLASS_NAMES` in `config.py` |
| Detections named something else / index errors | labels file order doesn't match the training classes — `labels.txt` must list the classes in the same order as `data.yaml` |
| Detects everything as pothole (false positives) | you skipped the no-pothole background images (6.2) or augmentation was too weak; add negatives and regenerate the dataset |
| Misses real potholes | more varied training images, more epochs, lower `CONFIDENCE_THRESHOLD` (`--threshold 0.4`) to test |
| Model loads but FPS is very low | normal for larger inputs — keep `imgsz=640` and YOLO11**n**; the IMX500 runs it on-sensor at ~30 fps |

Official references:
https://www.raspberrypi.com/documentation/accessories/ai-camera.html ·
https://docs.ultralytics.com/integrations/sony-imx500 ·
https://docs.roboflow.com

Verify each step with `python3 tools/test_camera.py` before starting the app.

---

## 7. Troubleshooting

| Symptom | Likely cause / fix |
| ------- | ------------------ |
| `No .rpk model found` | run `sudo apt install imx500-all`, or point `MODEL_PATH` / `--model` at a real `.rpk` |
| Camera offline on dashboard | check the CSI ribbon (contacts face the correct way), `rpicam-hello` should show the camera |
| Model loads but no detections | confidence too high (`--threshold 0.3` to test), or you are still running the stock COCO model — it has no `pothole` class yet |
| VL53L0X *not connected* | enable I²C in raspi-config, check wiring, `i2cdetect -y 1` must list `29` |
| Dashboard shows baseline `· fallback` | calibration failed (unstable surface / vibrating mount) — recalibrate from the dashboard while standing on the flat road |
| Events recorded with *Unknown* depth | lidar timeout: beam missed the depression or sensor absent (`notes` column says `no lidar depth within 4s`) — check `TOF_BEAM_POINT` alignment |
| GPS *connected, waiting for fix* | NEO-6M needs sky view — test outdoors with the small antenna connected; first cold fix can take minutes |
| GPS *no serial port* | serial console not disabled (see §2 raspi-config), or wrong port name in `config.py` |
| Dashboard slow / stuttery stream | lower `CAMERA_SIZE` to `(640, 480)` or `MJPEG_FPS` in `config.py` |
| Port 5000 already used | start with `--port 8000` |

---

## 8. Ideas for the next prototype stages

- Add `crack`, `patch` and `edge_damage` classes once the pothole model works
- Duplicate filtering: merge detections whose GPS coordinates fall within a
  few metres radius across journeys
- Historical road-condition reports per street segment from the SQLite data
- Exponential-mean ToF baseline to auto-compensate slow vehicle height drift

Stay safe while testing: prototype on the foam model or private ground first,
and never operate the dashboard while driving.
