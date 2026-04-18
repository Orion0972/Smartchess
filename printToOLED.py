#!/usr/bin/env python3
"""
printToOLED.py  –  Display three lines of text on the 0.96" SSD1306 OLED (I2C)
Updated 2025: uses font.getbbox() instead of deprecated font.getsize()

Usage:
    python3 printToOLED.py -a "Line 1" -b "Line 2" -c "Line 3" -s 14
"""

import sys
import getopt
import board
import adafruit_ssd1306
from PIL import Image, ImageDraw, ImageFont

# ── Parse arguments ───────────────────────────────────────────────────────────
textLine1 = ""
textLine2 = ""
textLine3 = ""
textSize  = 14

argv = sys.argv[1:]
try:
    opts, args = getopt.getopt(
        argv, "ha:b:c:s:",
        ["firstLine=", "secondLine=", "thirdLine=", "textSize="]
    )
except getopt.GetoptError:
    print("printToOLED.py -a <line1> -b <line2> -c <line3> -s <size>")
    sys.exit(2)

for opt, arg in opts:
    if opt == '-h':
        print("printToOLED.py -a <line1> -b <line2> -c <line3> -s <textsize>")
        sys.exit()
    elif opt in ("-a", "--firstLine"):
        textLine1 = arg
    elif opt in ("-b", "--secondLine"):
        textLine2 = arg
    elif opt in ("-c", "--thirdLine"):
        textLine3 = arg
    elif opt in ("-s", "--textSize"):
        textSize = int(arg)

# ── OLED setup ────────────────────────────────────────────────────────────────
WIDTH  = 128
HEIGHT = 64

i2c  = board.I2C()
oled = adafruit_ssd1306.SSD1306_I2C(WIDTH, HEIGHT, i2c, addr=0x3C)

oled.fill(0)
oled.show()

# ── Draw text ─────────────────────────────────────────────────────────────────
image = Image.new("1", (oled.width, oled.height))
draw  = ImageDraw.Draw(image)

# Load font – fall back to built-in if TTF not found
FONT_PATH = "/home/pi/SmartChess/RaspberryPiCode/WorkSans-Medium.ttf"
try:
    font = ImageFont.truetype(FONT_PATH, textSize)
except (IOError, OSError):
    font = ImageFont.load_default()


def text_width(text, fnt):
    """Return pixel width of text using getbbox (Pillow 9+)."""
    try:
        bbox = fnt.getbbox(text)   # (left, top, right, bottom)
        return bbox[2] - bbox[0]
    except AttributeError:
        # Fallback for older Pillow
        return fnt.getsize(text)[0]  # type: ignore[attr-defined]


y_positions = [0, 22, 44]
for line, y in zip([textLine1, textLine2, textLine3], y_positions):
    if line:
        w = text_width(line, font)
        x = max(0, (oled.width - w) // 2)
        draw.text((x, y), line, font=font, fill=255)

oled.image(image)
oled.show()
