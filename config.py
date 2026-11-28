"""
Riftex_V2 — Road Irregularity Finding and Tracking Expert V2
============================================================
Central configuration file. Every tunable value of the project lives here so
that the behaviour of the system can be adjusted without touching the code.

This is a personal prototype project. All paths are resolved relative to the
project directory, so the project folder can be copied anywhere on the Pi.
"""

import os

# Base directory = folder that contains this file (project root)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------
APP_NAME = "Riftex_V2"
APP_FULL_NAME = "Road Irregularity Finding and Tracking Expert V2"
VERSION = "2.4.0"

# ---------------------------------------------------------------------------
# Camera / AI model (Raspberry Pi AI Camera — Sony IMX500)
# ---------------------------------------------------------------------------
# MODEL_PATH: full path to a .rpk network file.
#   * Leave "" to auto-detect: the app first looks in <project>/models/
#     (prefers any file with "pothole" in the name), then in
#     /usr/share/imx500-models/ (prefers yolo11n, then yolov8n).
#   * The stock yolo11n model is only a PIPELINE TEST model — it detects COCO
#     objects, not potholes. Replace it with your custom pothole .rpk once the
#     model is trained and converted (see README "Custom pothole model").
MODEL_PATH = ""

# LABELS_PATH: optional text file with one class name per line, used to
# override the labels embedded in the .rpk. A custom pothole model should have
# a labels file whose line is:  pothole
LABELS_PATH = ""

# POSTPROCESS: "" for YOLOv8n / YOLO11n .rpk models (post-processing is baked
# into the model package). Set to "nanodet" only for nanodet-style models.
POSTPROCESS = ""

CONFIDENCE_THRESHOLD = 0.55     # minimum score to accept a detection
IOU_THRESHOLD = 0.65            # non-maximum suppression IoU (nanodet path)
MAX_DETECTIONS = 10             # maximum detections per frame

# Size of the ISP preview stream (what you see on the dashboard and what gets
# saved as the pothole photo). The neural network itself runs at its own
# input resolution inside the IMX500 sensor.
CAMERA_SIZE = (1280, 720)
CAMERA_FORMAT = "RGB888"
BUFFER_COUNT = 12

INFERENCE_RATE_FALLBACK = 30    # used if the model package has no rate set

# Which detected classes count as "pothole" for the confirmation logic.
# Names are matched case-insensitively against the model labels.
POTHOLE_CLASS_NAMES = ("pothole",)
# Optional: hard category indices that should always be treated as pothole
# (useful if the custom model's labels are not embedded in the .rpk).
POTHOLE_CATEGORY_INDICES = ()

# ---------------------------------------------------------------------------
# Pothole confirmation & photo capture
# ---------------------------------------------------------------------------
# A pothole event (photo + database record) is created only after the pothole
# has been seen in CONFIRM_FRAMES consecutive analysed frames (with up to
# MAX_MISS_GAP missed frames tolerated in between). CONFIRM_FRAMES = 1 means
# a pothole is accepted on the FIRST frame it appears (photo taken right
# away — use only if the model is accurate enough). After an event, a
# cooldown prevents the same pothole from being photographed again every
# frame.
CONFIRM_FRAMES = 1
MAX_MISS_GAP = 2
EVENT_COOLDOWN_SEC = 8.0

# Photos: the annotated image (bounding box + label + confidence burned in)
# is always saved. The clean, un-annotated frame can optionally be saved too.
SAVE_RAW_IMAGE = True
JPEG_QUALITY = 92

# ---------------------------------------------------------------------------
# Data storage (SQLite)
# ---------------------------------------------------------------------------
DATA_DIR = os.path.join(BASE_DIR, "data")
PHOTOS_DIR = os.path.join(DATA_DIR, "photos")
DB_PATH = os.path.join(DATA_DIR, "riftex_v2.db")

# ---------------------------------------------------------------------------
# VL53L0X laser Time-of-Flight depth sensor (I2C)
# ---------------------------------------------------------------------------
# There is NO permanent road baseline: the distance from the sensor to the
# road surface depends on the mounting height and the surface, so it is
# MEASURED automatically on every start. Keep the rig on the flat/normal
# road during startup — the sensor samples it for TOF_CALIB_SEC and the
# median becomes the live baseline. Depth estimate = filtered distance
# minus that baseline (beam over a depression -> distance grows).
TOF_ENABLED = True
TOF_I2C_ADDRESS = 0x29          # default VL53L0X address

