# 🤖 ARGO — INTERACTIVE RASPBERRY PI ROVER WITH ROBOT ARM, VOICE CONTROL, CAMERA VISION, AND ANIMATED FACE

### Mobile-Controlled Talking Rover with 4-Wheel Drive, Servo Arm, Ultrasonic Sensing, Human Detection, LED Mood Ring, Speech Output, and Push-to-Talk Commands

![Python](https://img.shields.io/badge/Python-3.13+-blue)
![Raspberry Pi](https://img.shields.io/badge/Raspberry%20Pi-RobotController-red)
![Flask](https://img.shields.io/badge/Flask-MobileWebRemote-black)
![OpenCV](https://img.shields.io/badge/OpenCV-FaceDetection-green)
![Picamera2](https://img.shields.io/badge/Picamera2-CameraFeed-orange)
![Pygame](https://img.shields.io/badge/Pygame-AnimatedFace-purple)
![SpeechRecognition](https://img.shields.io/badge/SpeechRecognition-VoiceCommands-yellow)
![GPIO](https://img.shields.io/badge/GPIO-RoverControl-success)
![Status](https://img.shields.io/badge/Status-WorkingPrototype-success)

---

## 🧠 Project Overview

**ARGO** is a Raspberry Pi–based interactive rover robot that combines **mobility, sensing, speech, vision, robotic arm control, and expressive feedback** into one working prototype.

The robot can be controlled using a **mobile web portal**, respond through an **animated face and speaker**, detect nearby humans using a **camera**, measure distance using an **ultrasonic sensor**, and perform safe small rover movements using **push-to-talk voice commands**.

This is not just a basic car robot. ARGO is a small interactive robotic platform that integrates:

- 4-wheel rover movement
- robot arm servo control
- animated robot face
- NeoPixel LED mood ring
- speech output
- USB microphone voice input
- live camera feed
- face/person detection
- ultrasonic distance sensing
- mobile browser remote control
- API-based modular control
- safe small-step voice driving

---

# 🎯 Objective

The objective of this project is to build a **low-cost interactive rover robot** using Raspberry Pi and commonly available robotics components.

The system should be able to:

- move forward, backward, left, and right
- control a 4-servo robot arm
- show emotional expressions on a display
- change LED ring colours based on mood
- speak through a speaker
- listen to basic push-to-talk voice commands
- detect a human face/person through the camera
- measure distance using an ultrasonic sensor
- provide a phone-based control interface
- expose API endpoints for debugging and future expansion

---

# 🧩 Repository Name

## Recommended GitHub Repository Name

    argo-interactive-raspberry-pi-rover

## Full Project Title

    ARGO: Interactive Raspberry Pi Rover with Voice Control, Vision, Robot Arm, and Animated Face

## Short Description

    A Raspberry Pi powered mobile rover robot with web control, push-to-talk voice commands, camera-based human detection, ultrasonic sensing, robotic arm control, animated face display, speech output, and LED mood feedback.

---

# 🚀 Main Features

## ✅ 1. Mobile Web Remote

ARGO runs a Flask-based mobile web portal.

The phone connects to the Raspberry Pi using:

    http://<raspberry-pi-ip>:5000

The web interface includes tabs for:

- Drive
- Camera
- Face
- Speak
- Sensor
- Arm
- API Debug

---

## ✅ 2. Rover Movement

The rover supports:

- forward
- backward
- left
- right
- gentle left
- gentle right
- reverse left
- reverse right
- stop

The mobile remote uses hold-to-move behaviour:

    Hold button  → rover moves
    Release      → rover stops

A watchdog timer stops the motors if command updates stop arriving.

---

## ✅ 3. Robot Arm Control

ARGO includes a 4-servo robotic arm controlled through a PCA9685 servo driver.

| Arm Part | PCA9685 Channel |
|---|---:|
| Base | CH0 |
| Claw | CH1 |
| Left Elbow | CH2 |
| Right Elbow | CH3 |

The arm position is saved in a JSON state file so the robot can remember servo positions.

---

## ✅ 4. Animated Robot Face

ARGO has a Pygame-based animated face shown on the Raspberry Pi display.

Supported moods:

- happy
- angry
- sad
- neutral
- shocked
- idle / sleep
- bored

The face includes:

- animated eyes
- mood colours
- blinking
- talking mouth animation
- expression changes
- speech-triggered visual feedback

---

## ✅ 5. NeoPixel LED Mood Ring

A 16-LED NeoPixel ring provides mood lighting.

| Mood | LED Colour |
|---|---|
| Happy | Blue |
| Angry | Red |
| Sad | Cyan |
| Neutral | Green |
| Shocked | Orange |
| Idle / Sleep | Grey-white |
| Bored | Yellow |

Final LED data pin:

    GPIO10 / Raspberry Pi physical pin 19

---

## ✅ 6. Speech Output

ARGO speaks using:

    espeak-ng

Speech is used for:

- greeting
- face command responses
- voice command confirmation
- human detection greeting
- simple personality responses

Example responses:

    Hello. I am Argo.
    Moving forward.
    Yes. I can hear you.
    I am Argo, Aish's rover robot.

---

## ✅ 7. Push-to-Talk Voice Commands

ARGO uses a USB microphone and SpeechRecognition for push-to-talk voice control.

Supported face and speech commands:

- hello
- happy
- sad
- angry
- shocked
- sleep
- what is your name
- can you hear me

Supported rover movement commands:

- move forward
- move backward
- turn left
- turn right
- reverse left
- reverse right
- stop

For safety, voice movement is not continuous. Each movement command triggers only a small movement pulse and then stops automatically.

---

## ✅ 8. Camera Feed and Human Detection

ARGO uses a Raspberry Pi camera and OpenCV-based face detection.

Camera features:

- live MJPEG video stream
- face detection box
- person-detected status
- distance overlay
- camera start/stop from web portal

When ARGO detects a person nearby, it can automatically say:

    Hello. I see you.

---

## ✅ 9. Ultrasonic Distance Sensing

ARGO uses an HC-SR04 ultrasonic sensor to measure distance.

Used for:

- distance display in the mobile portal
- camera overlay
- safety awareness
- future obstacle avoidance

---

## ✅ 10. API Debug Interface

The web portal includes an API tab that shows backend responses.

This makes it easier to test:

- rover movement
- sensor reading
- camera status
- face commands
- human response mode
- arm movement

---

# 🧱 Hardware Components Used

## Main Controller

| Component | Purpose |
|---|---|
| Raspberry Pi 4 | Main robot controller |
| MicroSD card | Operating system and code storage |
| Power bank / USB-C adapter | Raspberry Pi power source |
| Raspberry Pi display | Shows animated robot face |
| Raspberry Pi camera | Camera feed and face/person detection |

---

## Rover Movement Hardware

| Component | Purpose |
|---|---|
| L298N motor driver | Controls DC wheel motors |
| 4 DC gear motors | Rover wheel movement |
| Li-ion battery pack | Motor power source |
| Jumper wires | GPIO and motor connections |

---

## Robot Arm Hardware

| Component | Purpose |
|---|---|
| PCA9685 servo driver | Controls multiple servos using I2C |
| 4 servo motors | Base, claw, left elbow, right elbow |
| XL4015 buck converter / 5V supply | Servo and LED power regulation |
| External 5V supply | Servo and LED power |

---

## Sensors and Interaction

| Component | Purpose |
|---|---|
| HC-SR04 ultrasonic sensor | Distance measurement |
| USB microphone | Voice command input |
| Bluetooth mini speaker | Speech output |
| NeoPixel / WS2812B LED ring | Mood lighting |

---

## Electrical Components

| Component | Purpose |
|---|---|
| 1kΩ resistor | Ultrasonic ECHO voltage divider |
| 2kΩ resistor | Ultrasonic ECHO voltage divider |
| Jumper wires | Electrical connections |
| Common ground wiring | Shared signal reference |

---

# 🔌 Pin Connections

## Raspberry Pi to L298N Motor Driver

| L298N Pin | Raspberry Pi GPIO | Raspberry Pi Physical Pin |
|---|---:|---:|
| IN1 | GPIO17 | Pin 11 |
| IN2 | GPIO27 | Pin 13 |
| IN3 | GPIO22 | Pin 15 |
| IN4 | GPIO23 | Pin 16 |
| GND | GND | Pin 6 or any GND pin |

---

## L298N to Rover Motors

Final side-pair wiring:

    OUT1 / OUT2 → right side motors
    OUT3 / OUT4 → left side motors

Detailed motor wiring:

    OUT1 → right front red + right back red
    OUT2 → right front black + right back black

    OUT3 → left front red + left back red
    OUT4 → left front black + left back black

If a wheel spins in the wrong direction, swap only that wheel’s red and black wires.

---

## Battery Pack to L298N

    Li-ion battery + → L298N 12V / VMS
    Li-ion battery - → L298N GND
    Pi GND           → L298N GND

Important:

    Battery positive does not go to Raspberry Pi 5V.
    Only ground is shared.

---

## Raspberry Pi to HC-SR04 Ultrasonic Sensor

| HC-SR04 Pin | Raspberry Pi Connection |
|---|---|
| VCC | Physical pin 4 / 5V |
| GND | Physical pin 39 / GND |
| TRIG | Physical pin 18 / GPIO24 |
| ECHO | Voltage divider to physical pin 22 / GPIO25 |

Voltage divider:

    HC-SR04 ECHO
         |
        1kΩ
         |
         +--------> Pi GPIO25 / physical pin 22
         |
        2kΩ
         |
        GND / physical pin 34

The voltage divider reduces the HC-SR04 ECHO signal from 5V to around 3.3V, which is safer for Raspberry Pi GPIO.

---

## Raspberry Pi to PCA9685 Servo Driver

| PCA9685 Pin | Raspberry Pi Connection |
|---|---|
| VCC | Physical pin 1 or 17 / 3.3V |
| GND | Physical pin 9 / GND |
| SDA | Physical pin 3 / GPIO2 |
| SCL | Physical pin 5 / GPIO3 |

Important:

    PCA9685 VCC = logic power
    PCA9685 V+  = servo power

---

## PCA9685 to Servos

| Servo | PCA9685 Channel |
|---|---:|
| Base servo | CH0 |
| Claw servo | CH1 |
| Left elbow servo | CH2 |
| Right elbow servo | CH3 |

Each servo uses:

    GND
    V+
    PWM signal

---

## XL4015 / 5V Supply to PCA9685 and LED Ring

    XL4015 OUT+ → PCA9685 V+
    XL4015 OUT- → PCA9685 GND

    XL4015 OUT+ → LED ring 5V
    XL4015 OUT- → LED ring GND

Always check with a multimeter before connecting electronics:

    XL4015 OUT+ to OUT- = 5.0V

---

## LED Ring to Raspberry Pi

    LED ring 5V  → XL4015 OUT+
    LED ring GND → XL4015 OUT-
    LED ring DIN → Raspberry Pi physical pin 19 / GPIO10

---

## Common Ground Rule

All grounds must be connected together:

    Pi GND
    L298N GND
    Battery -
    XL4015 OUT-
    PCA9685 GND
    LED GND
    Ultrasonic GND

But positive power lines stay separate:

    Pi power bank / adapter 5V → Raspberry Pi only
    Battery +                  → L298N motor supply
    XL4015 OUT+                → Servos and LED ring
    Pi 3.3V                    → PCA9685 logic VCC
    Pi 5V                      → HC-SR04 VCC

---

# ⚙️ Software Components

## Core Python Files

| File | Purpose |
|---|---|
| `robot_face.py` | Animated face, LED ring, speech output |
| `argo_mobile_remote_v7_human_response.py` | Flask web portal, rover, arm, camera, sensors |
| `argo_mic_push_to_talk_rover.py` | Push-to-talk voice control and small rover movements |
| `robot_arm_state.json` | Saved servo positions |
| `argo_face_command.json` | Shared command file for face/speech |

---

# 🧪 Libraries and Tools Used

## Python Libraries

    flask
    gpiozero
    RPi.GPIO
    adafruit_pca9685
    adafruit_blinka
    board
    busio
    neopixel
    pygame
    opencv-python / cv2
    picamera2
    SpeechRecognition
    urllib
    json
    threading
    subprocess
    pathlib
    time

---

## System Tools

    Raspberry Pi OS
    Python virtual environment
    espeak-ng
    PulseAudio / PipeWire
    SSH
    SCP
    raspi-config

---

# 🧠 System Architecture

ARGO works using three main programs running together.

---

## Terminal 1 — Robot Face

Run:

    cd ~
    sudo env DISPLAY=:0 XAUTHORITY=/home/aish/.Xauthority python3 robot_face.py

Responsibilities:

- animated face
- LED mood ring
- speech output
- watches face command JSON file

---

## Terminal 2 — Web Portal and Hardware Server

Run:

    cd ~
    sudo -E /home/aish/servoenv/bin/python3 argo_mobile_remote_v7_human_response.py

Responsibilities:

- mobile web portal
- rover movement
- robot arm control
- ultrasonic distance
- camera stream
- human detection
- API routes

Phone portal:

    http://<raspberry-pi-ip>:5000

Example:

    http://192.168.0.211:5000

---

## Terminal 3 — Voice Control

Run:

    cd ~
    sudo -E /home/aish/servoenv/bin/python3 argo_mic_push_to_talk_rover.py

Responsibilities:

- microphone recording
- speech recognition
- voice command parsing
- small rover movement through API
- face/speech command writing

Optional smaller voice movement:

    sudo -E ARGO_STEP_SECONDS=0.18 /home/aish/servoenv/bin/python3 argo_mic_push_to_talk_rover.py

---

# 🌐 API Endpoints

The Flask server exposes API routes for hardware control and debugging.

    /api/drive
    /api/stop
    /api/status
    /api/distance
    /api/arm/move
    /api/arm/release
    /api/face
    /api/speak
    /api/camera/start
    /api/camera/stop
    /api/camera/status
    /api/human_response
    /video_feed

The voice controller sends local HTTP requests to:

    http://127.0.0.1:5000

The phone connects using the Raspberry Pi network IP:

    http://<raspberry-pi-ip>:5000

---

# 🧠 How the System Works

## Rover Movement Flow

    Phone button / voice command
            ↓
    Flask API
            ↓
    Raspberry Pi GPIO
            ↓
    L298N motor driver
            ↓
    DC motors
            ↓
    Rover moves

---

## Robot Arm Flow

    Phone arm button
            ↓
    Flask API
            ↓
    I2C command from Pi
            ↓
    PCA9685 servo driver
            ↓
    Servo pulse update
            ↓
    Arm joint moves

---

## Face and Speech Flow

    Phone / camera / voice command
            ↓
    argo_face_command.json
            ↓
    robot_face.py
            ↓
    Pygame face update
    NeoPixel mood update
    espeak-ng speech output

---

## Camera Human Detection Flow

    Pi camera
            ↓
    Picamera2 frame capture
            ↓
    OpenCV face detection
            ↓
    Flask video stream
            ↓
    Phone camera tab
            ↓
    Optional greeting: "Hello. I see you."

---

# 🛡️ Safety Features

## Rover Safety

- Voice movement is small-step only.
- Movement automatically stops after a short duration.
- Backend watchdog stops motors if commands stop.
- Manual STOP button is available in the portal.

---

## Servo Safety

- Servo pulse range is clamped.
- Arm state is saved.
- Individual servo release buttons are available.
- Release all servos button is available.

---

## Electrical Safety

- Raspberry Pi is powered separately.
- Motors use separate battery power.
- Servos and LED use external regulated 5V power.
- All grounds are common.
- Battery positive is never connected to Pi 5V.
- HC-SR04 ECHO is reduced using a voltage divider.
- XL4015 output must be checked with a multimeter before connecting servos or LED.

---

# 📁 Suggested GitHub Repository Structure

    argo-interactive-raspberry-pi-rover/
    │
    ├── README.md
    │
    ├── src/
    │   ├── robot_face.py
    │   ├── argo_mobile_remote_v7_human_response.py
    │   └── argo_mic_push_to_talk_rover.py
    │
    ├── config/
    │   ├── robot_arm_state.json
    │   └── argo_face_command.json
    │
    ├── docs/
    │   ├── wiring_diagram.jpg
    │   ├── hardware_components.md
    │   ├── pin_connections.md
    │   └── run_commands.md
    │
    ├── images/
    │   ├── argo_rover.jpg
    │   ├── argo_arm.jpg
    │   ├── argo_face.jpg
    │   └── argo_mobile_portal.jpg
    │
    └── requirements.txt

---

# 📦 Suggested requirements.txt

    flask
    gpiozero
    RPi.GPIO
    adafruit-circuitpython-pca9685
    adafruit-blinka
    adafruit-circuitpython-neopixel
    pygame
    SpeechRecognition
    opencv-python
    picamera2

Note: some packages such as `picamera2`, `RPi.GPIO`, and OpenCV may be better installed through Raspberry Pi OS packages instead of pip.

---

# ▶️ Running the Project

## 1. Start Robot Face

    cd ~
    sudo env DISPLAY=:0 XAUTHORITY=/home/aish/.Xauthority python3 robot_face.py

---

## 2. Start Mobile Portal

    cd ~
    sudo -E /home/aish/servoenv/bin/python3 argo_mobile_remote_v7_human_response.py

Open from phone:

    http://<raspberry-pi-ip>:5000

---

## 3. Start Voice Control

    cd ~
    sudo -E /home/aish/servoenv/bin/python3 argo_mic_push_to_talk_rover.py

Optional smaller movement step:

    sudo -E ARGO_STEP_SECONDS=0.18 /home/aish/servoenv/bin/python3 argo_mic_push_to_talk_rover.py

---

# 🧪 Tested Voice Commands

## Rover Commands

    move forward
    move backward
    turn left
    turn right
    reverse left
    reverse right
    stop

---

## Face and Speech Commands

    hello
    happy
    sad
    angry
    shocked
    sleep
    what is your name
    can you hear me

---

# 🧠 Component Explanation

## Raspberry Pi

The Raspberry Pi is the main brain of ARGO.

It runs:

- web server
- rover GPIO control
- servo arm control
- camera processing
- animated face
- speech output
- voice recognition script

---

## L298N Motor Driver

The L298N allows the Raspberry Pi to control DC motors safely.

The Pi GPIO pins only send small control signals. The L298N uses those signals to switch the motor battery power to the motors.

Main pins:

| Pin | Purpose |
|---|---|
| IN1-IN4 | Direction control signals from Raspberry Pi |
| OUT1-OUT4 | Motor output terminals |
| 12V / VMS | Motor battery positive |
| GND | Battery negative and common ground |
| ENA / ENB | Motor channel enable pins |

---

## PCA9685 Servo Driver

The PCA9685 controls multiple servos using I2C.

Main pins:

| Pin | Purpose |
|---|---|
| VCC | Logic power |
| GND | Ground |
| SDA | I2C data |
| SCL | I2C clock |
| V+ | Servo power input |
| CH0-CH15 | Servo output channels |

---

## HC-SR04 Ultrasonic Sensor

The HC-SR04 measures distance using sound pulses.

Main pins:

| Pin | Purpose |
|---|---|
| VCC | 5V power |
| GND | Ground |
| TRIG | Trigger pulse from Pi |
| ECHO | Return pulse to Pi through voltage divider |

---

## XL4015 Buck Converter

The XL4015 reduces a higher DC voltage to a stable lower voltage.

Main pins:

| Pin | Purpose |
|---|---|
| IN+ | Input positive |
| IN- | Input negative |
| OUT+ | Regulated output positive |
| OUT- | Regulated output ground |

Used for powering:

- servos
- LED ring

---

## NeoPixel LED Ring

The LED ring gives ARGO mood lighting.

Main pins:

| Pin | Purpose |
|---|---|
| 5V | LED power |
| GND | Ground |
| DIN | Data input from Raspberry Pi |

---

## USB Microphone

The USB microphone is used for push-to-talk voice commands.

It is used by:

    argo_mic_push_to_talk_rover.py

---

## Bluetooth Speaker

The Bluetooth speaker is used for ARGO's voice output.

It plays speech generated by:

    espeak-ng

---

## Raspberry Pi Camera

The camera provides live video and face/person detection.

It is used by:

- Picamera2
- OpenCV
- Flask video streaming

---

# 🧠 Novelty of the Work

## What is not novel

This project is not novel just because it uses:

- Raspberry Pi
- Flask
- L298N
- PCA9685
- OpenCV
- ultrasonic sensor

These are common robotics components.

---

## What is valuable in this project

The value is in the integration of multiple robotics subsystems into one working robot:

- mobile web control
- physical rover movement
- robot arm movement
- animated expressive face
- LED mood ring
- speech output
- voice command input
- camera feed
- person detection
- ultrasonic sensing
- safe API-based control
- modular Python architecture

This is not just a basic car robot. It is a complete interactive rover platform.

---

# 🌍 Real-World Usefulness

ARGO can act as a base platform for:

- educational robotics
- human-robot interaction experiments
- remote-controlled inspection rover
- voice-controlled robot assistant
- robotics learning platform
- future autonomous navigation
- camera-based monitoring robot
- ROS2 integration experiments

---

# ⚠️ Limitations

- Voice control is push-to-talk, not always-listening.
- Face detection does not identify specific people yet.
- Rover does not have autonomous navigation yet.
- L298N is inefficient compared to newer motor drivers.
- No PWM speed control is currently used because ENA/ENB jumpers are ON.
- Camera detection is basic Haar-cascade face detection.
- Power system needs careful handling because motors, servos, LEDs, and Pi use different power rails.

---

# 🚀 Future Improvements

## 1. Face Recognition

Add identity recognition so ARGO can say:

    Hello Aish.
    Unknown person detected.

---

## 2. Better Voice System

Replace online recognition with offline recognition such as:

- Vosk
- Whisper
- Porcupine wake word

---

## 3. Speed Control

Remove ENA/ENB jumpers and use PWM for speed control.

---

## 4. Better Motor Driver

Replace L298N with a more efficient motor driver such as:

- TB6612FNG
- BTS7960

---

## 5. Autonomous Obstacle Avoidance

Use ultrasonic sensor and camera to prevent collisions.

---

## 6. ROS2 Integration

Convert rover, arm, camera, and sensor modules into ROS2 nodes.

---

## 7. Improved Power System

Add:

- fuses
- proper BMS
- separate regulators
- battery monitor
- power switch
- emergency stop

---

# ✅ Final Summary

ARGO is a working Raspberry Pi–based interactive robot that combines:

- 4-wheel rover movement
- robot arm control
- mobile web portal
- animated face
- LED mood ring
- speech output
- USB microphone voice commands
- camera feed
- face/person detection
- ultrasonic distance sensing
- API debugging
- safe small-step voice driving

The project demonstrates how multiple robotics modules can be integrated into a single low-cost interactive rover platform.

ARGO is a strong foundation for future development into a more advanced robot assistant, ROS2 robot, or autonomous mobile manipulator.
