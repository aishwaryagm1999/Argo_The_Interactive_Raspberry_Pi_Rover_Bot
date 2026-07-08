#!/usr/bin/env python3
import os
import sys
import math
import time
import random
import json
import select
import tty
import termios
import subprocess
import warnings
import signal
import atexit

# Hide pygame message and harmless NEON warning
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
warnings.filterwarnings(
    "ignore",
    message="Your system is neon capable.*",
    category=RuntimeWarning,
)

import pygame

# ============================================================
# ARGO ROBOT FACE - LED RESTORED VERSION
#
# LED setup kept from your working code:
# board.D10 = GPIO10 / physical pin 19
# NUM_LEDS = 16
# brightness = 0.06
# pixel_order = neopixel.GRB
#
# Run display + LED:
# sudo env DISPLAY=:0 XAUTHORITY=/home/aish/.Xauthority python3 robot_face.py
#
# Controls:
# H = speak phrase for current expression
# L = resend current LED colour
# T = LED test
#
# 1 / S = happy      LED blue
# 2 / A = anger      LED red
# 3 / C = sad        LED cyan
# 4 / N = neutral    LED green
# 5 / O = shocked    LED orange
# 6 / I = idle/sleep LED grey-white
# 7 / R = bored      LED yellow
#
# B = blink
# M = mute/unmute tiny sounds
# Q = quit safely
# ============================================================


# ------------------------------------------------------------
# LED RING SETUP
# ------------------------------------------------------------

LED_OK = False
LED_ERROR = ""
pixels = None
CURRENT_LED_MOOD = None

LED_PIN_TEXT = "GPIO10 / physical pin 19"
NUM_LEDS = 16

# RGB values. neopixel converts using pixel_order=GRB.
LED_MOODS = {
    "happy":   (0, 0, 255),      # blue
    "anger":   (255, 0, 0),      # red
    "sad":     (0, 255, 255),    # cyan
    "neutral": (0, 255, 0),      # green
    "shocked": (255, 80, 0),     # orange
    "idle":    (80, 80, 80),     # grey-white
    "bored":   (255, 180, 0),    # yellow
    "off":     (0, 0, 0),
}


def try_init_led_ring():
    """
    Restored close to your original working LED init.
    No root pre-check, no early disable.
    It simply tries board.D10 like your working code.
    """
    global LED_OK, LED_ERROR, pixels

    try:
        import board
        import neopixel

        LED_PIN = board.D10  # GPIO10 / physical pin 19

        pixels = neopixel.NeoPixel(
            LED_PIN,
            NUM_LEDS,
            brightness=0.06,
            auto_write=False,
            pixel_order=neopixel.GRB,
        )

        LED_OK = True
        LED_ERROR = ""
        print("LED ring enabled using original setup: board.D10 / GPIO10 / physical pin 19")

    except Exception as e:
        LED_OK = False
        LED_ERROR = str(e)
        pixels = None
        print("LED ring disabled:", LED_ERROR)


def set_led_mood(mood, force=False):
    """
    Static one-colour-per-expression LED.
    No pulsing. No rainbow. No per-frame LED update.
    """
    global CURRENT_LED_MOOD

    if not LED_OK or pixels is None:
        return False

    if not force and mood == CURRENT_LED_MOOD:
        return True

    color = LED_MOODS.get(mood, LED_MOODS["idle"])

    try:
        pixels.fill(color)
        pixels.show()
        CURRENT_LED_MOOD = mood
        print(f"LED mood: {mood} -> {color}")
        return True
    except Exception as e:
        print("LED update failed:", e)
        return False


def clear_led_ring():
    """
    Do not deinit the strip. Just send black a few times.
    """
    global CURRENT_LED_MOOD

    if not LED_OK or pixels is None:
        return

    try:
        for _ in range(5):
            pixels.fill((0, 0, 0))
            pixels.show()
            time.sleep(0.05)

        CURRENT_LED_MOOD = "off"

    except Exception:
        pass


