#!/usr/bin/env python3
import os
import sys
import time
import json
import threading
import subprocess
from pathlib import Path

# Allow servoenv Python to see apt-installed cv2 / picamera2 packages
sys.path.append('/usr/lib/python3/dist-packages')

from flask import Flask, request, jsonify, Response

app = Flask(__name__)

# ============================================================
# ARGO MOBILE REMOTE V7
# - Scrollable mobile page
# - No shrink/jump button animation
# - Hold wheel buttons = continuous movement heartbeat
# - Hold arm buttons = continuous servo steps
# - Face buttons write to ~/argo_face_command.json
# - Speak box can send face commands like "be happy"
# ============================================================

# -------------------- SPEECH --------------------

AUDIO_USER = "aish"
AUDIO_RUNTIME = "/run/user/1000"
AUDIO_PULSE = "unix:/run/user/1000/pulse/native"
speech_proc = None


def speak(text):
    global speech_proc

    text = str(text).strip()
    if not text:
        return False, "No text"

    print("Argo:", text)

    if speech_proc is not None and speech_proc.poll() is None:
        return False, "Speech busy"

    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd = [
            "sudo", "-u", AUDIO_USER,
            "env",
            f"XDG_RUNTIME_DIR={AUDIO_RUNTIME}",
            f"PULSE_SERVER={AUDIO_PULSE}",
            "espeak-ng",
            "-v", "en-gb+m4",
            "-s", "135",
            "-p", "65",
            "-a", "30",
            text,
        ]
    else:
        cmd = [
            "espeak-ng",
            "-v", "en-gb+m4",
            "-s", "135",
            "-p", "65",
            "-a", "30",
            text,
        ]

    try:
        speech_proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True, "Speaking"
    except Exception as e:
        return False, str(e)


# -------------------- FACE COMMAND FILE --------------------

FACE_COMMAND_FILE = Path("/home/aish/argo_face_command.json")

FACE_MOODS = {
    "happy": "happy",
    "anger": "anger",
    "angry": "anger",
    "sad": "sad",
    "neutral": "neutral",
    "shocked": "shocked",
    "shock": "shocked",
    "surprised": "shocked",
    "idle": "idle",
    "sleep": "idle",
    "bored": "bored",
}


def set_face_command(mood, speak_face=False, text=""):
    mood = str(mood).lower().strip()
    if mood not in FACE_MOODS:
        return False, "Unknown face mood"

    real_mood = FACE_MOODS[mood]

    data = {
        "id": time.time(),
        "mood": real_mood,
        "speak": bool(speak_face),
        "text": str(text).strip(),
    }

    try:
        FACE_COMMAND_FILE.write_text(json.dumps(data, indent=2))
        print("Face command:", data)
        return True, real_mood
    except Exception as e:
        return False, str(e)


def face_from_text(text):
    t = str(text).lower().strip()

    if t in ["hello", "hi", "hey", "hello argo", "hey argo"]:
        return "happy"

    checks = [
        ("happy", ["be happy", "happy", "happy face", "show happy"]),
        ("anger", ["be angry", "angry", "angry face", "show angry", "show anger"]),
        ("sad", ["be sad", "sad", "sad face", "show sad"]),
        ("neutral", ["be neutral", "neutral", "normal face"]),
        ("shocked", ["be shocked", "shocked", "surprised", "show shocked"]),
        ("idle", ["sleep", "go idle", "idle", "sleep face"]),
        ("bored", ["be bored", "bored", "bored face"]),
    ]

    for mood, phrases in checks:
        for phrase in phrases:
            if phrase in t:
                return mood

    return None


# -------------------- ROVER --------------------

ROVER_OK = False
ROVER_ERROR = ""
IN1 = IN2 = IN3 = IN4 = None

try:
    from gpiozero import OutputDevice

    IN1 = OutputDevice(17, initial_value=False)
    IN2 = OutputDevice(27, initial_value=False)
    IN3 = OutputDevice(22, initial_value=False)
    IN4 = OutputDevice(23, initial_value=False)

    ROVER_OK = True
    print("Rover GPIO ready.")
except Exception as e:
    ROVER_ERROR = str(e)
    print("Rover disabled:", ROVER_ERROR)

motor_lock = threading.Lock()
last_drive_time = 0.0
current_drive = "stop"
DRIVE_TIMEOUT = 0.45


def _set_pins(a, b, c, d):
    IN1.value = a
    IN2.value = b
    IN3.value = c
    IN4.value = d


def motor_stop():
    global current_drive
    if not ROVER_OK:
        return

    with motor_lock:
        IN1.off()
        IN2.off()
        IN3.off()
        IN4.off()
        current_drive = "stop"


