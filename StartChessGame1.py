#!/usr/bin/env python3
"""
StartChessGame.py  –  Main entry point for the DIY Smart Chessboard
Updated 2025: Python 3, python-chess for move validation, stockfish via subprocess,
              modern pyserial, systemd-compatible.

Hardware: Raspberry Pi 3 A+
Serial:   /dev/ttyAMA0 @ 9600 baud  (UART to Arduino Nano via logic-level shifter)
"""

import subprocess
import time
import sys
import serial
import logging

from ChessBoard import ChessBoard

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger("SmartChess")

# ── Serial port ───────────────────────────────────────────────────────────────
# Pi 3 A+: built-in UART is /dev/ttyAMA0 (after disabling Bluetooth overlay)
# If you see permission errors: sudo usermod -aG dialout pi
SERIAL_PORT = "/dev/ttyAMA0"
BAUD_RATE   = 9600

try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    ser.reset_input_buffer()
    log.info(f"Serial opened: {SERIAL_PORT}")
except serial.SerialException as e:
    log.error(f"Cannot open serial port {SERIAL_PORT}: {e}")
    sys.exit(1)

# ── Stockfish ─────────────────────────────────────────────────────────────────
try:
    engine = subprocess.Popen(
        ["stockfish"],
        universal_newlines=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        bufsize=1,
    )
    log.info("Stockfish started")
except FileNotFoundError:
    log.error("Stockfish not found. Install: sudo apt install stockfish")
    sys.exit(1)

# ── Chess board state ─────────────────────────────────────────────────────────
maxchess = ChessBoard()

# ─────────────────────────────────────────────────────────────────────────────
# Engine helpers
# ─────────────────────────────────────────────────────────────────────────────

def engine_put(command: str):
    log.debug(f"→ engine: {command}")
    engine.stdin.write(command + "\n")
    engine.stdin.flush()


def engine_get() -> str:
    """Send 'isready', read until 'readyok'. Return last bestmove line if present."""
    engine.stdin.write("isready\n")
    engine.stdin.flush()
    last_best = ""
    while True:
        line = engine.stdout.readline().strip()
        if line:
            log.debug(f"← engine: {line}")
        if line == "readyok":
            break
        if line.startswith("bestmove"):
            last_best = line
    return last_best


def engine_sget() -> str:
    """Read until a bestmove line is found (used after 'go movetime')."""
    engine.stdin.write("isready\n")
    engine.stdin.flush()
    while True:
        line = engine.stdout.readline().strip()
        if line:
            log.debug(f"← engine: {line}")
        if line.startswith("bestmove"):
            return line


# ─────────────────────────────────────────────────────────────────────────────
# Serial helpers
# ─────────────────────────────────────────────────────────────────────────────

def getboard() -> str:
    """Block until a 'heypi…' message arrives from the Arduino."""
    log.info("Waiting for Arduino message...")
    while True:
        if ser.in_waiting > 0:
            raw = ser.readline()
            try:
                btxt = raw.decode("utf-8").rstrip().lower()
            except UnicodeDecodeError:
                continue

            if btxt.startswith("heypixxshutdown") or btxt.startswith("heypixshutdown"):
                shutdown_pi()

            if btxt.startswith("heypi"):
                msg = btxt[len("heypi"):]
                log.info(f"Arduino → Pi: {msg}")
                return msg
        time.sleep(0.01)


def sendtoboard(stxt: str):
    """Send a message to the Arduino prefixed with 'heyArduino'."""
    log.info(f"Pi → Arduino: heyArduino{stxt}")
    payload = ("heyArduino" + str(stxt) + "\n").encode("utf-8")
    time.sleep(0.3)   # give Arduino UART time to breathe
    ser.write(payload)
    ser.flush()


# ─────────────────────────────────────────────────────────────────────────────
# OLED screen helper
# ─────────────────────────────────────────────────────────────────────────────

def send_to_screen(line1: str, line2: str = "", line3: str = "", size: str = "14"):
    script = "/home/pi/SmartChess/RaspberryPiCode/printToOLED.py"
    subprocess.Popen(
        ["python3", script,
         "-a", line1, "-b", line2, "-c", line3, "-s", size]
    )