def led_test():
    """
    Press T to run this.
    If only 1-2 LEDs light here, wiring/data side is the issue.
    """
    if not LED_OK or pixels is None:
        print("LED test failed: LED not active. Run with sudo and check GPIO10.")
        return

    tests = [
        ("RED", (255, 0, 0)),
        ("GREEN", (0, 255, 0)),
        ("BLUE", (0, 0, 255)),
        ("WHITE", (80, 80, 80)),
        ("OFF", (0, 0, 0)),
    ]

    print("Starting LED full-ring test...")
    for name, color in tests:
        print(name, color)
        pixels.fill(color)
        pixels.show()
        time.sleep(1.2)

    print("Starting LED one-by-one test...")
    for i in range(NUM_LEDS):
        pixels.fill((0, 0, 0))
        pixels[i] = (0, 0, 255)
        pixels.show()
        print("LED index", i)
        time.sleep(0.25)

    pixels.fill((0, 0, 0))
    pixels.show()
    time.sleep(0.2)
    print("LED test complete.")


# ------------------------------------------------------------
# SOUND
# ------------------------------------------------------------

SOUND_ON = True
SOUND_PROC = None
LAST_SOUND_TIME = 0

AUDIO_USER = "aish"
AUDIO_RUNTIME = "/run/user/1000"
AUDIO_PULSE = "unix:/run/user/1000/pulse/native"

SPEECH_LINES = {
    "happy": "Hello! Argo is happy and ready.",
    "anger": "Warning. Argo is annoyed, but still under control.",
    "sad": "I feel a little sad, but I am still here.",
    "neutral": "Argo online. Awaiting command.",
    "shocked": "Whoa! That surprised me.",
    "idle": "Mmm. I was sleeping. Now I am awake.",
    "bored": "Finally. Something interesting.",
}


def run_espeak(text, amplitude="160"):
    """
    Run espeak-ng.
    If the program is run with sudo for LEDs, audio is launched as user aish.
    """
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd = [
            "sudo", "-u", AUDIO_USER,
            "env",
            f"XDG_RUNTIME_DIR={AUDIO_RUNTIME}",
            f"PULSE_SERVER={AUDIO_PULSE}",
            "espeak-ng",
            "-v", "en-gb+m4",
            "-s", "145",
            "-p", "65",
            "-a", str(amplitude),
            text,
        ]
    else:
        cmd = [
            "espeak-ng",
            "-v", "en-gb+m4",
            "-s", "145",
            "-p", "65",
            "-a", str(amplitude),
            text,
        ]

    return subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def tiny_sound(kind):
    global SOUND_PROC, LAST_SOUND_TIME

    if not SOUND_ON:
        return

    now = time.time()

    if now - LAST_SOUND_TIME < 0.8:
        return

    if SOUND_PROC is not None and SOUND_PROC.poll() is None:
        return

    phrases = {
        "happy": "beep beep",
        "anger": "warning",
        "sad": "oh no",
        "neutral": "ready",
        "shocked": "whoa",
        "idle": "sleep mode",
        "bored": "hmm",
        "blink": "tick",
    }

    try:
        SOUND_PROC = run_espeak(". . " + phrases.get(kind, "beep"), amplitude="80")
        LAST_SOUND_TIME = now
    except Exception as e:
        print("tiny sound failed:", e)


# ------------------------------------------------------------
# PYGAME SETUP
# ------------------------------------------------------------

try_init_led_ring()

pygame.init()

WIDTH = 800
HEIGHT = 480

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Argo Robot Face")
clock = pygame.time.Clock()


# ------------------------------------------------------------
# COLORS
# ------------------------------------------------------------

BLACK = (0, 0, 0)
DARK = (2, 6, 12)
INNER = (9, 20, 32)
WHITE = (240, 250, 255)
SOFT = (180, 220, 235)

BLUE = (65, 190, 255)
CYAN = (90, 240, 255)
GREEN = (70, 255, 165)
YELLOW = (255, 220, 90)
ORANGE = (255, 145, 70)
RED = (255, 60, 60)
PINK = (255, 90, 160)
GREY = (130, 140, 145)

MOOD_COLOR = {
    "happy": BLUE,
    "anger": RED,
    "sad": CYAN,
    "neutral": GREEN,
    "shocked": ORANGE,
    "idle": GREY,
    "bored": YELLOW,
}


# ------------------------------------------------------------
# TERMINAL KEYBOARD FROM SSH
# ------------------------------------------------------------

USE_TERMIOS = sys.stdin.isatty()
old_terminal_settings = None


def setup_keyboard():
    global old_terminal_settings

    if USE_TERMIOS:
        fd = sys.stdin.fileno()
        old_terminal_settings = termios.tcgetattr(fd)
        tty.setcbreak(fd)


def restore_keyboard():
    if USE_TERMIOS and old_terminal_settings is not None:
        try:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_terminal_settings)
        except Exception:
            pass