def drive(command):
    global last_drive_time, current_drive

    if not ROVER_OK:
        return False, ROVER_ERROR

    command = str(command).lower().strip()

    with motor_lock:
        if command == "forward":
            _set_pins(1, 0, 0, 1)
        elif command == "backward":
            _set_pins(0, 1, 1, 0)
        elif command == "left":
            _set_pins(1, 0, 1, 0)
        elif command == "right":
            _set_pins(0, 1, 0, 1)
        elif command == "gentle_left":
            _set_pins(1, 0, 0, 0)
        elif command == "gentle_right":
            _set_pins(0, 0, 0, 1)
        elif command == "reverse_left":
            _set_pins(0, 0, 1, 0)
        elif command == "reverse_right":
            _set_pins(0, 1, 0, 0)
        elif command == "stop":
            IN1.off()
            IN2.off()
            IN3.off()
            IN4.off()
        else:
            return False, "Unknown drive command"

        current_drive = command
        last_drive_time = time.time()
        return True, command


def watchdog_loop():
    while True:
        time.sleep(0.05)
        if ROVER_OK and current_drive != "stop":
            if time.time() - last_drive_time > DRIVE_TIMEOUT:
                motor_stop()


threading.Thread(target=watchdog_loop, daemon=True).start()
motor_stop()


# -------------------- ULTRASONIC --------------------

ULTRA_OK = False
ULTRA_ERROR = ""
GPIO = None
TRIG = 24
ECHO = 25

try:
    import RPi.GPIO as GPIO

    GPIO.setwarnings(False)
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(TRIG, GPIO.OUT)
    GPIO.setup(ECHO, GPIO.IN)
    GPIO.output(TRIG, False)
    time.sleep(0.2)

    ULTRA_OK = True
    print("Ultrasonic ready.")
except Exception as e:
    ULTRA_ERROR = str(e)
    print("Ultrasonic disabled:", ULTRA_ERROR)


def get_distance_cm():
    if not ULTRA_OK:
        return None

    try:
        GPIO.output(TRIG, True)
        time.sleep(0.00001)
        GPIO.output(TRIG, False)

        start_wait = time.time()

        while GPIO.input(ECHO) == 0:
            pulse_start = time.time()
            if pulse_start - start_wait > 0.03:
                return None

        end_wait = time.time()

        while GPIO.input(ECHO) == 1:
            pulse_end = time.time()
            if pulse_end - end_wait > 0.03:
                return None

        return round((pulse_end - pulse_start) * 17150, 1)
    except Exception:
        return None


# -------------------- ARM --------------------

ARM_OK = False
ARM_ERROR = ""
pca = None

JOINTS = {
    "base": 0,
    "claw": 1,
    "left": 2,
    "right": 3,
}

STATE_FILE = Path("/home/aish/robot_arm_state.json")
MIN_US = 1000
MAX_US = 2000

arm_pos = {
    "base": None,
    "claw": None,
    "left": None,
    "right": None,
}


def clamp(value):
    return max(MIN_US, min(MAX_US, int(value)))


def load_arm_state():
    if not STATE_FILE.exists():
        return

    try:
        saved = json.loads(STATE_FILE.read_text())
        for name in arm_pos:
            if name in saved and isinstance(saved[name], int):
                arm_pos[name] = clamp(saved[name])
    except Exception as e:
        print("Arm state load failed:", e)


def save_arm_state():
    try:
        STATE_FILE.write_text(json.dumps(arm_pos, indent=2))
    except Exception as e:
        print("Arm state save failed:", e)


try:
    import board
    import busio
    from adafruit_pca9685 import PCA9685

    i2c = busio.I2C(board.SCL, board.SDA)
    pca = PCA9685(i2c)
    pca.frequency = 50

    load_arm_state()

    ARM_OK = True
    print("Arm PCA9685 ready.")
    print("Arm state:", arm_pos)
except Exception as e:
    ARM_ERROR = str(e)
    print("Arm disabled:", ARM_ERROR)


def send_us(channel, pulse_us):
    duty = int(pulse_us * 65535 / 20000)
    pca.channels[channel].duty_cycle = duty


def move_arm(joint, delta):
    if not ARM_OK:
        return False, ARM_ERROR

    joint = str(joint).lower().strip()
    if joint not in JOINTS:
        return False, "Unknown joint"

    if arm_pos[joint] is None:
        return False, f"{joint} has no saved position. Initialize using robot_arm.py first."

    arm_pos[joint] = clamp(arm_pos[joint] + int(delta))
    send_us(JOINTS[joint], arm_pos[joint])
    save_arm_state()
    return True, arm_pos[joint]


def release_arm(joint):
    if not ARM_OK:
        return False, ARM_ERROR

    joint = str(joint).lower().strip()

    if joint == "all":
        for ch in JOINTS.values():
            pca.channels[ch].duty_cycle = 0
        return True, "released all"

    if joint not in JOINTS:
        return False, "Unknown joint"

    pca.channels[JOINTS[joint]].duty_cycle = 0
    return True, f"released {joint}"



# -------------------- CAMERA / PERSON DETECTION --------------------

CAMERA_IMPORT_OK = False
CAMERA_OK = False
CAMERA_ERROR = ""
CAMERA_RUNNING = False
CAMERA_THREAD = None
CAMERA_LOCK = threading.Lock()
LATEST_JPEG = None
LATEST_CAMERA_INFO = {
    "camera_ok": False,
    "running": False,
    "person_detected": False,
    "distance_cm": None,
    "error": "",
}

