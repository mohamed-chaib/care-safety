"""Fog MQTT service: receives image/sensor data, runs Keras models, returns prediction to Edge."""
import json
import os
import ssl
import threading
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from model_inference import load_models, infer_image_bytes
from decision import make_decision

BROKER = os.getenv("MQTT_HOST", "hc002f11.ala.eu-central-1.emqxsl.com")
PORT = int(os.getenv("MQTT_PORT", "8883"))
USERNAME = os.getenv("MQTT_USERNAME", "fog_team")
PASSWORD = os.getenv("MQTT_PASSWORD", "12345678")
CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "fog-serice-team01")

SENSOR_TOPIC = os.getenv("MQTT_SENSOR_TOPIC", "driver-safety/edge/sensors")
IMAGE_TOPIC = os.getenv("MQTT_IMAGE_TOPIC", "driver-safety/edge/camera/image")
EDGE_RESULT_TOPIC = os.getenv("MQTT_EDGE_RESULT_TOPIC", "driver-safety/fog/prediction")
ALERT_TOPIC = os.getenv("MQTT_ALERT_TOPIC", "driver-safety/fog/alert")

# Models are loaded at startup, not once per image.
MODELS = None
latest_sensors = {}
state_lock = threading.Lock()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def publish_json(client, topic, data):
    result = client.publish(topic, json.dumps(data, ensure_ascii=False), qos=1, retain=False)
    if result.rc != mqtt.MQTT_ERR_SUCCESS:
        print(f"Publish failed to {topic}, rc={result.rc}")
    return result


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print(f"Connected to EMQX {BROKER}:{PORT}")
        client.subscribe([(SENSOR_TOPIC, 1), (IMAGE_TOPIC, 1)])
        print("Subscribed:", SENSOR_TOPIC)
        print("Subscribed:", IMAGE_TOPIC)
        print("Fog ready for sensor data and image payloads.")
    else:
        print("MQTT connection failed, code:", reason_code)


def handle_image(client, image_payload):
    try:
        prediction = infer_image_bytes(image_payload, MODELS)
        with state_lock:
            sensors = dict(latest_sensors)
        decision = make_decision(prediction, sensors)
        result = {
            "timestamp": now_iso(),
            "device_id": sensors.get("device_id", "unknown_device"),
            "prediction": prediction,
            "decision": decision,
            "sensors": sensors,
        }
        # Return model results and final Fog decision to Edge via MQTT.
        publish_json(client, EDGE_RESULT_TOPIC, result)
        # Also publish the alert stream for Cloud/dashboard subscribers.
        publish_json(client, ALERT_TOPIC, result)
        print("\n--- IMAGE INFERENCE / FOG RESULT ---")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print("Published result to Edge topic:", EDGE_RESULT_TOPIC)
        print("Published alert to Cloud topic:", ALERT_TOPIC)
    except Exception as exc:
        error = {"timestamp": now_iso(), "error": str(exc), "source_topic": IMAGE_TOPIC}
        print("Image inference failed:", exc)
        publish_json(client, EDGE_RESULT_TOPIC, error)


def on_message(client, userdata, msg):
    global latest_sensors
    if msg.topic == SENSOR_TOPIC:
        try:
            data = json.loads(msg.payload.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Sensor payload must be a JSON object")
            with state_lock:
                latest_sensors = data
            print("Received sensor data:", data)
        except Exception as exc:
            print("Invalid sensor message:", exc)
    elif msg.topic == IMAGE_TOPIC:
        # Image MQTT payload should be raw JPEG or PNG bytes, not JSON/base64.
        print(f"Received image payload ({len(msg.payload)} bytes); running Keras inference...")
        handle_image(client, msg.payload)


def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    print("MQTT disconnected; reason:", reason_code)


def main():
    global MODELS
    model_dir = os.getenv("MODEL_DIR", os.path.dirname(os.path.abspath(__file__)))
    print("Loading trained .keras models from:", model_dir)
    MODELS = load_models(model_dir)
    print("All Keras models loaded. Starting Fog MQTT service...")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=CLIENT_ID)
    client.username_pw_set(USERNAME, PASSWORD)
    client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    client.connect(BROKER, PORT, keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    main()