def ssh_key_available():
    if not USE_TERMIOS:
        return False
    return select.select([sys.stdin], [], [], 0)[0]


def read_ssh_key():
    if ssh_key_available():
        return sys.stdin.read(1).lower()
    return None


# ------------------------------------------------------------
# BASIC DRAW HELPERS
# ------------------------------------------------------------

def scale_color(color, factor):
    r, g, b = color
    return (
        max(0, min(255, int(r * factor))),
        max(0, min(255, int(g * factor))),
        max(0, min(255, int(b * factor))),
    )


def mix(c1, c2, t):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def rounded_rect(x, y, w, h, color, radius=30, width=0):
    pygame.draw.rect(screen, color, (x, y, w, h), width=width, border_radius=radius)


def draw_name_tag(text="ARGO", color=CYAN):
    font = pygame.font.SysFont(None, 34)
    label = font.render(text, True, color)
    screen.blit(label, (WIDTH // 2 - label.get_width() // 2, 35))


def draw_background_glow(t, mood_color=BLUE):
    screen.fill(BLACK)
    pygame.draw.rect(screen, DARK, (0, 0, WIDTH, HEIGHT))

    glow = scale_color(mood_color, 0.28)

    for y in range(50, HEIGHT, 90):
        pygame.draw.line(screen, (8, 28, 44), (70, y), (WIDTH - 70, y), 1)

    scan_y = int((t * 24) % HEIGHT)
    pygame.draw.line(screen, scale_color(mood_color, 0.18), (0, scan_y), (WIDTH, scan_y), 1)

    pygame.draw.circle(screen, (5, 25, 40), (WIDTH // 2, HEIGHT // 2), 270, 2)
    pygame.draw.circle(screen, glow, (WIDTH // 2, HEIGHT // 2), 210, 2)

    pygame.draw.line(screen, glow, (35, 35), (120, 35), 2)
    pygame.draw.line(screen, glow, (35, 35), (35, 95), 2)
    pygame.draw.line(screen, glow, (WIDTH - 35, 35), (WIDTH - 120, 35), 2)
    pygame.draw.line(screen, glow, (WIDTH - 35, 35), (WIDTH - 35, 95), 2)
    pygame.draw.line(screen, glow, (35, HEIGHT - 35), (120, HEIGHT - 35), 2)
    pygame.draw.line(screen, glow, (35, HEIGHT - 35), (35, HEIGHT - 95), 2)
    pygame.draw.line(screen, glow, (WIDTH - 35, HEIGHT - 35), (WIDTH - 120, HEIGHT - 35), 2)
    pygame.draw.line(screen, glow, (WIDTH - 35, HEIGHT - 35), (WIDTH - 35, HEIGHT - 95), 2)


# ------------------------------------------------------------
# EYES
# ------------------------------------------------------------

def draw_eye_glow(x, y, w, h, color):
    rounded_rect(x - 10, y - 10, w + 20, h + 20, scale_color(color, 0.18), radius=40)


def eye_panel(x, y, w, h, color=BLUE, t=0, pupil_shift=0, open_ratio=1.0, pupil_y=0):
    bob = int(math.sin(t * 1.6) * 2)
    y = y + bob

    draw_eye_glow(x, y, w, h, color)
    rounded_rect(x, y, w, h, color, radius=36)

    # coloured glass instead of black only
    rounded_rect(x + 8, y + 8, w - 16, h - 16, mix(INNER, color, 0.16), radius=28)
    rounded_rect(x + 14, y + h // 2, w - 28, h // 2 - 14, mix(INNER, color, 0.08), radius=18)

    # eyelids
    lid = int((1.0 - open_ratio) * h * 0.55)
    if lid > 0:
        rounded_rect(x + 8, y + 8, w - 16, lid + 12, color, radius=26)
        rounded_rect(x + 8, y + h - lid - 20, w - 16, lid + 12, color, radius=26)

    if open_ratio > 0.2:
        px = x + w // 2 + int(pupil_shift)
        py = y + h // 2 + int(math.sin(t * 1.4) * 2) + int(pupil_y)

        # iris + pupil
        pygame.draw.ellipse(screen, scale_color(color, 0.25), (px - 36, py - 40, 72, 80))
        pygame.draw.ellipse(screen, scale_color(color, 0.70), (px - 28, py - 32, 56, 66))
        pygame.draw.ellipse(screen, mix(color, WHITE, 0.35), (px - 19, py - 25, 38, 50))
        pygame.draw.ellipse(screen, (2, 7, 12), (px - 9, py - 20, 18, 40))
        pygame.draw.circle(screen, WHITE, (px + 12, py - 18), 5)
        pygame.draw.circle(screen, SOFT, (px - 10, py + 13), 3)

    rounded_rect(x + 22, y + 18, w // 3, h // 5, scale_color(WHITE, 0.65), radius=16)


def closed_eye(x, y, w, h, color=BLUE):
    pygame.draw.line(screen, color, (x, y + h // 2), (x + w, y + h // 2), 12)
    pygame.draw.line(screen, WHITE, (x + 25, y + h // 2 - 8), (x + 55, y + h // 2 - 8), 4)


def sleeping_eye(x, y, w, h, color=GREY, t=0):
    bob = int(math.sin(t * 1.0) * 2)
    pygame.draw.arc(screen, color, (x, y + bob, w, h), math.radians(15), math.radians(165), 10)
    pygame.draw.arc(screen, scale_color(WHITE, 0.5), (x + 18, y + bob - 5, w - 35, h), math.radians(20), math.radians(150), 3)


def sad_eyes(t):
    # Sad: inner brows raised, pupils down
    eye_panel(170, 120, 135, 105, CYAN, t, pupil_shift=math.sin(t * 0.5) * 2, open_ratio=0.68, pupil_y=8)
    eye_panel(495, 120, 135, 105, CYAN, t, pupil_shift=math.sin(t * 0.5) * 2, open_ratio=0.68, pupil_y=8)
    pygame.draw.line(screen, CYAN, (170, 124), (305, 100), 6)
    pygame.draw.line(screen, CYAN, (495, 100), (630, 124), 6)


def bored_eyes(t):
    eye_panel(170, 120, 135, 100, YELLOW, t, pupil_shift=-5, open_ratio=0.45, pupil_y=6)
    eye_panel(495, 120, 135, 100, YELLOW, t, pupil_shift=-5, open_ratio=0.45, pupil_y=6)
    pygame.draw.line(screen, YELLOW, (174, 105), (304, 106), 5)
    pygame.draw.line(screen, YELLOW, (496, 106), (626, 105), 5)


def angry_eyes(t):
    shake = int(math.sin(t * 12) * 2)

    pygame.draw.polygon(screen, RED, [
        (165 + shake, 120),
        (310 + shake, 100),
        (300 + shake, 205),
        (175 + shake, 215),
    ])
    pygame.draw.polygon(screen, RED, [
        (490 - shake, 100),
        (635 - shake, 120),
        (625 - shake, 215),
        (500 - shake, 205),
    ])

    pygame.draw.polygon(screen, mix(INNER, RED, 0.16), [
        (182 + shake, 132),
        (292 + shake, 116),
        (287 + shake, 194),
        (190 + shake, 198),
    ])
    pygame.draw.polygon(screen, mix(INNER, RED, 0.16), [
        (508 - shake, 116),
        (618 - shake, 132),
        (610 - shake, 198),
        (513 - shake, 194),
    ])

    pygame.draw.ellipse(screen, scale_color(RED, 0.60), (214 + shake, 136, 50, 55))
    pygame.draw.ellipse(screen, scale_color(RED, 0.60), (536 - shake, 136, 50, 55))
    pygame.draw.ellipse(screen, WHITE, (226 + shake, 145, 26, 34))
    pygame.draw.ellipse(screen, WHITE, (548 - shake, 145, 26, 34))
    pygame.draw.ellipse(screen, (2, 7, 12), (235 + shake, 150, 10, 24))
    pygame.draw.ellipse(screen, (2, 7, 12), (557 - shake, 150, 10, 24))

    # Angry: inner sides lower
    pygame.draw.line(screen, RED, (150, 78), (320, 116), 8)
    pygame.draw.line(screen, RED, (480, 116), (650, 78), 8)


# ------------------------------------------------------------
# MOUTHS
# ------------------------------------------------------------

def draw_smile(color=BLUE, t=0):
    rect = pygame.Rect(285, 268, 230, 120)
    pygame.draw.arc(screen, color, rect, math.radians(200), math.radians(340), 12)

    cheek_pulse = 8 + int(2 * math.sin(t * 2.0))
    pygame.draw.circle(screen, PINK, (250, 320), cheek_pulse)
    pygame.draw.circle(screen, PINK, (550, 320), cheek_pulse)


def draw_flat_mouth(color=GREEN, t=0):
    w = 160 + int(math.sin(t * 1.2) * 6)
    rounded_rect(WIDTH // 2 - w // 2, 335, w, 10, color, radius=8)


def draw_frown(color=CYAN, t=0):
    rect = pygame.Rect(295, 315, 210, 100)
    pygame.draw.arc(screen, color, rect, math.radians(20), math.radians(160), 12)


def draw_angry_mouth(color=RED, t=0):
    shake = int(math.sin(t * 12) * 2)
    pygame.draw.line(screen, color, (325 + shake, 344), (475 + shake, 336), 10)
    pygame.draw.line(screen, scale_color(color, 0.45), (330 + shake, 356), (468 + shake, 350), 4)


def draw_bored_mouth(color=YELLOW, t=0):
    rounded_rect(WIDTH // 2 - 65, 335, 130, 8, color, radius=6)


def draw_surprised_mouth(color=ORANGE, t=0):
    size = 1.0 + 0.04 * math.sin(t * 4.0)
    w = int(80 * size)
    h = int(92 * size)
    pygame.draw.ellipse(screen, color, (WIDTH // 2 - w // 2, 335 - h // 2, w, h), 10)
    pygame.draw.ellipse(screen, INNER, (WIDTH // 2 - w // 2 + 9, 335 - h // 2 + 9, w - 18, h - 18))


def phoneme_from_char(ch):
    ch = ch.lower()

    if ch in "bmp":
        return "closed"
    if ch in "fv":
        return "narrow"
    if ch in "oquw":
        return "round"
    if ch in "ae":
        return "wide"
    if ch in "iy":
        return "smile"
    if ch in "tdkgcjxszrlnh":
        return "open"
    if ch in ".,!?;: ":
        return "rest"

    return "open"


def build_phonemes(text):
    seq = []
    for ch in text:
        shape = phoneme_from_char(ch)
        repeat = 2 if shape != "rest" else 1
        seq.extend([shape] * repeat)

        if ch in " .,!?:;":
            seq.append("rest")

    return seq or ["rest", "open", "rest"]


def draw_talking_mouth(mood, shape, t):
    color = MOOD_COLOR.get(mood, BLUE)
    y = 340

    def mouth_panel(w, h, radius=18):
        x = WIDTH // 2 - w // 2
        yy = y - h // 2
        rounded_rect(x, yy, w, h, color, radius=radius)
        rounded_rect(x + 7, yy + 6, w - 14, max(6, h - 12), mix(INNER, color, 0.10), radius=max(8, radius - 5))
        return x, yy, w, h

    if shape == "rest":
        rounded_rect(348, y - 5, 104, 10, color, radius=6)
        return

    if shape == "closed":
        rounded_rect(330, y - 8, 140, 16, color, radius=8)
        pygame.draw.line(screen, SOFT, (350, y - 2), (450, y - 2), 2)
        return

    if shape == "narrow":
        x, yy, w, h = mouth_panel(150, 26, 12)
        rounded_rect(x + 18, yy + 10, w - 36, 6, mix(color, WHITE, 0.30), radius=4)
        return

    if shape == "round":
        w, h = (78, 82)
        if mood == "shocked":
            w, h = (92, 105)
        x = WIDTH // 2 - w // 2
        yy = y - h // 2
        pygame.draw.ellipse(screen, color, (x, yy, w, h), 8)
        pygame.draw.ellipse(screen, mix(INNER, color, 0.10), (x + 9, yy + 9, w - 18, h - 18))
        pygame.draw.ellipse(screen, (255, 120, 150), (x + 22, yy + h // 2, max(12, w - 44), max(10, h // 3)))
        return

    if shape == "wide":
        x, yy, w, h = mouth_panel(185, 45, 18)
        pygame.draw.ellipse(screen, (255, 120, 150), (x + w // 4, yy + h // 2, w // 2, h // 3))
        pygame.draw.arc(screen, SOFT, (x + 20, yy + 8, w - 40, h - 12), math.radians(190), math.radians(350), 2)
        return

    if shape == "smile":
        x, yy, w, h = mouth_panel(165, 34, 18)
        pygame.draw.arc(screen, SOFT, (x + 20, yy + 4, w - 40, h - 10), math.radians(200), math.radians(340), 2)
        if mood == "happy":
            pygame.draw.circle(screen, PINK, (250, 323), 9)
            pygame.draw.circle(screen, PINK, (550, 323), 9)
        return

    # open
    x, yy, w, h = mouth_panel(145, 56, 18)
    pygame.draw.ellipse(screen, (255, 120, 150), (x + w // 4, yy + h // 2, w // 2, max(10, h // 3)))
    pygame.draw.arc(screen, SOFT, (x + 18, yy + 8, w - 36, h - 16), math.radians(190), math.radians(350), 2)


# ------------------------------------------------------------
# FACES
# ------------------------------------------------------------

def draw_face(mode, t, phoneme=None, speaking=False, blink=False):
    color = MOOD_COLOR.get(mode, BLUE)

    draw_background_glow(t, color)

    title = f"ARGO: {mode.upper()}"
    if mode == "idle":
        title = "ARGO: SLEEP MODE"
    if speaking:
        title += "  |  TALKING"

    draw_name_tag(title, color)

    if blink and mode != "idle":
        closed_eye(180, 120, 125, 100, color)
        closed_eye(495, 120, 125, 100, color)
    else:
        if mode == "happy":
            pupil = math.sin(t * 1.4) * 7
            eye_panel(170, 105, 135, 120, BLUE, t, pupil_shift=pupil)
            eye_panel(495, 105, 135, 120, BLUE, t, pupil_shift=pupil)

        elif mode == "anger":
            angry_eyes(t)

        elif mode == "sad":
            sad_eyes(t)

        elif mode == "neutral":
            pupil = math.sin(t * 0.8) * 4
            eye_panel(170, 115, 135, 95, GREEN, t, pupil_shift=pupil, open_ratio=0.9)
            eye_panel(495, 115, 135, 95, GREEN, t, pupil_shift=pupil, open_ratio=0.9)

        elif mode == "shocked":
            scale = 1.0 + 0.03 * math.sin(t * 4.0)
            w = int(155 * scale)
            h = int(140 * scale)
            eye_panel(150, 88, w, h, ORANGE, t)
            eye_panel(495, 88, w, h, ORANGE, t)

            font = pygame.font.SysFont(None, 60)
            mark = font.render("!", True, ORANGE)
            screen.blit(mark, (250, 250))
            screen.blit(mark, (530, 250))

        elif mode == "idle":
            breathing = int(math.sin(t * 1.0) * 4)
            sleeping_eye(180, 130 + breathing, 125, 70, GREY, t)
            sleeping_eye(495, 130 + breathing, 125, 70, GREY, t)

        elif mode == "bored":
            bored_eyes(t)

    if phoneme is None:
        if mode == "happy":
            draw_smile(BLUE, t)

            for i in range(5):
                x = 150 + i * 110
                y = 395 + int(math.sin(t * 1.5 + i) * 8)
                pygame.draw.circle(screen, scale_color(BLUE, 0.75), (x, y), 3)

        elif mode == "anger":
            draw_angry_mouth(RED, t)

        elif mode == "sad":
            draw_frown(CYAN, t)
            tear_y = 250 + int((t * 25) % 55)
            pygame.draw.circle(screen, CYAN, (295, tear_y), 6)
            pygame.draw.circle(screen, CYAN, (505, tear_y + 12), 6)

        elif mode == "neutral":
            draw_flat_mouth(GREEN, t)

        elif mode == "shocked":
            draw_surprised_mouth(ORANGE, t)

        elif mode == "idle":
            breathing = int(math.sin(t * 1.0) * 4)
            pygame.draw.arc(screen, GREY, (365, 315 + breathing, 70, 45), math.radians(20), math.radians(160), 6)

            font1 = pygame.font.SysFont(None, 34)
            font2 = pygame.font.SysFont(None, 46)
            z1 = font1.render("z", True, scale_color(WHITE, 0.55))
            z2 = font2.render("Z", True, scale_color(WHITE, 0.65))
            float_y = int(math.sin(t * 1.5) * 8)
            screen.blit(z1, (550, 255 + float_y))
            screen.blit(z2, (590, 220 + float_y))

        elif mode == "bored":
            draw_bored_mouth(YELLOW, t)
            pygame.draw.circle(screen, YELLOW, (520, 285 + int(math.sin(t) * 3)), 5)
            pygame.draw.circle(screen, YELLOW, (550, 275 + int(math.sin(t + 1) * 4)), 7)
            pygame.draw.circle(screen, YELLOW, (585, 260 + int(math.sin(t + 2) * 5)), 4)

    else:
        draw_talking_mouth(mode, phoneme, t)

    pygame.display.flip()


# ------------------------------------------------------------
# BOOT / WAKE
# ------------------------------------------------------------

def boot_animation():
    set_led_mood("neutral", force=True)

    frames = 28
    for i in range(frames + 1):
        progress = i / frames

        screen.fill(BLACK)
        pygame.draw.rect(screen, DARK, (0, 0, WIDTH, HEIGHT))

        draw_name_tag("ARGO BOOTING", GREEN)

        eye_w = int(135 * max(0.08, progress))
        rounded_rect(170, 210, 135, 25, scale_color(GREEN, 0.20), radius=12)
        rounded_rect(495, 210, 135, 25, scale_color(GREEN, 0.20), radius=12)
        rounded_rect(170, 210, eye_w, 25, GREEN, radius=12)
        rounded_rect(495, 210, eye_w, 25, GREEN, radius=12)

        rounded_rect(215, 335, 370, 18, scale_color(GREEN, 0.20), radius=10)
        rounded_rect(215, 335, int(370 * progress), 18, GREEN, radius=10)

        text = pygame.font.SysFont(None, 28).render(f"{int(progress * 100)}% READY", True, WHITE)
        screen.blit(text, (WIDTH // 2 - text.get_width() // 2, 365))

        pygame.display.flip()
        pygame.event.pump()
        clock.tick(24)


def wake_animation():
    set_led_mood("happy", force=True)

    for _ in range(10):
        draw_face("idle", time.time())
        pygame.event.pump()
        clock.tick(24)

    for i in range(20):
        t = time.time()
        open_ratio = i / 19

        draw_background_glow(t, BLUE)
        draw_name_tag("ARGO: WAKING", BLUE)

        eye_panel(170, 105, 135, 120, BLUE, t, open_ratio=open_ratio)
        eye_panel(495, 105, 135, 120, BLUE, t, open_ratio=open_ratio)

        if open_ratio < 0.5:
            draw_talking_mouth("idle", "round", t)
        else:
            draw_smile(BLUE, t)

        pygame.display.flip()
        pygame.event.pump()
        clock.tick(24)


# ------------------------------------------------------------
# VOICE
# ------------------------------------------------------------

def speak_argo(text, mood):
    try:
        voice = run_espeak(text, amplitude="160")
    except Exception as e:
        print("Speech failed:", e)
        return

    phonemes = build_phonemes(text)
    i = 0
    start = time.time()
    max_seconds = max(2.5, min(9.0, len(text) * 0.12))

    while voice.poll() is None:
        if time.time() - start > max_seconds:
            try:
                voice.terminate()
            except Exception:
                pass
            break

        shape = phonemes[i % len(phonemes)]
        draw_face(mood, time.time(), phoneme=shape, speaking=True)

        i += 1
        pygame.event.pump()
        clock.tick(13)

    for _ in range(3):
        draw_face(mood, time.time(), phoneme="rest", speaking=False)
        pygame.event.pump()
        clock.tick(18)



# ------------------------------------------------------------
# REMOTE FACE COMMAND FILE
# Mobile remote writes here. robot_face.py reads it.
# ------------------------------------------------------------

FACE_COMMAND_FILE = "/home/aish/argo_face_command.json"

VALID_FACE_MOODS = ["happy", "anger", "sad", "neutral", "shocked", "idle", "bored"]

FACE_DURATIONS = {
    "happy": 6,
    "anger": 4,
    "sad": 5,
    "neutral": 6,
    "shocked": 3,
    "idle": 7,
    "bored": 5,
}


def read_remote_face_command(last_seen_id):
    try:
        if not os.path.exists(FACE_COMMAND_FILE):
            return None, last_seen_id

        with open(FACE_COMMAND_FILE, "r") as f:
            data = json.load(f)

        cmd_id = data.get("id")

        if cmd_id is None:
            return None, last_seen_id

        if cmd_id == last_seen_id:
            return None, last_seen_id

        return data, cmd_id

    except Exception as e:
        print("Remote face command read failed:", e)
        return None, last_seen_id


# ------------------------------------------------------------
# CLEANUP
# ------------------------------------------------------------

CLEANED = False


def cleanup():
    global CLEANED

    if CLEANED:
        return
    CLEANED = True

    restore_keyboard()

    try:
        if SOUND_PROC is not None and SOUND_PROC.poll() is None:
            SOUND_PROC.terminate()
    except Exception:
        pass

    try:
        clear_led_ring()
    except Exception:
        pass

    try:
        for _ in range(3):
            screen.fill(BLACK)
            pygame.display.flip()
            time.sleep(0.08)
    except Exception:
        pass

    try:
        pygame.display.quit()
    except Exception:
        pass

    try:
        pygame.quit()
    except Exception:
        pass


def handle_signal(signum, frame):
    cleanup()
    sys.exit(0)


atexit.register(cleanup)
signal.signal(signal.SIGINT, handle_signal)
signal.signal(signal.SIGTERM, handle_signal)


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------


def main():
    global SOUND_ON

    print("""
ARGO ROBOT FACE - REMOTE CONTROL VERSION

Run:
sudo env DISPLAY=:0 XAUTHORITY=/home/aish/.Xauthority python3 robot_face.py

Phone remote can set:
happy, anger, sad, neutral, shocked, idle, bored

Keyboard still works:
1 / S = happy
2 / A = anger
3 / C = sad
4 / N = neutral
5 / O = shocked
6 / I = idle sleep
7 / R = bored

H = speak current face phrase
L = resend LED
T = LED test
Q = quit safely
""")

    setup_keyboard()

    face_command_file = "/home/aish/argo_face_command.json"
    valid_moods = ["happy", "anger", "sad", "neutral", "shocked", "idle", "bored"]

    current_mode = "happy"
    last_face_command_id = None
    last_blink = time.time()
    running = True

    boot_animation()
    wake_animation()

    set_led_mood(current_mode, force=True)
    tiny_sound(current_mode)

    def apply_mood(mood, speak=False, text=""):
        nonlocal current_mode, last_blink

        mood = str(mood).lower().strip()

        if mood not in valid_moods:
            return

        current_mode = mood
        last_blink = time.time()

        set_led_mood(current_mode, force=True)
        tiny_sound(current_mode)

        print("FACE:", current_mode)

        if speak:
            if not text:
                text = SPEECH_LINES.get(current_mode, SPEECH_LINES["neutral"])
            speak_argo(text, current_mode)

    def read_remote_command():
        nonlocal last_face_command_id

        try:
            if not os.path.exists(face_command_file):
                return None

            with open(face_command_file, "r") as f:
                data = json.load(f)

            cmd_id = data.get("id")

            if cmd_id is None:
                return None

            if cmd_id == last_face_command_id:
                return None

            last_face_command_id = cmd_id
            return data

        except Exception as e:
            print("Face command read failed:", e)
            return None

    while running:
        pygame.event.pump()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        remote_cmd = read_remote_command()

        if remote_cmd:
            apply_mood(
                remote_cmd.get("mood", ""),
                speak=bool(remote_cmd.get("speak", False)),
                text=str(remote_cmd.get("text", "")).strip(),
            )

        key = read_ssh_key()

        if key == "q":
            running = False

        elif key == "m":
            SOUND_ON = not SOUND_ON
            print("Sound effects:", "ON" if SOUND_ON else "OFF")

        elif key == "l":
            set_led_mood(current_mode, force=True)

        elif key == "t":
            led_test()
            set_led_mood(current_mode, force=True)

        elif key == "h":
            apply_mood(current_mode, speak=True)

        elif key in ["1", "s"]:
            apply_mood("happy")

        elif key in ["2", "a"]:
            apply_mood("anger")

        elif key in ["3", "c"]:
            apply_mood("sad")

        elif key in ["4", "n"]:
            apply_mood("neutral")

        elif key in ["5", "o"]:
            apply_mood("shocked")

        elif key in ["6", "i"]:
            apply_mood("idle")

        elif key in ["7", "r"]:
            apply_mood("bored")

        elif key == "b":
            tiny_sound("blink")
            draw_face(current_mode, time.time(), blink=True)
            time.sleep(0.10)
            last_blink = time.time()

        now = time.time()

        # Auto blink only. No auto face cycling.
        if current_mode in ["happy", "neutral", "bored", "sad"]:
            if now - last_blink > random.uniform(4.0, 7.0):
                draw_face(current_mode, now, blink=True)
                time.sleep(0.10)
                last_blink = time.time()

        draw_face(current_mode, time.time())
        clock.tick(24)

    cleanup()

if __name__ == "__main__":
    main()