# Human response settings
AUTO_HUMAN_GREETING = True
LAST_HUMAN_GREETING_TIME = 0.0
HUMAN_GREETING_COOLDOWN = 20.0
HUMAN_NEAR_CM = 80

try:
    import cv2
    from picamera2 import Picamera2

    CAMERA_IMPORT_OK = True
    print("Camera libraries ready.")
except Exception as e:
    CAMERA_IMPORT_OK = False
    CAMERA_ERROR = str(e)
    print("Camera disabled:", CAMERA_ERROR)


face_cascade = None

if CAMERA_IMPORT_OK:
    try:
        for cascade_path in [
            "/usr/share/opencv4/haarcascades/haarcascade_frontalface_default.xml",
            "/usr/share/opencv/haarcascades/haarcascade_frontalface_default.xml",
            "/usr/local/share/opencv4/haarcascades/haarcascade_frontalface_default.xml",
        ]:
            test = cv2.CascadeClassifier(cascade_path)
            if not test.empty():
                face_cascade = test
                print("Camera face cascade loaded:", cascade_path)
                break
    except Exception as e:
        print("Face cascade load failed:", e)


def camera_loop():
    global CAMERA_OK, CAMERA_ERROR, CAMERA_RUNNING, LATEST_JPEG, LATEST_CAMERA_INFO

    picam2 = None
    last_distance = None
    last_distance_time = 0.0
    frame_count = 0
    last_boxes = []

    try:
        picam2 = Picamera2()
        config = picam2.create_preview_configuration(
            main={"size": (640, 480), "format": "RGB888"}
        )
        picam2.configure(config)
        picam2.start()
        time.sleep(1.0)

        CAMERA_OK = True
        CAMERA_ERROR = ""

        while CAMERA_RUNNING:
            frame = picam2.capture_array()

            # Picamera2 gives RGB. OpenCV drawing/encoding expects BGR.
            frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

            now = time.time()

            if now - last_distance_time > 0.25:
                last_distance = get_distance_cm() if ULTRA_OK else None
                last_distance_time = now

            # Face/person check every 5 frames to keep Pi responsive.
            person_detected = False

            if face_cascade is not None and frame_count % 5 == 0:
                small = cv2.resize(frame, (320, 240))
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

                faces = face_cascade.detectMultiScale(
                    gray,
                    scaleFactor=1.15,
                    minNeighbors=5,
                    minSize=(35, 35),
                )

                last_boxes = []
                for (x, y, w, h) in faces:
                    last_boxes.append((x * 2, y * 2, w * 2, h * 2))

            frame_count += 1
            person_detected = len(last_boxes) > 0

            # Auto response: if Argo sees a human/face, greet once every cooldown.
            # It writes to the same command file that robot_face.py already watches.
            global LAST_HUMAN_GREETING_TIME
            if AUTO_HUMAN_GREETING and person_detected:
                near_enough = (last_distance is None) or (last_distance <= HUMAN_NEAR_CM)
                if near_enough and (now - LAST_HUMAN_GREETING_TIME > HUMAN_GREETING_COOLDOWN):
                    LAST_HUMAN_GREETING_TIME = now
                    try:
                        greeting = {
                            "id": time.time(),
                            "mood": "happy",
                            "speak": True,
                            "text": "Hello. I see you."
                        }
                        FACE_COMMAND_FILE.write_text(json.dumps(greeting, indent=2))
                        print("Human detected greeting:", greeting)
                    except Exception as e:
                        print("Human greeting failed:", e)

            # Draw boxes
            for (x, y, w, h) in last_boxes:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)
                cv2.putText(
                    frame,
                    "FACE",
                    (x, max(25, y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 255),
                    2,
                )

            # Distance/status overlay
            if last_distance is None:
                dist_text = "Distance: ---"
                dist_status = "NO ECHO"
                color = (0, 0, 255)
            else:
                dist_text = f"Distance: {last_distance} cm"
                if last_distance < 20:
                    dist_status = "TOO CLOSE"
                    color = (0, 0, 255)
                elif last_distance < 45:
                    dist_status = "CAUTION"
                    color = (0, 165, 255)
                else:
                    dist_status = "CLEAR"
                    color = (0, 255, 0)

            main_status = "PERSON DETECTED" if person_detected else "NO PERSON"
            main_color = (0, 255, 255) if person_detected else (180, 180, 180)

            cv2.rectangle(frame, (0, 0), (640, 105), (0, 0, 0), -1)
            cv2.putText(frame, "ARGO CAMERA", (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)
            cv2.putText(frame, dist_text, (18, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
            cv2.putText(frame, dist_status, (260, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)
            cv2.putText(frame, main_status, (18, 94), cv2.FONT_HERSHEY_SIMPLEX, 0.65, main_color, 2)

            ok, jpeg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 72])

            if ok:
                with CAMERA_LOCK:
                    LATEST_JPEG = jpeg.tobytes()
                    LATEST_CAMERA_INFO = {
                        "camera_ok": True,
                        "running": CAMERA_RUNNING,
                        "person_detected": person_detected,
                        "distance_cm": last_distance,
                        "error": "",
                    }

            time.sleep(0.03)

    except Exception as e:
        CAMERA_OK = False
        CAMERA_ERROR = str(e)
        with CAMERA_LOCK:
            LATEST_CAMERA_INFO = {
                "camera_ok": False,
                "running": False,
                "person_detected": False,
                "distance_cm": None,
                "error": CAMERA_ERROR,
            }
        print("Camera loop failed:", CAMERA_ERROR)

    finally:
        try:
            if picam2 is not None:
                picam2.stop()
        except Exception:
            pass

        CAMERA_RUNNING = False
        print("Camera stopped.")


def start_camera():
    global CAMERA_RUNNING, CAMERA_THREAD, CAMERA_ERROR

    if not CAMERA_IMPORT_OK:
        return False, CAMERA_ERROR or "Camera libraries not available"

    if CAMERA_RUNNING:
        return True, "Camera already running"

    CAMERA_RUNNING = True
    CAMERA_THREAD = threading.Thread(target=camera_loop, daemon=True)
    CAMERA_THREAD.start()
    return True, "Camera starting"


def stop_camera():
    global CAMERA_RUNNING
    CAMERA_RUNNING = False
    return True, "Camera stopping"


def mjpeg_stream():
    while CAMERA_RUNNING:
        with CAMERA_LOCK:
            frame = LATEST_JPEG

        if frame is None:
            time.sleep(0.1)
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" +
            frame +
            b"\r\n"
        )

        time.sleep(0.04)

# -------------------- WEB PAGE --------------------

HTML = r"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>Argo Remote V7</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">

  <style>
    html, body {
      margin: 0;
      width: 100%;
      height: 100%;
      background: #07111f;
      color: white;
      font-family: Arial, sans-serif;
      overflow: hidden;
      -webkit-user-select: none;
      user-select: none;
      -webkit-text-size-adjust: 100%;
    }

    * {
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
    }

    .app {
      width: 100%;
      max-width: 560px;
      height: 100vh;
      margin: auto;
      display: flex;
      flex-direction: column;
      padding: 8px;
      gap: 7px;
    }

    h1 {
      text-align: center;
      font-size: 22px;
      margin: 0;
      color: #60d9ff;
    }

    .status {
      background: #10243a;
      border: 1px solid #23445f;
      border-radius: 12px;
      padding: 8px;
      font-size: 13px;
      line-height: 1.35;
      min-height: 54px;
      max-height: 76px;
      overflow: hidden;
    }

    .tabs {
      display: grid;
      grid-template-columns: repeat(7, 1fr);
      gap: 4px;
    }

    .tabs button {
      min-height: 36px;
      padding: 7px 1px;
      font-size: 10.5px;
      border-radius: 9px;
      background: #183854;
    }

    .tabs button.activeTab {
      background: #269ee0;
    }

    .panel {
      display: none;
      flex: 1;
      min-height: 0;
      background: #0b1a2c;
      border: 1px solid #1e3a54;
      border-radius: 16px;
      padding: 10px;
      overflow: hidden;
    }

    .panel.active {
      display: block;
    }

    .section-title {
      color: #bfefff;
      font-weight: bold;
      margin-bottom: 9px;
      font-size: 16px;
    }

    .drive-grid, .arm-grid, .face-grid {
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 8px;
    }

    button {
      border: 0;
      border-radius: 14px;
      padding: 13px 7px;
      font-size: 16px;
      font-weight: bold;
      color: white;
      background: #1d4e73;
      min-height: 50px;
      transform: none !important;
      box-shadow: none !important;
      touch-action: manipulation;
    }

    button:active, button.active {
      background: #269ee0;
      transform: none !important;
      box-shadow: none !important;
    }

    .hold, .armhold {
      touch-action: none;
    }

    .big {
      min-height: 70px;
      font-size: 23px;
    }

    .small {
      font-size: 13.5px;
      padding: 10px 5px;
      min-height: 45px;
    }

    .stop {
      background: #b52525;
      font-size: 20px;
    }

    .stop:active, .stop.active {
      background: #ff3333;
    }

    .wide {
      width: 100%;
      margin-top: 8px;
    }

    .speak-row {
      display: flex;
      gap: 8px;
      margin-bottom: 10px;
    }

    input {
      flex: 1;
      border-radius: 12px;
      border: 1px solid #315978;
      background: #06101c;
      color: white;
      padding: 12px;
      font-size: 16px;
      min-width: 0;
    }

    .note {
      color: #ffd27d;
      font-size: 13px;
      line-height: 1.4;
      margin-top: 8px;
    }

    .camera-box {
      width: 100%;
      background: black;
      border-radius: 14px;
      overflow: hidden;
      border: 1px solid #23445f;
    }

    .camera-box img {
      width: 100%;
      display: block;
      background: black;
    }

    .api-box {
      background: #06101c;
      border: 1px solid #315978;
      border-radius: 12px;
      padding: 8px;
      font-family: monospace;
      font-size: 11px;
      line-height: 1.35;
      height: calc(100vh - 210px);
      overflow: auto;
      white-space: pre-wrap;
      user-select: text;
      -webkit-user-select: text;
    }

    .api-buttons {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-bottom: 8px;
    }
  </style>
</head>

<body>
  <div class="app">
    <h1>ARGO REMOTE V7</h1>

    <div class="status" id="statusBox">Loading...</div>

    <div class="tabs">
      <button id="tabDrive" class="activeTab" onclick="showPanel('drive')">Drive</button>
      <button id="tabCamera" onclick="showPanel('camera')">Camera</button>
      <button id="tabFace" onclick="showPanel('face')">Face</button>
      <button id="tabSpeak" onclick="showPanel('speak')">Speak</button>
      <button id="tabSensors" onclick="showPanel('sensors')">Sensor</button>
      <button id="tabArm" onclick="showPanel('arm')">Arm</button>
      <button id="tabApi" onclick="showPanel('api')">API</button>
    </div>

    <div class="panel active" id="panelDrive">
      <div class="section-title">Rover Drive</div>

      <div class="drive-grid">
        <button class="small hold" data-cmd="gentle_left">↖</button>
        <button class="big hold" data-cmd="forward">▲</button>
        <button class="small hold" data-cmd="gentle_right">↗</button>

        <button class="big hold" data-cmd="left">◀</button>
        <button class="stop" id="stopBtn">STOP</button>
        <button class="big hold" data-cmd="right">▶</button>

        <button class="small hold" data-cmd="reverse_left">↙</button>
        <button class="big hold" data-cmd="backward">▼</button>
        <button class="small hold" data-cmd="reverse_right">↘</button>
      </div>

      <div class="note">Hold button = move. Release = stop. API tab shows responses.</div>
    </div>

    <div class="panel" id="panelCamera">
      <div class="section-title">Camera + Distance + Face Detection</div>

      <div class="camera-box">
        <img id="camImg" alt="Camera feed not started">
      </div>

      <button class="wide" onclick="startCamera()">Start Camera</button>
      <button class="wide stop" onclick="stopCamera()">Stop Camera</button>

      <div class="note">Do not run other camera scripts at the same time.</div>
    </div>

    <div class="panel" id="panelFace">
      <div class="section-title">Argo Face</div>

      <div class="face-grid">
        <button class="small" onclick="faceMood('happy', false)">Happy</button>
        <button class="small" onclick="faceMood('anger', false)">Angry</button>
        <button class="small" onclick="faceMood('sad', false)">Sad</button>

        <button class="small" onclick="faceMood('neutral', false)">Neutral</button>
        <button class="small" onclick="faceMood('shocked', false)">Shocked</button>
        <button class="small" onclick="faceMood('bored', false)">Bored</button>

        <button class="small" onclick="faceMood('idle', false)">Sleep</button>
        <button class="small" onclick="faceMood('happy', true)">Happy Talk</button>
        <button class="small" onclick="faceMood('anger', true)">Angry Talk</button>
      </div>
    </div>

    <div class="panel" id="panelSpeak">
      <div class="section-title">Typed Speech / Commands</div>

      <div class="speak-row">
        <input id="speakText" value="hello">
        <button onclick="sendSpeakText()">Speak</button>
      </div>

      <div class="face-grid">
        <button class="small" onclick="quickSay('hello')">hello</button>
        <button class="small" onclick="quickSay('be happy')">be happy</button>
        <button class="small" onclick="quickSay('be sad')">be sad</button>
        <button class="small" onclick="quickSay('be angry')">be angry</button>
        <button class="small" onclick="quickSay('be shocked')">be shocked</button>
        <button class="small" onclick="quickSay('sleep')">sleep</button>
      </div>

      <div class="note">Browser voice mic is blocked on local HTTP. Use Pi USB mic listener V2.</div>
    </div>

    <div class="panel" id="panelSensors">
      <div class="section-title">Sensors</div>
      <button class="wide" onclick="getDistance()">Check Distance</button>
      <button class="wide" onclick="refreshStatus(true)">Refresh Status</button>
      <button class="wide" onclick="apiGet('/api/camera/status')">Camera Status</button>
    </div>

    <div class="panel" id="panelArm">
      <div class="section-title">Robot Arm</div>

      <div class="arm-grid">
        <button class="small armhold" data-joint="base" data-delta="-10">Base -</button>
        <button class="small" onclick="armRelease('base')">Base release</button>
        <button class="small armhold" data-joint="base" data-delta="10">Base +</button>

        <button class="small armhold" data-joint="claw" data-delta="-10">Claw -</button>
        <button class="small" onclick="armRelease('claw')">Claw release</button>
        <button class="small armhold" data-joint="claw" data-delta="10">Claw +</button>

        <button class="small armhold" data-joint="left" data-delta="-10">Left -</button>
        <button class="small" onclick="armRelease('left')">Left release</button>
        <button class="small armhold" data-joint="left" data-delta="10">Left +</button>

        <button class="small armhold" data-joint="right" data-delta="-10">Right -</button>
        <button class="small" onclick="armRelease('right')">Right release</button>
        <button class="small armhold" data-joint="right" data-delta="10">Right +</button>
      </div>

      <button class="wide stop" onclick="armRelease('all')">Release All Servos</button>
    </div>

    <div class="panel" id="panelApi">
      <div class="section-title">API Responses / Debug</div>

      <div class="api-buttons">
        <button class="small" onclick="refreshStatus(true)">GET Status</button>
        <button class="small" onclick="getDistance()">GET Distance</button>
        <button class="small" onclick="apiGet('/api/camera/status')">GET Camera</button>
        <button class="small" onclick="apiGet('/api/human_response')">Human Status</button>
        <button class="small" onclick="toggleHumanResponse(true)">Human ON</button>
        <button class="small stop" onclick="toggleHumanResponse(false)">Human OFF</button>
        <button class="small stop" onclick="clearApiLog()">Clear Log</button>
      </div>

      <div class="api-box" id="apiLog">API responses will appear here.</div>
    </div>
  </div>

<script>
let driveTimer = null;
let activeDriveButton = null;
let activeDriveCommand = null;

let armTimer = null;
let activeArmButton = null;

let apiLines = [];

function timestamp() {
  return new Date().toLocaleTimeString();
}

function logApi(method, url, data) {
  const line = "[" + timestamp() + "] " + method + " " + url + "\n" + JSON.stringify(data, null, 2);
  apiLines.unshift(line);
  apiLines = apiLines.slice(0, 12);

  const box = document.getElementById("apiLog");
  if (box) box.textContent = apiLines.join("\n\n--------------------\n\n");
}

function clearApiLog() {
  apiLines = [];
  document.getElementById("apiLog").textContent = "API log cleared.";
}

function showPanel(name) {
  stopDrive();
  stopArmHold();

  const panels = ["Drive", "Camera", "Face", "Speak", "Sensors", "Arm", "Api"];
  panels.forEach(p => {
    document.getElementById("panel" + p).classList.remove("active");
    document.getElementById("tab" + p).classList.remove("activeTab");
  });

  const title = name.charAt(0).toUpperCase() + name.slice(1);
  document.getElementById("panel" + title).classList.add("active");
  document.getElementById("tab" + title).classList.add("activeTab");
}

function postJson(url, data) {
  return fetch(url, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data || {})
  })
  .then(r => r.json())
  .then(j => {
    logApi("POST", url, j);
    return j;
  });
}

