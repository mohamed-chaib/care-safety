import os
import ssl
import json
import paho.mqtt.client as mqtt

BROKER = "hc002f11.ala.eu-central-1.emqxsl.com"
PORT = 8883

USERNAME = os.getenv("MQTT_USERNAME", "mohammed")
PASSWORD = os.getenv("MQTT_PASSWORD", "12345678")

ALERT_TOPIC = "driver-safety/fog/alert"


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to EMQX!")

        client.subscribe(ALERT_TOPIC, qos=1)
        print(f"Subscribed to: {ALERT_TOPIC}")
        print("Waiting for Fog alerts...\n")
    else:
        print("Connection failed:", reason_code)


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))

        print("\n" + "=" * 40)
        print("       🚨 FOG ALERT RECEIVED")
        print("=" * 40)

        print("Alert:", data.get("alert"))
        print("Level:", data.get("alert_level"))
        print("Message:", data.get("message"))

        reasons = data.get("reasons", [])

        if reasons:
            print("\nReasons:")
            for reason in reasons:
                print(f" - {reason}")

        print("\nComplete data:")
        print(json.dumps(data, indent=4))

        print("=" * 40)

    except json.JSONDecodeError:
        print("Invalid JSON received:", msg.payload)


client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="edge-alert-receiver"
)

client.username_pw_set(USERNAME, PASSWORD)

client.tls_set(cert_reqs=ssl.CERT_REQUIRED)

client.on_connect = on_connect
client.on_message = on_message

client.connect(BROKER, PORT, 60)

print("Edge alert receiver started...")
client.loop_forever()