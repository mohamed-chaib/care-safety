import os
import ssl
import time
import threading
import paho.mqtt.client as mqtt

BROKER = "hc002f11.ala.eu-central-1.emqxsl.com"
PORT = 8883

USERNAME = os.getenv("MQTT_USERNAME", "mohammed")
PASSWORD = os.getenv("MQTT_PASSWORD", "12345678")

IMAGE_TOPIC = "driver-safety/edge/camera/image"
IMAGE_PATH = "/home/mohammed/Pictures/image.webp"

connected_event = threading.Event()


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to EMQX!")
        connected_event.set()
    else:
        print("MQTT connection failed:", reason_code)


client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="image-sender-test"
)

client.username_pw_set(USERNAME, PASSWORD)
client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
client.on_connect = on_connect

client.connect(BROKER, PORT, 60)
client.loop_start()

# Wait up to 10 seconds for connection
if not connected_event.wait(timeout=10):
    print("Connection timeout!")
    client.loop_stop()
    exit(1)

# Read image
with open(IMAGE_PATH, "rb") as f:
    image_data = f.read()

print(f"Image loaded: {len(image_data)} bytes")

# Send image
info = client.publish(
    IMAGE_TOPIC,
    payload=image_data,
    qos=1
)

info.wait_for_publish(timeout=10)

if info.is_published():
    print("Image successfully published to MQTT!")
else:
    print("Publish timeout or failure!")

client.disconnect()
client.loop_stop()