function toggleHumanResponse(enabled) {
  return postJson("/api/human_response", {enabled: enabled})
    .then(updateStatusBox)
    .catch(console.log);
}

function apiGet(url) {
  return fetch(url)
  .then(r => r.json())
  .then(j => {
    logApi("GET", url, j);
    updateStatusBox(j);
    return j;
  })
  .catch(e => {
    const data = {error: String(e)};
    logApi("GET", url, data);
    return data;
  });
}

function setStatusText(text) {
  document.getElementById("statusBox").innerHTML = text;
}

function updateStatusBox(data) {
  if (!data) return;

  let html = "";
  if (data.message) html += "<b>Message:</b> " + data.message + "<br>";
  if (data.current_drive !== undefined) html += "<b>Drive:</b> " + data.current_drive + "<br>";
  if (data.distance_cm !== undefined) html += "<b>Distance:</b> " + data.distance_cm + " cm<br>";
  if (data.face_mood !== undefined && data.face_mood !== null) html += "<b>Face:</b> " + data.face_mood + "<br>";
  if (data.person_detected !== undefined) html += "<b>Person:</b> " + (data.person_detected ? "YES" : "NO") + "<br>";
  if (data.camera_ok !== undefined) html += "<b>Camera:</b> " + (data.camera_ok ? "OK" : "OFF") + "<br>";
  if (data.rover_ok !== undefined) html += "<b>Rover:</b> " + (data.rover_ok ? "OK" : "OFF") + "<br>";
  if (data.arm_ok !== undefined) html += "<b>Arm:</b> " + (data.arm_ok ? "OK" : "OFF") + "<br>";
  if (data.ultra_ok !== undefined) html += "<b>Ultrasonic:</b> " + (data.ultra_ok ? "OK" : "OFF") + "<br>";
  if (data.error) html += "<b>Error:</b> " + data.error + "<br>";

  document.getElementById("statusBox").innerHTML = html || JSON.stringify(data);
}

