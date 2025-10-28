import json
import os
from typing import Dict, Any

import paho.mqtt.client as mqtt
import requests
from dotenv import load_dotenv
from flask import Flask  # <-- ADD THIS

# --- Load environment ---
# Try bridge.env first (if you keep a dedicated env for this bridge), then fallback to .env.
load_dotenv("bridge.env")
load_dotenv()

APP_URL = os.getenv("APP_URL", "http://localhost:3000").rstrip("/")
MQTT_BROKER = os.getenv("MQTT_BROKER", "test.mosquitto.org")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
print(os.getenv("DEVICE_API_KEYS"))

# DEVICE_API_KEYS must be a JSON object in .env, e.g.:
# DEVICE_API_KEYS={"zone1id":"sgm_...","zone2id":"sgm_...","zone3id":"sgm_...","tieid99":"sgm_..."}
raw_map = os.getenv("DEVICE_API_KEYS", "{}")

def _parse_device_map(s: str) -> Dict[str, str]:
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        # very lenient fallback if someone used single quotes by mistake
        import ast
        try:
            val = ast.literal_eval(s)
            if isinstance(val, dict):
                return {str(k): str(v) for k, v in val.items()}
        except Exception:
            pass
        return {}

DEVICE_API_KEYS: Dict[str, str] = _parse_device_map(raw_map)

# Expected device keys (from your STM32 topics)
EXPECTED_DEVICE_KEYS = {"ac1b15fc", "70f460bd", "df8f6261", "68a3fd30"}

# --- Simple HTTP client (connection reuse) ---
HTTP = requests.Session()
HTTP.headers.update({"Content-Type": "application/json"})

def post_telemetry(device_key: str, payload: Dict[str, Any]) -> None:
    api_key = DEVICE_API_KEYS.get(device_key)
    if not api_key:
        print(f"[warn] no API key mapped for device '{device_key}'")
        return

    try:
        resp = HTTP.post(
            f"{APP_URL}/api/device/telemetry",
            headers={"X-Api-Key": api_key},
            json=payload,
            timeout=5,
        )
        if resp.status_code >= 400:
            print(f"[error] telemetry {device_key}: {resp.status_code} {resp.text[:300]}")
        else:
            print(f"[ ok ] telemetry stored for {device_key}")
    except requests.RequestException as exc:  # network/timeout errors
        print(f"[error] failed to reach API for {device_key}: {exc}")

# --- MQTT callbacks ---
def on_connect(client: mqtt.Client, userdata, flags, rc):
    if rc == 0:
        print(f"[mqtt] connected to {MQTT_BROKER}:{MQTT_PORT}")
        # (Re)subscribe on every reconnect
        client.subscribe("/device/+/telemetry")
        print("[mqtt] subscribed: /device/+/telemetry")
    else:
        print(f"[mqtt] connect failed with rc={rc}")

def on_message(client: mqtt.Client, userdata, msg: mqtt.MQTTMessage):
    try:
        topic = msg.topic  # e.g., "/device/zone1id/telemetry"
        parts = topic.strip("/").split("/")
        if len(parts) != 3 or parts[0] != "device" or parts[2] != "telemetry":
            # ignore non-telemetry topics
            return

        device_key = parts[1]  # e.g. "zone1id" or "tieid99"
        payload = json.loads(msg.payload.decode("utf-8"))

        # Optional: light validation of payload shape could be added here
        post_telemetry(device_key, payload)
    except json.JSONDecodeError:
        print(f"[warn] invalid JSON payload on {msg.topic}")
    except Exception as exc:
        print(f"[error] {exc}")

def main():
    # --- Startup validation and visibility ---
    print(f"[conf] APP_URL      = {APP_URL}")
    print(f"[conf] MQTT_BROKER  = {MQTT_BROKER}")
    print(f"[conf] MQTT_PORT    = {MQTT_PORT}")

    missing = [k for k in EXPECTED_DEVICE_KEYS if k not in DEVICE_API_KEYS]
    if missing:
        print(f"[warn] missing API keys for: {', '.join(missing)}")
    present = [k for k in EXPECTED_DEVICE_KEYS if k in DEVICE_API_KEYS]
    if present:
        print(f"[ ok ] mapped device keys: {', '.join(present)}")

    # --- MQTT client ---
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message

    print(f"[mqtt] connecting…")
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)

    # --- MODIFIED PART ---
    
    # 1. Start the MQTT loop in a background thread
    #    (replaces client.loop_forever())
    client.loop_start() 
    print("[bridge] listening for telemetry in background… (topic: /device/+/telemetry)")

    # 2. Start a minimal Flask web server for Render
    app = Flask(__name__)
    
    @app.route('/')
    def health_check():
        """This endpoint just tells Render the service is alive."""
        return "MQTT Gateway is running.", 200

    # Render provides the $PORT environment variable
    port = int(os.getenv("PORT", 10000))
    print(f"[ web ] starting health check server on 0.0.0.0:{port}")
    
    # Run the web server in the main thread
    app.run(host='0.0.0.0', port=port)
    
    # --- END OF MODIFIED PART ---

if __name__ == "__main__":
    main()