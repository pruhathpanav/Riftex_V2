#!/usr/bin/env python3
"""
Riftex_V2 — Road Irregularity Finding and Tracking Expert V2
============================================================
Main application entry point.

Starts:
  1. the NEO-6M GPS reader thread          (optional hardware)
  2. the VL53L0X ToF depth-sensor thread   (optional hardware)
  3. the AI Camera pipeline + pothole confirmation + photo capture
  4. the Flask live dashboard (web browser, port 5000 by default)

Run on the Raspberry Pi 5:
    python3 riftex_main.py

Demo without any hardware (laptop or Pi):
    python3 riftex_main.py --simulate

Dashboard:  http://<raspberry-pi-ip>:5000
"""

import argparse
import logging
import os
import socket
import sys

# Make sure the project root is importable regardless of where we run from
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
from riftex.camera import RiftexCamera, SimulatedCamera  # noqa: E402
from riftex.dashboard import create_app  # noqa: E402
from riftex.detector import PotholeConfirmator  # noqa: E402
from riftex.gps import GPSReader  # noqa: E402
from riftex.state import RiftexState  # noqa: E402
from riftex.storage import DetectionStore  # noqa: E402
from riftex.tof import ToFSensor  # noqa: E402

log = logging.getLogger("riftex.main")

BANNER = r"""
     _ _ _____ ____  ______ ____
    | (_|_   _/ ___||__  /|_ _/   Riftex_V2 v{version}
    | | | | |\___ \  / /  | |      Road Irregularity Finding
   |_| |_| |_|____) /_/  |___|     and Tracking Expert V2
"""


def get_args():
    p = argparse.ArgumentParser(
        prog="riftex_main.py",
        description="Riftex_V2 — AI pothole detection, depth estimation and "
                    "GPS tracking for Raspberry Pi 5.",
    )
    p.add_argument("--simulate", action="store_true",
                   help="run the full app without hardware (synthetic road "
                        "feed, simulated GPS and depth sensor)")
    p.add_argument("--model", default=None,
                   help="path to a .rpk model file (overrides config.MODEL_PATH)")
    p.add_argument("--labels", default=None,
                   help="path to a labels.txt file (overrides config.LABELS_PATH)")
    p.add_argument("--threshold", type=float, default=None,
                   help="detection confidence threshold (default: %(default)s)")
    p.add_argument("--host", default=None, help="dashboard bind host")
    p.add_argument("--port", type=int, default=None, help="dashboard port")
    p.add_argument("--no-gps", action="store_true", help="disable the GPS reader")
    p.add_argument("--no-tof", action="store_true",
                   help="disable the VL53L0X depth sensor")
    p.add_argument("--debug", action="store_true", help="verbose Flask errors")
    return p.parse_args()


def apply_overrides(args):
    if args.simulate:
        config.SIMULATE = True
    if args.model:
        config.MODEL_PATH = args.model
    if args.labels:
        config.LABELS_PATH = args.labels
    if args.threshold is not None:
        config.CONFIDENCE_THRESHOLD = args.threshold
    if args.host:
        config.WEB_HOST = args.host
    if args.port:
        config.WEB_PORT = args.port
    if args.no_gps:
        config.GPS_ENABLED = False
    if args.no_tof:
        config.TOF_ENABLED = False


def local_ip_hint():
    """Best-effort guess of the LAN address for the dashboard URL hint."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main():
    args = get_args()
    apply_overrides(args)

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    print(BANNER.format(version=config.VERSION))

    os.makedirs(config.PHOTOS_DIR, exist_ok=True)

    state = RiftexState(simulate=config.SIMULATE)
    store = DetectionStore()
    confirmator = PotholeConfirmator(
        confirm_frames=config.CONFIRM_FRAMES,
        max_miss_gap=config.MAX_MISS_GAP,
        cooldown_sec=config.EVENT_COOLDOWN_SEC,
    )
    state.detection["needed"] = config.CONFIRM_FRAMES

    # --- optional sensors (safe to be missing) --------------------------
    gps = GPSReader(state)
    if config.GPS_ENABLED:
        gps.start()
    else:
        state.gps["error"] = "disabled (--no-gps)"
        log.info("GPS reader disabled")

    tof = ToFSensor(state)
    if config.TOF_ENABLED:
        tof.start()
    else:
        state.tof["error"] = "disabled (--no-tof)"
        log.info("ToF sensor disabled")

    # --- camera + pothole capture ---------------------------------------
    camera_cls = SimulatedCamera if config.SIMULATE else RiftexCamera
    camera = camera_cls(state, store, confirmator)
    camera.start()

    # --- dashboard --------------------------------------------------------
    app = create_app(state, store, tof_worker=tof)
    ip = local_ip_hint()
    log.info("Dashboard: http://%s:%d  (also http://127.0.0.1:%d on the Pi)",
             ip, config.WEB_PORT, config.WEB_PORT)
    if config.SIMULATE:
        log.info("SIMULATION MODE — no real hardware is being used")

    try:
        app.run(host=config.WEB_HOST, port=config.WEB_PORT,
                threaded=True, debug=args.debug, use_reloader=False)
    except KeyboardInterrupt:
        log.info("Stopped by user (Ctrl+C)")
    finally:
        log.info("Shutting down Riftex_V2 ...")
        camera.stop()
        if config.GPS_ENABLED:
            gps.stop()
        if config.TOF_ENABLED:
            tof.stop()
        store.close()
        log.info("Goodbye.")


if __name__ == "__main__":
    main()