function startCamera() {
  setStatusText("Starting camera...");
  fetch("/api/camera/start", {method: "POST"})
    .then(r => r.json())
    .then(data => {
      logApi("POST", "/api/camera/start", data);
      updateStatusBox(data);
      document.getElementById("camImg").src = "/video_feed?t=" + Date.now();
    })
    .catch(e => logApi("POST", "/api/camera/start", {error: String(e)}));
}

function stopCamera() {
  document.getElementById("camImg").removeAttribute("src");
  fetch("/api/camera/stop", {method: "POST"})
    .then(r => r.json())
    .then(data => {
      logApi("POST", "/api/camera/stop", data);
      updateStatusBox(data);
    })
    .catch(e => logApi("POST", "/api/camera/stop", {error: String(e)}));
}

function startDrive(cmd, btn) {
  stopDriveLocal();

  activeDriveCommand = cmd;
  activeDriveButton = btn;
  if (btn) btn.classList.add("active");

  setStatusText("<b>Drive:</b> " + cmd);
  postJson("/api/drive", {command: cmd}).catch(console.log);

  driveTimer = setInterval(() => {
    postJson("/api/drive", {command: cmd}).catch(console.log);
  }, 80);
}

function stopDriveLocal() {
  if (driveTimer) {
    clearInterval(driveTimer);
    driveTimer = null;
  }
  if (activeDriveButton) {
    activeDriveButton.classList.remove("active");
    activeDriveButton = null;
  }
  activeDriveCommand = null;
}

