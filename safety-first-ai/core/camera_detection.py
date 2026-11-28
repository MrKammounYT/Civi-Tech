"""
PPE violation detection with real webcam capture.
- capture_frame()  : grabs one frame from the PC camera (cv2).
- analyze_frame()  : runs mock detection + draws annotations on the frame.
                     Swap the mock block for real YOLOv8 inference when ready.
- get_latest_violations() : legacy mock fallback (no camera required).
"""
import random
from datetime import datetime

VIOLATION_TYPES = ["SANS_CASQUE", "SANS_GILET", "ZONE_CRANE", "SURPOPULATION"]

RISK_MAP = {
    "SANS_CASQUE":   "Critique",
    "SANS_GILET":    "Élevé",
    "ZONE_CRANE":    "Critique",
    "SURPOPULATION": "Élevé",
}

VIOLATION_LABELS = {
    "SANS_CASQUE":   "Sans casque",
    "SANS_GILET":    "Sans gilet réfléchissant",
    "ZONE_CRANE":    "Zone grue franchie",
    "SURPOPULATION": "Surpopulation zone",
}

# BGR colours for annotations
_COLORS = {
    "Critique": (62,  75, 226),
    "Élevé":    (30, 144, 230),
    "Elev":     (30, 144, 230),
    "lev":      (30, 144, 230),
    "Moyen":    (39, 159, 239),
    "Faible":   (75, 158,  29),
}


def capture_frame():
    """
    Open the default webcam, grab one frame, release.
    Returns a BGR numpy array, or None if the camera is unavailable.
    """
    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return None
        ret, frame = cap.read()
        cap.release()
        return frame if ret else None
    except Exception:
        return None


def analyze_frame(frame, zone_id=None):
    """
    Detect PPE violations on a BGR frame.
    Returns (rgb_annotated_frame, violations_list).

    ---- To enable real YOLOv8 ----
    Uncomment the block below and place your model at models/ppe_yolov8.pt:

        from ultralytics import YOLO
        model = YOLO("models/ppe_yolov8.pt")
        results = model(frame)[0]
        violations = []
        for box in results.boxes:
            cls_name = model.names[int(box.cls)]
            if cls_name in RISK_MAP:
                x1,y1,x2,y2 = map(int, box.xyxy[0])
                v = {"violation_type": cls_name, "risk_level": RISK_MAP[cls_name],
                     "screenshot_path": None, "timestamp": datetime.now().isoformat(),
                     "zone_id": zone_id}
                violations.append(v)
                color = _COLORS.get(v["risk_level"], (200,200,200))
                cv2.rectangle(frame, (x1,y1), (x2,y2), color, 2)
                cv2.putText(frame, VIOLATION_LABELS.get(cls_name, cls_name),
                            (x1, y1-8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return rgb, violations
    --------------------------------
    """
    import cv2
    annotated = frame.copy()
    violations = []

    # Mock: 12 % chance of a violation per frame
    if random.random() < 0.12:
        v_type = random.choice(VIOLATION_TYPES)
        violations.append({
            "violation_type":  v_type,
            "risk_level":      RISK_MAP[v_type],
            "screenshot_path": None,
            "timestamp":       datetime.now().isoformat(),
            "zone_id":         zone_id,
        })

    # Draw a mock bounding box when a violation is present
    if violations:
        v = violations[0]
        label = VIOLATION_LABELS.get(v["violation_type"], v["violation_type"])
        color = _COLORS.get(v["risk_level"], (200, 200, 200))
        h, w = annotated.shape[:2]
        x1, y1 = int(w * 0.22), int(h * 0.18)
        x2, y2 = int(w * 0.78), int(h * 0.82)
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        cv2.putText(annotated, label, (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)

    # Overlay zone watermark
    h, w = annotated.shape[:2]
    cv2.putText(annotated, f"Zone ID {zone_id}" if zone_id else "Camera",
                (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1)

    rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
    return rgb, violations


def get_latest_violations(zone_id=None):
    """Legacy mock fallback — used when no webcam is available."""
    if random.random() > 0.12:
        return []
    v_type = random.choice(VIOLATION_TYPES)
    return [{
        "violation_type":  v_type,
        "risk_level":      RISK_MAP[v_type],
        "screenshot_path": None,
        "timestamp":       datetime.now().isoformat(),
        "zone_id":         zone_id,
    }]
