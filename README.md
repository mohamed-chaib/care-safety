# Fog service with real Keras models (camera-source-independent)

This Fog application does **not** open a webcam. The inference module accepts images from any source as:
- OpenCV BGR frame (`infer_frame`)
- raw JPEG/PNG bytes (`infer_image_bytes`) — used by the MQTT service
- image file path (`infer_image_path`) — useful for local testing

## Model files
Place the three trained model files in this folder (or set `MODEL_DIR`):
- `driver_state_best.keras`
- `eye_state_best.keras`
- `mouth_state_best.keras`

Models load once at Fog startup.


## MQTT topics

| Flow | Topic | Payload |
|---|---|---|
| Edge → Fog | `driver-safety/edge/sensors` | JSON sensor values |
| Camera source → Fog | `driver-safety/edge/camera/image` | raw JPEG/PNG bytes (not base64, not JSON) |
| Fog → Edge | `driver-safety/fog/prediction` | JSON predictions + decision + latest sensor data |
| Fog → Cloud | `driver-safety/fog/alert` | JSON prediction + decision + latest sensor data |

The Edge must subscribe to `driver-safety/fog/prediction` to receive inference results.

## Install / run (Ubuntu)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your EMQX Fog account/password.
set -a
source .env
set +a
python fog_service.py
```

## Testing inference with a local image (no webcam)

With models installed and environment set up:

```bash
python test_image.py /path/to/image.jpg
```

## Send an image to MQTT

Publish a JPEG/PNG file as raw bytes (example using mosquitto_pub):

```bash
mosquitto_pub -h "$MQTT_HOST" -p 8883 --tls-version tlsv1.2 \
  -u "$MQTT_USERNAME" -P "$MQTT_PASSWORD" \
  -t 'driver-safety/edge/camera/image' -q 1 -f image.jpg
```

## ACL permissions

Fog credentials need Subscribe on:
- `driver-safety/edge/sensors`
- `driver-safety/edge/camera/image`

Fog credentials need Publish on:
- `driver-safety/fog/prediction`
- `driver-safety/fog/alert`

The camera/image publisher needs Publish on `driver-safety/edge/camera/image`; the Edge needs Subscribe on `driver-safety/fog/prediction`.

## Model preprocessing compatibility

The inference code mirrors the uploaded `main.py`: BGR to RGB, resize to 160x160, float32, no normalization. It keeps the original binary thresholds and eye crop approach. Please verify these settings match training preprocessing.

This is a student project prototype, not a certified driver-safety system.
# care-safety