function stopDrive() {
  stopDriveLocal();
  postJson("/api/stop", {}).then(updateStatusBox).catch(console.log);
}

document.querySelectorAll(".hold").forEach(btn => {
  const cmd = btn.dataset.cmd;

  btn.addEventListener("pointerdown", e => {
    e.preventDefault();
    startDrive(cmd, btn);
  });

  btn.addEventListener("pointerup", e => {
    e.preventDefault();
    stopDrive();
  });

  btn.addEventListener("pointercancel", e => {
    e.preventDefault();
    stopDrive();
  });
});

document.getElementById("stopBtn").addEventListener("click", stopDrive);

function startArmHold(joint, delta, btn) {
  stopArmHold();

  activeArmButton = btn;
  if (btn) btn.classList.add("active");

  setStatusText("<b>Arm:</b> " + joint + " " + delta);
  armMove(joint, delta);

  armTimer = setInterval(() => {
    armMove(joint, delta);
  }, 100);
}

function stopArmHold() {
  if (armTimer) {
    clearInterval(armTimer);
    armTimer = null;
  }
  if (activeArmButton) {
    activeArmButton.classList.remove("active");
    activeArmButton = null;
  }
}

document.querySelectorAll(".armhold").forEach(btn => {
  const joint = btn.dataset.joint;
  const delta = parseInt(btn.dataset.delta);

  btn.addEventListener("pointerdown", e => {
    e.preventDefault();
    startArmHold(joint, delta, btn);
  });

  btn.addEventListener("pointerup", e => {
    e.preventDefault();
    stopArmHold();
  });

  btn.addEventListener("pointercancel", e => {
    e.preventDefault();
    stopArmHold();
  });
});

