# ── PATCH PyTorch 2.6 compatibility ──────────────────────────────────────────
import torch
import torch.serialization
from ultralytics.nn.tasks import DetectionModel

torch.serialization.add_safe_globals([DetectionModel])
# ─────────────────────────────────────────────────────────────────────────────

from ultralyticsplus import YOLO, render_result

# load model
model = YOLO('keremberke/yolov8n-hard-hat-detection')

# set model parameters
model.overrides['conf'] = 0.25
model.overrides['iou'] = 0.45
model.overrides['agnostic_nms'] = False
model.overrides['max_det'] = 1000

# test sur webcam (index 0)
image = 0  # webcam
results = model.predict(image, show=True, stream=True)
for result in results:
    print(result.boxes)


from ultralytics import YOLO
model = YOLO('keremberke/yolov8n-hard-hat-detection')
model.predict(source=0, show=True)  # 0 = webcam intégrée