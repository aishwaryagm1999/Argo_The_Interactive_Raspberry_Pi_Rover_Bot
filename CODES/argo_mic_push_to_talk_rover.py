#!/usr/bin/env python3
import os
import re
import sys
import time
import json
import difflib
import urllib.request
import urllib.error
from pathlib import Path

sys.path.append("/usr/lib/python3/dist-packages")

try:
    import speech_recognition as sr
except Exception as e:
    print("SpeechRecognition import failed:", e)
    print("Install:")
    print("  sudo apt install -y python3-pyaudio portaudio19-dev")
    print("  source ~/servoenv/bin/activate")
    print("  pip install SpeechRecognition")
    raise

FACE_COMMAND_FILE = Path("/home/aish/argo_face_command.json")

MIC_INDEX_ENV = os.environ.get("ARGO_MIC_INDEX", "").strip()
MIC_INDEX = int(MIC_INDEX_ENV) if MIC_INDEX_ENV else None

RECORD_SECONDS_ENV = os.environ.get("ARGO_RECORD_SECONDS", "").strip()
RECORD_SECONDS = float(RECORD_SECONDS_ENV) if RECORD_SECONDS_ENV else 3.5

# Portal server URL. Keep argo_mobile_remote_v7_human_response.py running.
REMOTE_URL = os.environ.get("ARGO_REMOTE_URL", "http://127.0.0.1:5000").rstrip("/")

# Safety: one voice movement command only moves this long, then auto-stop.
STEP_SECONDS_ENV = os.environ.get("ARGO_STEP_SECONDS", "").strip()
STEP_SECONDS = float(STEP_SECONDS_ENV) if STEP_SECONDS_ENV else 0.28

# Hard safety cap
if STEP_SECONDS > 0.7:
    STEP_SECONDS = 0.7

FACE_COMMANDS = {
    "hello": {"mood": "happy", "reply": "Hello. I am Argo.", "keywords": ["hello", "hi", "hey", "halo"]},
    "happy": {"mood": "happy", "reply": "Argo is happy.", "keywords": ["happy", "smile", "laugh", "joy", "excited", "good"]},
    "sad": {"mood": "sad", "reply": "Argo is sad.", "keywords": ["sad", "cry", "upset", "unhappy"]},
    "angry": {"mood": "anger", "reply": "Warning. Argo is angry.", "keywords": ["angry", "anger", "mad", "rage", "furious"]},
    "shocked": {"mood": "shocked", "reply": "Argo is shocked.", "keywords": ["shock", "shocked", "surprise", "surprised", "scared", "fear"]},
    "bored": {"mood": "bored", "reply": "Argo is bored.", "keywords": ["bored", "boring", "tired"]},
    "neutral": {"mood": "neutral", "reply": "Argo is neutral.", "keywords": ["neutral", "normal", "calm", "reset"]},
    "sleep": {"mood": "idle", "reply": "Argo is going idle.", "keywords": ["sleep", "idle", "rest", "quiet", "silent"]},
}

REPLY_RULES = [
    (["what is your name", "who are you", "your name"], "happy", "I am Argo, Aish's rover robot."),
    (["how are you", "are you okay"], "happy", "I am online and ready."),
    (["can you hear me", "do you hear me", "hear me"], "happy", "Yes. I can hear you."),
    (["can you see me", "do you see me", "see me"], "happy", "If my camera is running, I can detect your face."),
    (["good robot", "good job", "well done"], "happy", "Thank you."),
    (["thank you", "thanks"], "happy", "You are welcome."),
]

# Voice phrase -> portal drive command
MOVE_RULES = [
    (["stop", "halt", "freeze", "brake"], "stop", "Stopping."),

    (["move forward", "go forward", "forward", "come forward", "front"], "forward", "Moving forward."),
    (["move backward", "go backward", "backward", "back", "reverse", "go back"], "backward", "Moving backward."),

    (["turn left", "spin left", "rotate left", "left"], "left", "Turning left."),
    (["turn right", "spin right", "rotate right", "right"], "right", "Turning right."),

    (["forward left", "gentle left", "slight left"], "gentle_left", "Moving slightly left."),
    (["forward right", "gentle right", "slight right"], "gentle_right", "Moving slightly right."),

    (["reverse left", "back left", "backward left"], "reverse_left", "Reversing left."),
    (["reverse right", "back right", "backward right"], "reverse_right", "Reversing right."),
]

def write_face(mood, text="", speak=True):
    data = {"id": time.time(), "mood": mood, "speak": speak, "text": text}
    FACE_COMMAND_FILE.write_text(json.dumps(data, indent=2))
    print("FACE COMMAND:", data)

def post_json(path, payload):
    url = REMOTE_URL + path
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=2.0) as resp:
        return json.loads(resp.read().decode("utf-8"))

def drive_step(command):
    if command == "stop":
        print("VOICE DRIVE: STOP")
        return post_json("/api/stop", {})

    print(f"VOICE DRIVE: {command} for {STEP_SECONDS:.2f}s")
    start_resp = post_json("/api/drive", {"command": command})
    time.sleep(STEP_SECONDS)
    stop_resp = post_json("/api/stop", {})
    return {"start": start_resp, "stop": stop_resp}

def normalize(text):
    t = text.lower().strip()
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()