# ─────────────────────────────────────────────────────────────────────────────
# Shutdown
# ─────────────────────────────────────────────────────────────────────────────

def shutdown_pi():
    send_to_screen("Shutting down...", "Wait 20s then", "disconnect power.")
    time.sleep(5)
    subprocess.call("sudo nohup shutdown -h now", shell=True)
    time.sleep(30)


# ─────────────────────────────────────────────────────────────────────────────
# New game helpers
# ─────────────────────────────────────────────────────────────────────────────

def new_game_stockfish(skill: str, movetime: str) -> str:
    send_to_screen("NEW", "GAME", "", "30")
    engine_get()
    engine_put("uci");         engine_get()
    engine_put(f"setoption name Skill Level value {skill}"); engine_get()
    engine_put("setoption name Hash value 128");             engine_get()
    engine_put("ucinewgame")
    maxchess.resetBoard()
    maxchess.setPromotion(maxchess.QUEEN)
    time.sleep(1)
    send_to_screen("Please enter", "your move:", "")
    return ""


def new_game_online() -> str:
    maxchess.resetBoard()
    maxchess.setPromotion(maxchess.QUEEN)
    return ""


# ─────────────────────────────────────────────────────────────────────────────
# Stockfish move processing
# ─────────────────────────────────────────────────────────────────────────────

def bmove_stockfish(fmove: str, bmessage: str, movetime: str) -> str:
    brdmove = bmessage[1:5].lower()
    log.info(f"Player move: {brdmove}")

    if not maxchess.addTextMove(brdmove):
        error_code = maxchess.getReason()
        log.warning(f"Illegal move {brdmove}, reason {error_code}")
        send_to_screen("Illegal move!", "Enter new", "move...", "14")
        sendtoboard(f"error{error_code}{brdmove}")
        return fmove

    maxchess.printBoard()
    send_to_screen(f"{brdmove[:2]}->{brdmove[2:]}", "", "Thinking...", "20")

    fmove = fmove + " " + brdmove
    engine_put(f"position startpos moves{fmove}")
    engine_put(f"go movetime {movetime}")

    text  = engine_sget()
    log.info(f"Stockfish: {text}")

    # Extract move (chars 9-12) and hint/ponder (chars 21-24)
    smove = text[9:13]
    hint  = text[21:25] if len(text) >= 25 else "xxxx"

    if not maxchess.addTextMove(smove):
        error_code = maxchess.getReason()
        sendtoboard(f"e{error_code}{smove}")
        return fmove

    fmove = fmove + " " + smove
    maxchess.printBoard()
    log.info(f"Computer move: {smove}  hint: {hint}")
    send_to_screen(f"{smove[:2]}->{smove[2:]}", "", "Your go...", "20")
    sendtoboard(f"m{smove}-{hint}")
    return fmove


# ─────────────────────────────────────────────────────────────────────────────
# Online human move processing  (Adafruit IO)
# ─────────────────────────────────────────────────────────────────────────────

def put_adafruit(remote_player, command: str, colour_choice: str):
    log.info(f"Sending to AdafruitIO: {command}")
    remote_player.stdin.write("send\n")
    remote_player.stdin.write(colour_choice + "\n")
    remote_player.stdin.write(command + "\n")
    remote_player.stdin.flush()
    while True:
        line = remote_player.stdout.readline().strip()
        if "piece moved" in line.lower():
            log.info(line)
            break


def get_adafruit(remote_player, colour_choice: str) -> str:
    log.info("Waiting for remote move from AdafruitIO...")
    remote_player.stdin.write("receive\n")
    remote_player.stdin.write(colour_choice + "\n")
    remote_player.stdin.flush()
    while True:
        line = remote_player.stdout.readline().strip()
        if line:
            log.info(f"Remote move: {line}")
            return line