TOF_AUTO_CALIBRATE = True       # measure the baseline on every start
TOF_CALIB_SEC = 2.5             # seconds spent sampling the flat road
TOF_CALIB_SAMPLES = 16          # readings collected during calibration
TOF_CALIB_MAX_SPREAD_MM = 12.0  # max-min spread accepted as "stable flat road"
TOF_CALIB_RETRIES = 2           # re-measure attempts before falling back
TOF_BASELINE_FALLBACK_MM = 100.0  # used ONLY if calibration fails (or sim)

TOF_MEDIAN_WINDOW = 5           # median filter length for stable readings
TOF_POLL_INTERVAL = 0.15        # seconds between sensor reads
TOF_RECONNECT_SEC = 5.0         # retry interval while sensor is missing

# --- lidar-gated event recording -----------------------------------------
# A confirmed pothole is PHOTOGRAPHED IMMEDIATELY (it is in the camera's
# view at that moment). The database record is completed only after the
# sensor actually reads that depression (depth_mm >= DEPTH_MIN_MM with a
# fresh reading) — the measured depth is added to the stored record. If no
# depth arrives within TOF_WAIT_SEC the record is saved anyway, clearly
# marked as "no lidar depth".
TOF_WAIT_SEC = 7.0              # max seconds to wait for the depth reading
TOF_FRESH_SEC = 1.0             # a depth reading older than this is ignored

# TOF_BEAM_POINT: (x, y) position of the ToF beam spot in camera preview
# coordinates (width 1280, height 720). "Nearest pothole" = smallest distance
# from the detection box bottom-centre to this point. None = bottom-centre
# of the frame, i.e. the part of the road closest to the vehicle/rig.
TOF_BEAM_POINT = None           # e.g. (640, 620) if the beam is visible off-centre

# A depth below DEPTH_MIN_MM is treated as measurement noise, not a real
# depression. SEVERITY_STEPS maps depth (mm) to severity classes: the first
# threshold met (checked top-down) wins; anything below is "Shallow".
DEPTH_MIN_MM = 10.0
SEVERITY_STEPS = (
    (60.0, "Severe"),
    (25.0, "Moderate"),
)

# ---------------------------------------------------------------------------
# NEO-6M GPS module (UART)
# ---------------------------------------------------------------------------
GPS_ENABLED = True
# Pi 5: the GPIO header UART (GPIO14 TXD -> pin 8, GPIO15 RXD -> pin 10) is
# /dev/ttyAMA0 when the serial console is disabled in raspi-config.
GPS_SERIAL_PORT = "/dev/ttyAMA0"
GPS_BAUDRATE = 9600             # NEO-6M default baud rate
GPS_PORT_CANDIDATES = (
    "/dev/ttyAMA0",
    "/dev/serial0",
    "/dev/ttyAMA1",
    "/dev/ttyUSB0",
    "/dev/ttyACM0",
)
GPS_FIX_MAX_AGE_SEC = 30.0      # a fix older than this is shown as "stale"

# ---------------------------------------------------------------------------
# Web dashboard
# ---------------------------------------------------------------------------
WEB_HOST = "0.0.0.0"            # reachable from other devices on the network
WEB_PORT = 5000
MJPEG_FPS = 12                  # dashboard video stream frame rate cap
EVENTS_PAGE_LIMIT = 30          # rows shown in the dashboard pothole log

# ---------------------------------------------------------------------------
# Simulation mode (--simulate) — full app demo WITHOUT any hardware:
# synthetic road frames, fake pothole detections, fake GPS and fake ToF.
# Every simulated value is clearly flagged on the dashboard.
# ---------------------------------------------------------------------------
SIMULATE = False
SIM_CAMERA_FPS = 10
SIM_EVENT_EVERY_SEC = 6.0       # a fake pothole passes roughly this often
SIM_BASE_LAT = 12.9716          # demo coordinates (Bengaluru) — clearly
SIM_BASE_LON = 77.5946          # flagged as SIMULATED on the dashboard

# Shared sim geometry (used by BOTH the simulated camera and the simulated
# ToF so that the lidar dip lines up with the pothole crossing the beam):
SIM_VIS_START = 0.6             # cycle phase [s] when the pothole enters view
SIM_VIS_FRAC = 0.45             # fraction of the cycle it stays visible
SIM_BEAM_DRIFT = 0.51           # fraction of the visible pass at which the
                                #   pothole is centred under the ToF beam
