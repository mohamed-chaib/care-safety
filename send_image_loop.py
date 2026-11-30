import os
import ssl
import time
import threading
import paho.mqtt.client as mqtt

# MQTT configuration
BROKER = "hc002f11.ala.eu-central-1.emqxsl.com"
PORT = 8883

USERNAME = os.getenv("MQTT_USERNAME", "mohammed")
PASSWORD = os.getenv("MQTT_PASSWORD", "12345678")
IMAGE_TOPIC = "driver-safety/edge/camera/image"

# Image configuration
IMAGE_PATH = "/home/mohammed/Pictures/image.webp"
INTERVAL = 2  # seconds between images

connected_event = threading.Event()


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to EMQX Cloud!")
        connected_event.set()
    else:
        print("Connection failed:", reason_code)


client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="repeated-image-sender"
)

client.username_pw_set(USERNAME, PASSWORD)
client.tls_set(cert_reqs=ssl.CERT_REQUIRED)

client.on_connect = on_connect

# Connect
client.connect(BROKER, PORT, 60)
client.loop_start()

if not connected_event.wait(timeout=10):
    print("Connection timeout!")
    client.loop_stop()
    exit(1)

# Load image once
with open(IMAGE_PATH, "rb") as file:
    image_data = file.read()

print(f"Image loaded: {len(image_data)} bytes")
print(f"Sending every {INTERVAL} seconds...")
print("Press Ctrl+C to stop.\n")

count = 0

try:
    while True:
        info = client.publish(
            IMAGE_TOPIC,
            payload=image_data,
            qos=1
        )

        info.wait_for_publish(timeout=10)

        if info.is_published():
            count += 1
            print(f"[{count}] Image sent successfully")
        else:
            print(f"[{count + 1}] Publish timeout")

        time.sleep(INTERVAL)

except KeyboardInterrupt:
    print("\nStopped by user.")

finally:
    client.disconnect()
    client.loop_stop()
    print(f"Total images sent: {count}")