def bmove_online(fmove: str, bmessage: str, remote_player, colour_choice: str) -> str:
    brdmove = bmessage[1:5].lower()
    log.info(f"Player move (online): {brdmove}")

    if not maxchess.addTextMove(brdmove):
        error_code = maxchess.getReason()
        log.warning(f"Illegal move {brdmove}, reason {error_code}")
        sendtoboard(f"error{error_code}{brdmove}")
        return fmove

    maxchess.printBoard()
    put_adafruit(remote_player, brdmove, colour_choice)
    fmove = fmove + " " + brdmove

    send_to_screen("Waiting for", "other", "Player...", "20")
    smove = get_adafruit(remote_player, colour_choice)
    hint  = "xxxx"

    if not maxchess.addTextMove(smove):
        error_code = maxchess.getReason()
        sendtoboard(f"e{error_code}{smove}")
        return fmove

    fmove = fmove + " " + smove
    maxchess.printBoard()
    send_to_screen(f"{smove[:2]}->{smove[2:]}", "", "Your go...", "20")
    sendtoboard(f"m{smove}-{hint}")
    return fmove


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Signal Arduino we're ready and ask it to show mode-select menu
    time.sleep(2)
    sendtoboard("ChooseMode")
    log.info("Waiting for gameplay mode from Arduino...")
    send_to_screen("Choose opponent:", "1) Against PC", "2) Remote human")

    gameplay_mode = getboard()[1:].lower()   # strip leading message type char
    log.info(f"Gameplay mode selected: {gameplay_mode}")

    # ── Stockfish mode ────────────────────────────────────────────────────────
    if gameplay_mode == "stockfish":
        sendtoboard("ReadyStockfish")

        send_to_screen("Choose computer", "difficulty:", "(1 -> 8)")
        skill_raw = getboard()[1:3].lower()
        skill     = str(max(1, min(20, int(skill_raw) if skill_raw.isdigit() else 10)))
        log.info(f"Skill level: {skill}")

        send_to_screen("Choose move", "time:", "(1 -> 8)")
        movetime_raw = getboard()[1:].lower()
        movetime     = movetime_raw if movetime_raw.isdigit() else "6000"
        log.info(f"Move time: {movetime} ms")

        fmove = new_game_stockfish(skill, movetime)

        while True:
            bmessage = getboard()
            log.info(f"Message from Arduino: {bmessage}")
            code = bmessage[0] if bmessage else ""

            if code == "m":
                fmove = bmove_stockfish(fmove, bmessage, movetime)
            elif code == "n":
                fmove = new_game_stockfish(skill, movetime)
            else:
                if bmessage:
                    sendtoboard("error at option")

    # ── Online human mode ─────────────────────────────────────────────────────
    elif gameplay_mode == "onlinehuman":
        log.info("Online play selected")

        update_script = [
            "python3",
            "/home/pi/SmartChess/RaspberryPiCode/update-online.py"
        ]
        remote_player = subprocess.Popen(
            update_script,
            universal_newlines=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

        time.sleep(1)
        sendtoboard("ReadyOnlinePlay")
        send_to_screen("Select a colour:", "1 = White/First", "2 = Black/Second")

        colour_choice = getboard()
        log.info(f"Colour choice: {colour_choice}")

        skip_first_go = (colour_choice == "cblack")

        put_adafruit(remote_player, "ready", colour_choice)
        fmove = new_game_online()

        while True:
            if skip_first_go:
                smove = get_adafruit(remote_player, colour_choice)
                hint  = "xxxx"
                if maxchess.addTextMove(smove):
                    fmove = fmove + " " + smove
                    maxchess.printBoard()
                    send_to_screen(f"{smove[:2]}->{smove[2:]}", "", "Your go...", "20")
                    sendtoboard(f"m{smove}-{hint}")
                skip_first_go = False

            bmessage = getboard()
            code     = bmessage[0] if bmessage else ""

            if code == "m":
                fmove = bmove_online(fmove, bmessage, remote_player, colour_choice)
            elif code == "n":
                fmove = new_game_online()
            else:
                if bmessage:
                    sendtoboard("error at option")

    else:
        log.error(f"Unknown gameplay mode: {gameplay_mode}")
        sys.exit(1)