def strip_fillers(t):
    fillers = [
        "argo", "cargo", "are go", "ar go", "ago", "ergo", "please",
        "can you", "could you", "would you", "can", "you", "now",
        "just", "small", "step", "a little", "little", "bit"
    ]
    out = t
    for f in fillers:
        out = out.replace(f, " ")
    return re.sub(r"\s+", " ", out).strip()

def score_text(t, phrases):
    best = 0.0

    for phrase in phrases:
        if phrase in t:
            best = max(best, 1.0)

        # fuzzy phrase score
        best = max(best, difflib.SequenceMatcher(None, t, phrase).ratio())

        # fuzzy word score
        for word in t.split():
            for pword in phrase.split():
                best = max(best, difflib.SequenceMatcher(None, word, pword).ratio())

    return best

def score_face_command(t, info):
    words = t.split()
    best = 0.0
    for kw in info["keywords"]:
        if kw in t:
            best = max(best, 1.0)
        for word in words:
            best = max(best, difflib.SequenceMatcher(None, word, kw).ratio())
    return best

def parse_command(text):
    raw = normalize(text)
    t = strip_fillers(raw)

    # 1) Movement commands first
    best_move = None
    best_move_score = 0.0
    best_move_reply = ""

    for phrases, command, reply in MOVE_RULES:
        score = score_text(t, phrases)
        if score > best_move_score:
            best_move_score = score
            best_move = command
            best_move_reply = reply

    if best_move and best_move_score >= 0.76:
        return {
            "type": "move",
            "command": best_move,
            "reply": best_move_reply,
            "reason": f"Matched movement {best_move} score={best_move_score:.2f}",
            "raw": raw,
        }

    # 2) Conversational replies
    for phrases, mood, reply in REPLY_RULES:
        for phrase in phrases:
            if phrase in raw:
                return {
                    "type": "face",
                    "mood": mood,
                    "reply": reply,
                    "speak": True,
                    "reason": "Matched reply phrase",
                    "raw": raw,
                }

    # 3) Face/emotion commands
    best_face = None
    best_face_score = 0.0

    for name, info in FACE_COMMANDS.items():
        score = score_face_command(t, info)
        if score > best_face_score:
            best_face = name
            best_face_score = score

    if best_face and best_face_score >= 0.72:
        info = FACE_COMMANDS[best_face]
        return {
            "type": "face",
            "mood": info["mood"],
            "reply": info["reply"],
            "speak": True,
            "reason": f"Matched face {best_face} score={best_face_score:.2f}",
            "raw": raw,
        }

    return {
        "type": "face",
        "mood": "neutral",
        "reply": "I heard you, but I do not understand that command yet.",
        "speak": True,
        "reason": f"Unknown speech: {raw}",
        "raw": raw,
    }

def list_mics():
    print("\nAvailable microphones:")
    try:
        names = sr.Microphone.list_microphone_names()
        for i, name in enumerate(names):
            print(f"  {i}: {name}")
        if not names:
            print("  No microphones found.")
    except Exception as e:
        print("  Could not list microphones:", e)
    print()

def main():
    list_mics()

    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = False
    recognizer.energy_threshold = 300

    print("ARGO PUSH-TO-TALK VOICE CONTROL")
    print("Safe mode: one movement command = small pulse, then automatic stop.")
    print(f"Remote portal URL: {REMOTE_URL}")
    print(f"Movement step time: {STEP_SECONDS:.2f}s")
    print()
    print("Voice movement commands:")
    print("  move forward")
    print("  move backward")
    print("  turn left")
    print("  turn right")
    print("  reverse left")
    print("  reverse right")
    print("  stop")
    print()
    print("Face/speech commands:")
    print("  hello / happy / sad / angry / shocked / sleep")
    print("  what is your name / can you hear me")
    print()
    print("Keep argo_mobile_remote_v7_human_response.py running in Terminal 2.")
    print("Press Ctrl+C to stop.\n")

    with sr.Microphone(device_index=MIC_INDEX) as source:
        while True:
            try:
                input(f"Press ENTER, then speak for {RECORD_SECONDS:.1f} seconds...")
                print("Recording now...")
                audio = recognizer.record(source, duration=RECORD_SECONDS)

                print("Recognizing...")
                try:
                    text = recognizer.recognize_google(audio, language="en-IN")
                except Exception:
                    text = recognizer.recognize_google(audio, language="en-US")

                print("Heard:", text)
                result = parse_command(text)
                print("Parsed:", result["reason"])

                if result["type"] == "move":
                    # Speak/face first, then small movement
                    write_face("happy", result["reply"], True)
                    try:
                        api_resp = drive_step(result["command"])
                        print("Drive API:", api_resp)
                    except Exception as e:
                        print("Drive API error:", e)
                        write_face("sad", "I could not reach the drive server.", True)

                else:
                    write_face(result["mood"], result["reply"], result["speak"])

            except KeyboardInterrupt:
                print("\nStopped voice control.")
                try:
                    post_json("/api/stop", {})
                except Exception:
                    pass
                break
            except sr.UnknownValueError:
                print("Could not understand recording. Check mic volume or move closer.")
            except Exception as e:
                print("Voice control error:", e)
                time.sleep(1)

if __name__ == "__main__":
    main()
