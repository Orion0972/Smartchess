#!/usr/bin/env python3
"""
update-online.py  –  AdafruitIO bridge for online two-board chess
Updated 2025: Python 3, adafruit-io >= 2.x API

Replace ADAFRUIT_IO_KEY and ADAFRUIT_IO_USERNAME with your own values.
Both chess boards can share the same credentials.
"""

import time
import sys
from Adafruit_IO import Client, Feed, RequestError

# ── Credentials ───────────────────────────────────────────────────────────────
ADAFRUIT_IO_KEY      = "AddYourKeyHere"
ADAFRUIT_IO_USERNAME = "AddYourUsernameHere"

# ── Connect ───────────────────────────────────────────────────────────────────
aio = Client(ADAFRUIT_IO_USERNAME, ADAFRUIT_IO_KEY)

def get_or_create_feed(name: str):
    try:
        return aio.feeds(name)
    except RequestError:
        feed = Feed(name=name)
        return aio.create_feed(feed)

white_feed = get_or_create_feed("whiteplayermove")
black_feed = get_or_create_feed("blackplayermove")

# ── Main I/O loop ─────────────────────────────────────────────────────────────
send_or_receive = "neither"
previous_data   = "ready"
colour_choice   = "neither"

while True:
    try:
        send_or_receive = input()
    except EOFError:
        time.sleep(0.1)
        continue

    if send_or_receive == "send":
        colour_choice   = input()
        chess_piece_moved = input()
        if colour_choice == "cwhite":
            aio.send(white_feed.key, chess_piece_moved)
            print(f"White piece moved -> {chess_piece_moved} successfully.", flush=True)
        elif colour_choice == "cblack":
            aio.send(black_feed.key, chess_piece_moved)
            print(f"Black piece moved -> {chess_piece_moved} successfully.", flush=True)

    elif send_or_receive == "receive":
        while True:
            if colour_choice == "cwhite":
                data = aio.receive(black_feed.key)
            elif colour_choice == "cblack":
                data = aio.receive(white_feed.key)
            else:
                time.sleep(1)
                continue

            value = data.value.strip().lower()
            if value != previous_data:
                previous_data = value
                print(value, flush=True)
                break
            time.sleep(3)

    time.sleep(0.5)   # avoid Adafruit IO rate-limit (30 requests/min on free tier)
