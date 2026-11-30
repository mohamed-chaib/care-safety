"""Camera-source-independent inference for the three driver's safety .keras models.

Accepts decoded OpenCV frames, JPEG/PNG bytes, or image file paths. No webcam code here.
"""
from pathlib import Path
from typing import Any, Dict, Union

import cv2
import numpy as np
import tensorflow as tf

IMG_SIZE = (160, 160)
BASE_DIR = Path(__file__).resolve().parent

TASKS = {
    "driver_state": {
        "model_file": "driver_state_best.keras",
        "classes": ("ACTIVE", "FATIGUE"),
        "threshold": 0.6,
    },
    "eye_state": {
        "model_file": "eye_state_best.keras",
        "classes": ("OPEN", "CLOSED"),
        "threshold": 0.5,
    },
    "mouth_state": {
        "model_file": "mouth_state_best.keras",
        "classes": ("NO YAWN", "YAWN"),
        "threshold": 0.5,
    },
}


def load_models(model_dir: Union[str, Path] = BASE_DIR) -> Dict[str, Any]:
    """Load the three Keras models once. model_dir may point to another folder."""
    model_dir = Path(model_dir)
    loaded = {}
    for task, config in TASKS.items():
        path = model_dir / config["model_file"]
        if not path.is_file():
            raise FileNotFoundError(f"Model file not found: {path}")
        loaded[task] = tf.keras.models.load_model(path)
        print(f"Loaded {task} model: {path.name}")
    return loaded


def _prepare_image(image: np.ndarray) -> np.ndarray:
    if image is None or image.size == 0:
        raise ValueError("Image is empty")
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    resized = cv2.resize(rgb, IMG_SIZE)
    # Keep preprocessing consistent with the supplied main.py (no normalization).
    return np.expand_dims(resized.astype(np.float32), axis=0)


def _positive_score(model: Any, batch: np.ndarray) -> float:
    return float(model.predict(batch, verbose=0)[0, 0])


def _classify(score: float, classes: tuple, threshold: float) -> Dict[str, Any]:
    positive = score >= threshold
    label = classes[1] if positive else classes[0]
    confidence = score if positive else 1.0 - score
    return {"label": label, "confidence": round(float(confidence), 4), "positive_score": round(float(score), 4)}


def _find_eye_crops(frame: np.ndarray):
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    face_detector = cv2.CascadeClassifier(cascade_path)
    if face_detector.empty():
        raise RuntimeError("Could not load OpenCV frontal-face cascade")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80))
    if len(faces) == 0:
        return []
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    eye_size = max(1, int(round(w * 0.30)))
    eye_center_y = y + int(round(h * 0.40))
    crops = []
    for eye_center_x in (x + int(round(w * 0.32)), x + int(round(w * 0.68))):
        left = max(x, eye_center_x - eye_size // 2)
        top = max(y, eye_center_y - eye_size // 2)
        right = min(x + w, left + eye_size)
        bottom = min(y + h, top + eye_size)
        if right > left and bottom > top:
            crops.append(frame[top:bottom, left:right])
    return crops


def infer_frame(frame: np.ndarray, models: Dict[str, Any]) -> Dict[str, Any]:
    """Run inference on one BGR frame; returns JSON-ready task results."""
    batch = _prepare_image(frame)
    output: Dict[str, Any] = {}

    for task in ("driver_state", "mouth_state"):
        config = TASKS[task]
        output[task] = _classify(
            _positive_score(models[task], batch), config["classes"], config["threshold"]
        )

    eye_crops = _find_eye_crops(frame)
    if eye_crops:
        scores = [_positive_score(models["eye_state"], _prepare_image(crop)) for crop in eye_crops]
        config = TASKS["eye_state"]
        output["eye_state"] = _classify(float(np.mean(scores)), config["classes"], config["threshold"])
        output["eye_state"]["face_found"] = True
    else:
        output["eye_state"] = {"label": "FACE NOT FOUND", "confidence": None, "face_found": False}

    # Compact fields used by Fog decision policy; detailed confidence data remains too.
    output["driver_state_label"] = output["driver_state"]["label"]
    output["eye_state_label"] = output["eye_state"]["label"]
    output["mouth_state_label"] = output["mouth_state"]["label"]
    output["danger"] = (
        output["driver_state_label"] == "FATIGUE"
        or output["eye_state_label"] == "CLOSED"
        or output["mouth_state_label"] == "YAWN"
    )
    output["model_source"] = "fog_keras_models"
    return output


def infer_image_bytes(image_bytes: bytes, models: Dict[str, Any]) -> Dict[str, Any]:
    """Decode JPEG/PNG bytes (e.g. MQTT payload) and infer without webcam dependency."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Could not decode image payload (expected JPEG/PNG bytes)")
    return infer_frame(frame, models)


def infer_image_path(image_path: Union[str, Path], models: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience for testing with a file image; camera source is not required."""
    frame = cv2.imread(str(image_path))
    if frame is None:
        raise ValueError(f"Could not read image file: {image_path}")
    return infer_frame(frame, models)
