"""Fog decision policy combining Keras camera predictions and vehicle sensors."""
from typing import Any, Dict, Optional


def make_decision(prediction: Optional[Dict[str, Any]], sensors: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    prediction = prediction or {}
    sensors = sensors or {}
    reasons = []

    driver_state = str(prediction.get("driver_state_label", prediction.get("driver_state", ""))).upper()
    eye_state = str(prediction.get("eye_state_label", prediction.get("eye_state", ""))).upper()
    mouth_state = str(prediction.get("mouth_state_label", prediction.get("mouth_state", ""))).upper()
    danger = prediction.get("danger") is True

    if danger or driver_state in {"FATIGUE", "DROWSY", "DROWSINESS", "SLEEPY"}:
        reasons.append("Fatigue/drowsiness detected by AI models")
    if eye_state in {"CLOSED", "CLOSE", "EYES CLOSED"}:
        reasons.append("Eyes detected closed")
    if mouth_state in {"YAWN", "YAWNING"}:
        reasons.append("Yawning detected")

    def num(key):
        try:
            value = sensors.get(key)
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    speed, light, fog, roughness = (num(k) for k in ("speed", "light", "fog", "road_roughness"))
    warnings, criticals = [], []
    if speed is not None:
        if speed > 120: criticals.append(f"Very high speed ({speed:.1f} km/h)")
        elif speed > 100: warnings.append(f"High speed ({speed:.1f} km/h)")
    if fog is not None:
        if fog > 85: criticals.append(f"Very dense fog ({fog:.1f}/100)")
        elif fog > 70: warnings.append(f"Dense fog ({fog:.1f}/100)")
    if roughness is not None:
        if roughness > 85: criticals.append(f"Severely rough road ({roughness:.1f}/100)")
        elif roughness > 65: warnings.append(f"Rough road ({roughness:.1f}/100)")
    if light is not None and speed is not None:
        if light < 10 and speed > 80: criticals.append("Very low light while driving fast")
        elif light < 15 and speed > 60: warnings.append("Low light while driving")

    if reasons:
        level, message = "CRITICAL", "Drowsiness detected. Stop safely as soon as possible."
        reasons.extend(criticals + warnings)
    elif criticals:
        level, message = "CRITICAL", "Critical road/environment conditions. Reduce speed and stop safely if needed."
        reasons = criticals + warnings
    elif warnings:
        level, message = "WARNING", "Risky driving/environment conditions. Reduce speed and drive cautiously."
        reasons = warnings
    else:
        level, message = "NORMAL", "No danger detected from available inputs."

    return {"alert": level != "NORMAL", "alert_level": level, "message": message, "reasons": reasons}