function faceMood(mood, speakFace) {
  setStatusText("<b>Face command:</b> " + mood);
  postJson("/api/face", {mood: mood, speak: speakFace}).then(updateStatusBox).catch(console.log);
}

function sendSpeakText() {
  const text = document.getElementById("speakText").value;
  setStatusText("<b>Speak:</b> " + text);
  postJson("/api/speak", {text: text}).then(updateStatusBox).catch(console.log);
}

function quickSay(text) {
  document.getElementById("speakText").value = text;
  sendSpeakText();
}

function getDistance() {
  apiGet("/api/distance");
}

function refreshStatus(force) {
  if (!force && (activeDriveCommand || armTimer)) return;
  apiGet("/api/status");
}

function armMove(joint, delta) {
  postJson("/api/arm/move", {joint: joint, delta: delta}).then(updateStatusBox).catch(console.log);
}

function armRelease(joint) {
  postJson("/api/arm/release", {joint: joint}).then(updateStatusBox).catch(console.log);
}

setInterval(() => refreshStatus(false), 10000);
refreshStatus(true);
</script>
</body>
</html>
"""


# -------------------- ROUTES --------------------

@app.route("/")
def index():
    return Response(HTML, mimetype="text/html")


@app.route("/api/status", methods=["GET"])
def api_status():
    distance = get_distance_cm() if ULTRA_OK else None
    return jsonify({
        "message": "Argo remote V7 online",
        "rover_ok": ROVER_OK,
        "rover_error": ROVER_ERROR,
        "arm_ok": ARM_OK,
        "arm_error": ARM_ERROR,
        "ultra_ok": ULTRA_OK,
        "ultra_error": ULTRA_ERROR,
        "current_drive": current_drive,
        "distance_cm": distance,
        "arm_pos": arm_pos,
        "camera_ok": LATEST_CAMERA_INFO.get("camera_ok", False),
        "camera_running": LATEST_CAMERA_INFO.get("running", False),
        "person_detected": LATEST_CAMERA_INFO.get("person_detected", False),
        "auto_human_greeting": AUTO_HUMAN_GREETING,
    })


@app.route("/api/drive", methods=["POST"])
def api_drive():
    data = request.get_json(silent=True) or {}
    cmd = data.get("command", "stop")
    ok, msg = drive(cmd)
    return jsonify({
        "ok": ok,
        "message": msg,
        "current_drive": current_drive,
        "rover_ok": ROVER_OK,
        "arm_ok": ARM_OK,
        "ultra_ok": ULTRA_OK,
    })


@app.route("/api/stop", methods=["POST"])
def api_stop():
    motor_stop()
    return jsonify({"ok": True, "message": "Stopped", "current_drive": current_drive})


@app.route("/api/distance", methods=["GET"])
def api_distance():
    d = get_distance_cm()
    return jsonify({
        "ok": d is not None,
        "distance_cm": d,
        "message": "No echo" if d is None else f"{d} cm",
        "ultra_ok": ULTRA_OK,
    })


@app.route("/api/face", methods=["POST"])
def api_face():
    data = request.get_json(silent=True) or {}
    mood = data.get("mood", "")
    speak_face = bool(data.get("speak", False))
    text = data.get("text", "")

    if speak_face and not text:
        lines = {
            "happy": "Argo is happy.",
            "anger": "Warning. Argo is angry.",
            "sad": "Argo is sad.",
            "neutral": "Argo is neutral.",
            "shocked": "Whoa. Argo is shocked.",
            "idle": "Argo is going to sleep.",
            "bored": "Argo is bored.",
        }
        text = lines.get(str(mood).lower().strip(), "")

    ok, result = set_face_command(mood, speak_face=speak_face, text=text)
    return jsonify({
        "ok": ok,
        "message": "Face command sent" if ok else result,
        "face_mood": result if ok else None,
        "error": None if ok else result,
    })


@app.route("/api/speak", methods=["POST"])
def api_speak():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")

    mood = face_from_text(text)
    if mood is not None:
        ok, result = set_face_command(mood, speak_face=True, text=text)
        return jsonify({
            "ok": ok,
            "message": "Face voice command sent" if ok else result,
            "face_mood": result if ok else None,
            "error": None if ok else result,
        })

    ok, msg = speak(text)
    return jsonify({"ok": ok, "message": msg})


@app.route("/api/arm/move", methods=["POST"])
def api_arm_move():
    data = request.get_json(silent=True) or {}
    joint = data.get("joint", "")
    delta = data.get("delta", 10)
    ok, result = move_arm(joint, delta)
    return jsonify({
        "ok": ok,
        "message": result,
        "arm_ok": ARM_OK,
        "arm_pos": arm_pos,
        "error": None if ok else result,
    })


@app.route("/api/arm/release", methods=["POST"])
def api_arm_release():
    data = request.get_json(silent=True) or {}
    joint = data.get("joint", "all")
    ok, result = release_arm(joint)
    return jsonify({
        "ok": ok,
        "message": result,
        "arm_ok": ARM_OK,
        "arm_pos": arm_pos,
        "error": None if ok else result,
    })



@app.route("/api/camera/start", methods=["POST"])
def api_camera_start():
    ok, msg = start_camera()
    return jsonify({
        "ok": ok,
        "message": msg,
        "camera_ok": ok,
        "error": None if ok else msg,
    })


@app.route("/api/camera/stop", methods=["POST"])
def api_camera_stop():
    ok, msg = stop_camera()
    return jsonify({
        "ok": ok,
        "message": msg,
        "camera_ok": False,
    })


@app.route("/api/camera/status", methods=["GET"])
def api_camera_status():
    with CAMERA_LOCK:
        info = dict(LATEST_CAMERA_INFO)
    return jsonify(info)


@app.route("/video_feed")
def video_feed():
    ok, msg = start_camera()
    if not ok:
        return Response("Camera error: " + str(msg), mimetype="text/plain")

    return Response(
        mjpeg_stream(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )



@app.route("/api/human_response", methods=["GET", "POST"])
def api_human_response():
    global AUTO_HUMAN_GREETING, HUMAN_GREETING_COOLDOWN, HUMAN_NEAR_CM

    if request.method == "POST":
        data = request.get_json(silent=True) or {}

        if "enabled" in data:
            AUTO_HUMAN_GREETING = bool(data.get("enabled"))

        if "cooldown" in data:
            try:
                HUMAN_GREETING_COOLDOWN = max(5.0, float(data.get("cooldown")))
            except Exception:
                pass

        if "near_cm" in data:
            try:
                HUMAN_NEAR_CM = max(20, int(data.get("near_cm")))
            except Exception:
                pass

    return jsonify({
        "ok": True,
        "auto_human_greeting": AUTO_HUMAN_GREETING,
        "cooldown_seconds": HUMAN_GREETING_COOLDOWN,
        "near_cm": HUMAN_NEAR_CM,
        "message": "Human auto response is " + ("ON" if AUTO_HUMAN_GREETING else "OFF")
    })


def cleanup():
    print("Cleaning up...")
    try:
        motor_stop()
    except Exception:
        pass

    try:
        if ARM_OK:
            release_arm("all")
    except Exception:
        pass

    try:
        stop_camera()
    except Exception:
        pass

    try:
        if ULTRA_OK and GPIO is not None:
            GPIO.cleanup()
    except Exception:
        pass


if __name__ == "__main__":
    try:
        print()
        print("ARGO MOBILE REMOTE V7")
        print("Open from phone:")
        print("  http://raspberrypi.local:5000")
        print("or:")
        print("  http://PI_IP:5000")
        print()
        app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        cleanup()
