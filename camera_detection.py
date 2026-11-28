"""
================================================================================
camera_detection.py  —  Safety-First AI · ISET Sfax Hackathon 2026
================================================================================

GUIDE — READ BEFORE RUNNING
================================================================================

1. RECOMMENDED HUGGING FACE MODELS
------------------------------------

| Model HF identifier                              | Size  | Classes                                      | Speed   | Link                                                                  |
|--------------------------------------------------|-------|----------------------------------------------|---------|-----------------------------------------------------------------------|
| keremberke/yolov8m-hard-hat-detection            | ~52MB | hardhat, no-hardhat, person                  | Medium  | https://huggingface.co/keremberke/yolov8m-hard-hat-detection         |
| keremberke/yolov8n-hard-hat-detection            | ~6MB  | hardhat, no-hardhat, person                  | Fast    | https://huggingface.co/keremberke/yolov8n-hard-hat-detection         |
| Bingsu/adetailer-yolov8n-safety                  | ~6MB  | helmet, no-helmet, vest, no-vest, person     | Fast ✓  | https://huggingface.co/Bingsu/adetailer-yolov8n-safety               |
| sherbold/yolov8-construction-ppe                 | ~52MB | helmet, no-helmet, vest, no-vest, gloves...  | Medium  | https://huggingface.co/sherbold/yolov8-construction-ppe              |
| yolov8n.pt (ultralytics default)                 | ~6MB  | 80 COCO classes incl. "person"               | Fastest | ultralytics built-in (person detection only — no PPE)                |

RECOMMENDATION FOR HACKATHON:
  → Use "keremberke/yolov8n-hard-hat-detection" as primary model (fast + helmet).
  → Chain with a vest model if available, OR use the script's CHAIN_MODELS=True mode.
  → If no multi-class PPE model is found, the script falls back to person-only detection
    and uses the danger-zone logic alone, which is already impressive for a demo.

2. HOW TO CHOOSE THE RIGHT MODEL
----------------------------------
  a) Speed vs Accuracy:
     - YOLOv8n  (~6MB)  → ~80+ FPS on CPU. Use for live webcam on a laptop.
     - YOLOv8m  (~52MB) → ~20 FPS on CPU. Use only if you have a dedicated GPU.
     Rule: for a hackathon demo, ALWAYS prefer 'n' (nano) unless you have CUDA.

  b) Checking available classes:
     from ultralytics import YOLO
     model = YOLO("keremberke/yolov8n-hard-hat-detection")
     print(model.names)   # → {0: 'hardhat', 1: 'no-hardhat', 2: 'person', ...}

  c) Quick local test on a single image:
     from ultralytics import YOLO
     model = YOLO("keremberke/yolov8n-hard-hat-detection")
     results = model("test_image.jpg", conf=0.5)
     results[0].show()

3. PERFORMANCE TIPS FOR HACKATHON
------------------------------------
  • conf=0.50 for PPE classes, conf=0.60 for 'person' → reduces false positives.
  • imgsz=640 (default) for speed; use 960 only if GPU available.
  • SKIP_FRAMES=2 → analyze every 2nd frame, display all → smooth video + half CPU.
  • CHAIN_MODELS=True → run two YOLOv8n models (one helmet, one vest) only if no
    single multi-class model covers both. Each nano model ~6MB, combined still faster
    than one medium model.
  • Calibrate the danger zone: run the script, look at the webcam feed, then edit
    DANGER_ZONE_POLYGON below until the polygon matches the crane area on screen.
    Coordinates are (x, y) in pixels at resolution 640×480. Scale if you use a
    different resolution.

4. STREAMLIT DASHBOARD INTEGRATION
-------------------------------------
  The dashboard (app.py) integrates this script as follows:

    import json, time
    from pathlib import Path

    # In the Streamlit refresh loop (every 0.5s via st.rerun()):
    alerts_path = Path("camera_alerts.json")
    if alerts_path.exists():
        alerts = json.loads(alerts_path.read_text())
        st.dataframe(pd.DataFrame(alerts))   # show alert table

    # For the live frame, this script saves the latest annotated frame:
    frame_path = Path("data/latest_frame.jpg")
    if frame_path.exists():
        st.image(str(frame_path), caption="Flux caméra en direct", use_column_width=True)

  Run camera_detection.py in a background terminal BEFORE launching Streamlit.
  The two processes communicate only via files (no sockets needed).

================================================================================
END OF GUIDE — SCRIPT STARTS BELOW
================================================================================
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np

# ──────────────────────────────────────────────────────────────────────────────
# PYTORCH 2.6 COMPATIBILITY PATCH
# PyTorch 2.6 changed torch.load() to weights_only=True by default, which
# blocks loading YOLOv8 checkpoints. This patch allowlists the required class.
# ──────────────────────────────────────────────────────────────────────────────
import torch
import torch.serialization
try:
    from ultralytics.nn.tasks import DetectionModel
    torch.serialization.add_safe_globals([DetectionModel])
except Exception:
    pass  # ultralytics not installed yet — error will surface at model load time
# ──────────────────────────────────────────────────────────────────────────────

# ──────────────────────────────────────────────────────────────────────────────
# CONFIGURATION  ← Edit these variables to adapt to your setup
# ──────────────────────────────────────────────────────────────────────────────

# Hugging Face model identifier OR local path to a .pt file.
MODEL_DIR = Path("models")
MODEL_ID: str = str(MODEL_DIR / "yolov8n.pt") if (MODEL_DIR / "yolov8n.pt").exists() else "yolov8n.pt"

# Set to True to load a SECOND model for fall detection.
# The second model runs only on person ROIs detected by the primary model.
CHAIN_MODELS: bool = True
MODEL_ID_VEST: str = str(MODEL_DIR / "yolov8n-pose.pt") if (MODEL_DIR / "yolov8n-pose.pt").exists() else "yolov8n-pose.pt"  # fall detection model

# Webcam index (0 = built-in, 1 = external). Or set to a video file path string.
# Example: VIDEO_SOURCE = "site_video.mp4"
VIDEO_SOURCE: int | str = 0

# Detection confidence threshold. Lower → more detections, more false positives.
CONF_PERSON: float = 0.60   # threshold for 'person' class
CONF_PPE:    float = 0.50   # threshold for helmet/vest classes

# Image size for inference (pixels). 640 is fastest. Use 960 for small objects.
IMGSZ: int = 640

# Skip every N-th frame for inference (still displayed at full rate).
# 1 = analyze every frame; 2 = every other frame (recommended for CPU).
SKIP_FRAMES: int = 2

# Output paths
DATA_DIR:         Path = Path("data")
ALERTS_JSON:      Path = DATA_DIR / "camera_alerts.json"
LATEST_FRAME:     Path = DATA_DIR / "latest_frame.jpg"
SCREENSHOTS_DIR:  Path = DATA_DIR / "screenshots"

# Danger zone polygon — list of (x, y) points in pixel coordinates.
# These coordinates assume a 640×480 display window.
# HOW TO CALIBRATE: Run the script, look at the webcam output, and edit the
# points below until the cyan polygon covers the actual crane danger area.
# Tip: print a screenshot, draw the zone on paper, then read off pixel coords.
DANGER_ZONE_POLYGON: list[tuple[int, int]] = [
    (320, 150),   # top-left of crane base
    (500, 150),   # top-right
    (520, 400),   # bottom-right
    (300, 400),   # bottom-left
]

# Set to True to let the user draw the danger zone with mouse clicks at startup.
# Press Enter/Space when done clicking to confirm the polygon.
INTERACTIVE_ZONE: bool = False

# ──────────────────────────────────────────────────────────────────────────────
# CLASS MAPPING
# ──────────────────────────────────────────────────────────────────────────────
# Maps semantic alert categories to a list of substrings that may appear in any
# model's class names (case-insensitive). The script checks model.names against
# these substrings so it works with ANY PPE detection model without code changes.
#
# Structure:
#   "ALERT_TYPE": {
#       "substrings": [...],   # substrings to match against class names
#       "level":    "critical" | "high" | "safe",
#       "color_bgr": (B, G, R),
#       "message_fr": "...",   # French message for dashboard
#   }
#
# If a detected class name contains ANY of the listed substrings → that mapping
# wins. Longer / more specific substrings should come first to avoid shadowing.

CLASS_MAPPING: dict[str, dict[str, Any]] = {
    "NO_HELMET": {
        "substrings": ["no-hardhat", "no_hardhat", "no-helmet", "no_helmet",
                       "without helmet", "sans casque", "without-helmet"],
        "level":     "critical",
        "color_bgr": (0, 0, 255),      # Red
        "message_fr": "⛑ Travailleur sans casque de sécurité — CRITIQUE",
    },
    "NO_VEST": {
        "substrings": ["no-vest", "no_vest", "no-safety-vest", "without vest",
                       "sans gilet", "no-jacket", "no_jacket"],
        "level":     "high",
        "color_bgr": (0, 128, 255),    # Orange
        "message_fr": "🦺 Travailleur sans gilet de sécurité — ÉLEVÉ",
    },
    "FALLEN": {
        "substrings": ["fall", "fallen", "lying", "down", "passed_out"],
        "level":     "critical",
        "color_bgr": (0, 0, 255),      # Red
        "message_fr": "🚨 Travailleur au sol – CHUTE DÉTECTÉE",
    },
    "HELMET": {
        "substrings": ["hardhat", "hard-hat", "hard_hat", "helmet", "casque"],
        "level":     "safe",
        "color_bgr": (0, 200, 0),      # Green
        "message_fr": "✅ Casque détecté — OK",
    },
    "VEST": {
        "substrings": ["safety-vest", "safety_vest", "vest", "gilet", "jacket"],
        "level":     "safe",
        "color_bgr": (0, 200, 0),      # Green
        "message_fr": "✅ Gilet détecté — OK",
    },
    "PERSON": {
        "substrings": ["person", "worker", "human", "people", "ouvrier"],
        "level":     "info",
        "color_bgr": (200, 200, 0),    # Cyan-ish
        "message_fr": "👷 Personne détectée",
    },
}

# Alert level colors (used for the label background rectangle)
LEVEL_COLORS: dict[str, tuple[int, int, int]] = {
    "critical": (0, 0, 255),
    "high":     (0, 128, 255),
    "safe":     (0, 200, 0),
    "info":     (200, 200, 0),
}

# ──────────────────────────────────────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────────────────────────────────────

def resolve_class(class_name: str) -> str | None:
    """
    Given a raw class name from model.names, return the alert-type key from
    CLASS_MAPPING whose substrings match, or None if no match is found.
    The check is case-insensitive substring search.
    """
    lower = class_name.lower()
    for alert_type, cfg in CLASS_MAPPING.items():
        for sub in cfg["substrings"]:
            if sub in lower:
                return alert_type
    return None


def build_class_index(model_names: dict[int, str]) -> dict[int, str]:
    """
    Pre-compute a mapping from model class index → alert type.
    Called once after the model is loaded. Logs the resolved mapping so the
    team can verify it in the terminal.
    """
    mapping: dict[int, str] = {}
    print("\n[camera] Class index resolved from model.names:")
    for idx, name in model_names.items():
        alert_type = resolve_class(name)
        mapping[idx] = alert_type  # may be None for unrecognised classes
        status = alert_type if alert_type else "— ignored"
        print(f"  [{idx:2d}] '{name}' → {status}")
    print()
    return mapping


def point_in_polygon(px: int, py: int, polygon: list[tuple[int, int]]) -> bool:
    """Ray-casting algorithm to test if (px, py) is inside a polygon."""
    n = len(polygon)
    inside = False
    x, y = float(px), float(py)
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def draw_danger_zone(frame: np.ndarray,
                     polygon: list[tuple[int, int]],
                     triggered: bool) -> np.ndarray:
    """Draws the danger zone polygon on the frame (semi-transparent overlay)."""
    overlay = frame.copy()
    pts = np.array(polygon, dtype=np.int32).reshape((-1, 1, 2))
    color = (0, 0, 180) if triggered else (0, 200, 200)
    cv2.fillPoly(overlay, [pts], color)
    cv2.addWeighted(overlay, 0.25, frame, 0.75, 0, frame)
    cv2.polylines(frame, [pts], isClosed=True, color=color, thickness=2)
    label = "ZONE DANGER" if triggered else "Zone surveillance"
    cv2.putText(frame, label, (polygon[0][0], polygon[0][1] - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
    return frame


def draw_box(frame: np.ndarray,
             x1: int, y1: int, x2: int, y2: int,
             label: str, color: tuple[int, int, int],
             conf: float) -> None:
    """Draws a bounding box + label + confidence on the frame (in place)."""
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    text = f"{label} {conf:.0%}"
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    # Label background
    cv2.rectangle(frame, (x1, y1 - th - 6), (x1 + tw + 4, y1), color, -1)
    cv2.putText(frame, text, (x1 + 2, y1 - 4),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)


def draw_alert_overlay(frame: np.ndarray, alerts: list[dict]) -> None:
    """
    Draws a small alert summary panel in the top-left corner of the frame.
    Shows at most 5 alerts to avoid cluttering the image.
    """
    if not alerts:
        return
    y0 = 10
    for i, alert in enumerate(alerts[:5]):
        color = LEVEL_COLORS.get(alert.get("level", "info"), (200, 200, 200))
        msg   = alert.get("message_fr", alert.get("type", ""))
        cv2.putText(frame, msg, (10, y0 + i * 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)


def save_screenshot(frame: np.ndarray) -> str:
    """Saves the current frame as a timestamped screenshot. Returns file path."""
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = SCREENSHOTS_DIR / f"alert_{ts}.jpg"
    cv2.imwrite(str(path), frame)
    return str(path)


def write_alerts_json(alerts: list[dict]) -> None:
    """Atomically overwrites camera_alerts.json with the current alert list."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    content = json.dumps(alerts, indent=2, ensure_ascii=False)
    tmp = ALERTS_JSON.with_suffix(".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(ALERTS_JSON)

    sub_data = Path("safety-first-ai/data")
    if sub_data.exists():
        try:
            sub_tmp = (sub_data / "camera_alerts.tmp")
            sub_tmp.write_text(content, encoding="utf-8")
            sub_tmp.replace(sub_data / "camera_alerts.json")
        except Exception:
            pass


# ──────────────────────────────────────────────────────────────────────────────
# INTERACTIVE DANGER ZONE DRAWING
# ──────────────────────────────────────────────────────────────────────────────

_zone_points: list[tuple[int, int]] = []


def _mouse_callback(event: int, x: int, y: int, flags: int, param: Any) -> None:
    """OpenCV mouse callback — left click adds a polygon vertex."""
    if event == cv2.EVENT_LBUTTONDOWN:
        _zone_points.append((x, y))
        print(f"[zone] Point added: ({x}, {y})  — total: {len(_zone_points)}")


def capture_danger_zone_interactively(cap: cv2.VideoCapture) -> list[tuple[int, int]]:
    """
    Shows the webcam feed and lets the user click to define the danger zone.
    Press Enter or Space to confirm, Backspace to undo last point, Esc to abort.
    """
    global _zone_points
    _zone_points = []
    win = "Définir zone danger — Clic pour ajouter points, Entrée pour confirmer"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, _mouse_callback)

    print("\n[zone] INTERACTIVE MODE: Click to add polygon vertices.")
    print("       Press Enter/Space to confirm, Backspace to undo, Esc to cancel.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Draw current polygon in progress
        if len(_zone_points) >= 2:
            pts = np.array(_zone_points, dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(frame, [pts], isClosed=False, color=(0, 255, 255), thickness=2)
        for pt in _zone_points:
            cv2.circle(frame, pt, 5, (0, 0, 255), -1)

        cv2.putText(frame, f"Points: {len(_zone_points)}  —  Entrée=confirmer  Esc=annuler",
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
        cv2.imshow(win, frame)

        key = cv2.waitKey(30) & 0xFF
        if key in (13, 32) and len(_zone_points) >= 3:   # Enter or Space
            break
        if key == 8 and _zone_points:                     # Backspace — undo
            removed = _zone_points.pop()
            print(f"[zone] Removed point {removed}")
        if key == 27:                                     # Esc — cancel
            print("[zone] Cancelled — using hardcoded polygon.")
            cv2.destroyWindow(win)
            return DANGER_ZONE_POLYGON

    cv2.destroyWindow(win)
    print(f"[zone] Zone confirmed with {len(_zone_points)} points: {_zone_points}")
    return _zone_points


# ──────────────────────────────────────────────────────────────────────────────
# MAIN DETECTION LOOP
# ──────────────────────────────────────────────────────────────────────────────

def main() -> None:
    # -- Import here so the guide at the top of the file is readable without
    #    ultralytics installed (the import error will only appear at runtime).
    try:
        from ultralytics import YOLO
    except ImportError:
        raise SystemExit(
            "ERREUR : 'ultralytics' n'est pas installé.\n"
            "Installez-le avec :  pip install ultralytics"
        )

    # ── 1. Create output directories ─────────────────────────────────────────
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    # ── 2. Load model(s) ─────────────────────────────────────────────────────
    print(f"[camera] Loading primary model: {MODEL_ID}")
    model = YOLO(MODEL_ID)
    class_index = build_class_index(model.names)

    vest_model       = None
    vest_class_index = {}
    if CHAIN_MODELS:
        print(f"[camera] Loading secondary fall-detection model: {MODEL_ID_VEST}")
        vest_model       = YOLO(MODEL_ID_VEST)
        vest_class_index = build_class_index(vest_model.names)

    # ── 3. Open video capture ─────────────────────────────────────────────────
    print(f"[camera] Opening video source: {VIDEO_SOURCE}")
    cap = cv2.VideoCapture(VIDEO_SOURCE)
    if not cap.isOpened():
        raise SystemExit(
            f"ERREUR : Impossible d'ouvrir la source vidéo '{VIDEO_SOURCE}'.\n"
            "Vérifiez l'index de la webcam ou le chemin du fichier vidéo."
        )

    # ── 4. Calibrate danger zone ──────────────────────────────────────────────
    danger_zone = (
        capture_danger_zone_interactively(cap)
        if INTERACTIVE_ZONE
        else DANGER_ZONE_POLYGON
    )
    danger_zone_np = np.array(danger_zone, dtype=np.int32)

    # ── 5. Detection loop ────────────────────────────────────────────────────
    frame_count        = 0
    last_screenshot_ts = 0.0   # throttle screenshots to 1 per 3 seconds
    latest_alerts: list[dict] = []
    latest_annotated: np.ndarray | None = None

    WIN_NAME = "Safety-First AI — Camera Detection (Esc pour quitter)"
    cv2.namedWindow(WIN_NAME, cv2.WINDOW_NORMAL)

    print("[camera] Détection en cours… Appuyez sur Esc pour quitter.\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[camera] Fin du flux vidéo ou erreur de lecture.")
            break

        frame_count += 1
        current_alerts: list[dict] = []
        zone_triggered             = False
        run_inference              = (frame_count % SKIP_FRAMES == 0)

        if run_inference:
            display_frame = frame.copy()

            # ── 5a. Primary model inference ───────────────────────────────
            results = model.predict(
                source=frame,
                imgsz=IMGSZ,
                conf=min(CONF_PERSON, CONF_PPE),   # use the lower threshold
                verbose=False,
            )

            person_boxes: list[tuple[int, int, int, int]] = []  # for chained model

            for result in results:
                if result.boxes is None:
                    continue
                for box in result.boxes:
                    cls_id = int(box.cls[0])
                    conf   = float(box.conf[0])
                    alert_type = class_index.get(cls_id)

                    if alert_type is None:
                        continue   # class not mapped → skip silently

                    cfg    = CLASS_MAPPING[alert_type]
                    level  = cfg["level"]
                    color  = cfg["color_bgr"]
                    msg_fr = cfg["message_fr"]

                    x1, y1, x2, y2 = (int(v) for v in box.xyxy[0])

                    # Apply per-class confidence threshold
                    min_conf = CONF_PERSON if alert_type == "PERSON" else CONF_PPE
                    if conf < min_conf:
                        continue

                    # Center point for zone check
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2

                    # ── 5b. Danger zone check for persons ─────────────────
                    if alert_type == "PERSON":
                        person_boxes.append((x1, y1, x2, y2))
                        if point_in_polygon(cx, cy, danger_zone):
                            zone_triggered = True
                            zone_alert = {
                                "type":       "PERSON_DANGER_ZONE",
                                "level":      "critical",
                                "message_fr": "🚨 Personne dans la ZONE DANGER (grue) — CRITIQUE",
                                "bbox":       [x1, y1, x2, y2],
                                "confidence": round(conf, 3),
                                "timestamp":  datetime.now(timezone.utc).isoformat(),
                            }
                            current_alerts.append(zone_alert)
                            draw_box(display_frame, x1, y1, x2, y2,
                                     "ZONE DANGER", (0, 0, 255), conf)
                            continue   # don't draw the regular person box

                    # ── 5c. Draw bounding box for PPE alerts ──────────────
                    if level in ("critical", "high"):
                        current_alerts.append({
                            "type":       alert_type,
                            "level":      level,
                            "message_fr": msg_fr,
                            "bbox":       [x1, y1, x2, y2],
                            "confidence": round(conf, 3),
                            "timestamp":  datetime.now(timezone.utc).isoformat(),
                        })

                    short_label = alert_type.replace("_", " ")
                    draw_box(display_frame, x1, y1, x2, y2, short_label, color, conf)

            # ── 5d. Chained fall-detection model on person ROIs (optional) ──
            if CHAIN_MODELS and vest_model is not None and person_boxes:
                for (px1, py1, px2, py2) in person_boxes:
                    # Crop the person region from the frame
                    roi = frame[max(0, py1):py2, max(0, px1):px2]
                    if roi.size == 0:
                        continue
                    fall_results = vest_model.predict(
                        source=roi, imgsz=IMGSZ, conf=CONF_PPE, verbose=False
                    )
                    for fr_ in fall_results:
                        if fr_.boxes is None:
                            continue
                        for vbox in fr_.boxes:
                            vcls   = int(vbox.cls[0])
                            vconf  = float(vbox.conf[0])
                            vtype  = vest_class_index.get(vcls)
                            if vtype != "FALLEN":
                                continue   # only raise alert for fallen workers
                            vcfg = CLASS_MAPPING["FALLEN"]
                            # Re-map ROI coords back to full frame
                            vx1, vy1, vx2, vy2 = (int(v) for v in vbox.xyxy[0])
                            fx1, fy1 = px1 + vx1, py1 + vy1
                            fx2, fy2 = px1 + vx2, py1 + vy2
                            draw_box(display_frame, fx1, fy1, fx2, fy2,
                                     "CHUTE DÉTECTÉE", vcfg["color_bgr"], vconf)
                            current_alerts.append({
                                "type":       "FALLEN",
                                "level":      "critical",
                                "message_fr": vcfg["message_fr"],
                                "bbox":       [fx1, fy1, fx2, fy2],
                                "confidence": round(vconf, 3),
                                "timestamp":  datetime.now(timezone.utc).isoformat(),
                            })

            # ── 5e. Draw danger zone overlay ──────────────────────────────
            draw_danger_zone(display_frame, danger_zone, zone_triggered)

            # ── 5f. Draw alert summary panel ──────────────────────────────
            draw_alert_overlay(display_frame, current_alerts)

            # Frame counter + FPS hint in bottom-right
            h, w = display_frame.shape[:2]
            cv2.putText(
                display_frame,
                f"Frame #{frame_count} | Safety-First AI",
                (10, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1,
            )

            # ── 5g. Save alerts JSON (atomic, every inference frame) ──────
            write_alerts_json(current_alerts)
            latest_alerts = current_alerts

            # ── 5h. Save latest annotated frame for dashboard ─────────────
            cv2.imwrite(str(LATEST_FRAME), display_frame)
            if Path("safety-first-ai/data").exists():
                cv2.imwrite(str(Path("safety-first-ai/data/latest_frame.jpg")), display_frame)
            latest_annotated = display_frame

            # ── 5i. Save screenshot on critical alerts (throttled) ────────
            has_critical = any(a["level"] == "critical" for a in current_alerts)
            now = time.time()
            if has_critical and (now - last_screenshot_ts) >= 3.0:
                path = save_screenshot(display_frame)
                last_screenshot_ts = now
                print(f"[camera] 📸 Screenshot saved: {path}")

            # ── 5j. Console log (only when alerts change) ─────────────────
            if current_alerts:
                ts = datetime.now().strftime("%H:%M:%S")
                for a in current_alerts:
                    lvl_tag = f"[{a['level'].upper()}]"
                    print(f"  {ts} {lvl_tag} {a['message_fr']}")

        else:
            # Non-inference frame: display last annotated frame (smooth video)
            display_frame = (
                latest_annotated
                if latest_annotated is not None
                else frame
            )

        # ── 6. Display ──────────────────────────────────────────────────────
        cv2.imshow(WIN_NAME, display_frame)

        key = cv2.waitKey(1) & 0xFF
        if key == 27:   # Esc
            print("\n[camera] Arrêt demandé par l'opérateur.")
            break

    # ── 7. Cleanup ───────────────────────────────────────────────────────────
    cap.release()
    cv2.destroyAllWindows()
    write_alerts_json([])   # clear alerts on exit
    print("[camera] Caméra libérée. Au revoir.")


if __name__ == "__main__":
    main()
