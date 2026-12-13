"""
Windows 11 Key Remapper with Gaming Support
============================================
A robust key remapping tool that works with games and applications.
Uses low-level Windows hooks for maximum compatibility.

Requirements:
- Windows 11 (also works on Windows 10)
- Python 3.8+
- Administrator rights are optional. They are only needed to affect windows
  that themselves run elevated (some games, Task Manager, etc.).

Author: Key Remapper
License: MIT
"""

import ctypes
import ctypes.wintypes as wintypes
import json
import logging
import os
import queue
import re
import subprocess
import sys
import threading
import time
import unicodedata
import atexit
import webbrowser
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Set, Tuple
from pathlib import Path
from enum import IntEnum

# Windows API Constants
WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105

# Mouse messages (only the buttons we allow remapping)
WM_MOUSEMOVE = 0x0200
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_XBUTTONDOWN = 0x020B
WM_XBUTTONUP = 0x020C
XBUTTON1 = 0x0001
XBUTTON2 = 0x0002
LLKHF_EXTENDED = 0x00000001
LLKHF_INJECTED = 0x00000010
LLKHF_LOWER_IL_INJECTED = 0x00000002

# Key event types
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008
KEYEVENTF_EXTENDEDKEY = 0x0001

# Input type
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

# Mouse events we can send (a key mapped to a click)
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_XDOWN = 0x0080
MOUSEEVENTF_XUP = 0x0100

# Unassigned virtual key used to "consume" a held Windows key so that releasing
# it does not pop the Start menu after we swallowed the real key press.
DUMMY_KEY = 0xFF

APP_NAME = "KeyRemapper"
__version__ = "2.9.0"

# Where users can find the project and support it
PROJECT_URL = "https://github.com/linkmodo/key_remapper"
DONATE_URL = "https://paypal.me/lifan"


def _default_config_dir() -> Path:
    """Per-user config directory (survives PyInstaller one-file extraction)."""
    base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
    return Path(base) / APP_NAME if base else Path.home() / f".{APP_NAME.lower()}"


CONFIG_DIR = _default_config_dir()
CONFIG_FILE = CONFIG_DIR / "key_remap_config.json"
# Automatic safety copies, made before anything replaces every rule at once
# (Reset, Load). Only the newest BACKUPS_KEPT are kept.
BACKUPS_KEPT = 10
LOG_FILE = CONFIG_DIR / "key_remapper.log"

# Older versions stored the config next to the script. Under a one-file build
# that path is a temp directory that Windows deletes on exit, so we only read
# from it (once) to migrate existing setups.
LEGACY_CONFIG_FILE = Path(__file__).parent / "key_remap_config.json"

logger = logging.getLogger(APP_NAME)


def setup_logging(level: int = logging.INFO) -> None:
    """Attach a rotating-ish file handler to the module logger (idempotent)."""
    if logger.handlers:
        return
    logger.setLevel(level)
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        logger.addHandler(handler)
    except OSError:
        logger.addHandler(logging.NullHandler())


setup_logging()


class VirtualKey(IntEnum):
    """Virtual Key Codes for Windows"""
    VK_LBUTTON = 0x01
    VK_RBUTTON = 0x02
    VK_CANCEL = 0x03
    VK_MBUTTON = 0x04
    VK_XBUTTON1 = 0x05
    VK_XBUTTON2 = 0x06
    VK_BACK = 0x08
    VK_TAB = 0x09
    VK_CLEAR = 0x0C
    VK_RETURN = 0x0D
    VK_SHIFT = 0x10
    VK_CONTROL = 0x11
    VK_MENU = 0x12  # Alt key
    VK_PAUSE = 0x13
    VK_CAPITAL = 0x14  # Caps Lock
    VK_ESCAPE = 0x1B
    VK_SPACE = 0x20
    VK_PRIOR = 0x21  # Page Up
    VK_NEXT = 0x22   # Page Down
    VK_END = 0x23
    VK_HOME = 0x24
    VK_LEFT = 0x25
    VK_UP = 0x26
    VK_RIGHT = 0x27
    VK_DOWN = 0x28
    VK_SELECT = 0x29
    VK_PRINT = 0x2A
    VK_EXECUTE = 0x2B
    VK_SNAPSHOT = 0x2C  # Print Screen
    VK_INSERT = 0x2D
    VK_DELETE = 0x2E
    VK_HELP = 0x2F
    VK_LWIN = 0x5B
    VK_RWIN = 0x5C
    VK_APPS = 0x5D
    VK_SLEEP = 0x5F
    VK_NUMPAD0 = 0x60
    VK_NUMPAD1 = 0x61
    VK_NUMPAD2 = 0x62
    VK_NUMPAD3 = 0x63
    VK_NUMPAD4 = 0x64
    VK_NUMPAD5 = 0x65
    VK_NUMPAD6 = 0x66
    VK_NUMPAD7 = 0x67
    VK_NUMPAD8 = 0x68
    VK_NUMPAD9 = 0x69
    VK_MULTIPLY = 0x6A
    VK_ADD = 0x6B
    VK_SEPARATOR = 0x6C
    VK_SUBTRACT = 0x6D
    VK_DECIMAL = 0x6E
    VK_DIVIDE = 0x6F
    VK_F1 = 0x70
    VK_F2 = 0x71
    VK_F3 = 0x72
    VK_F4 = 0x73
    VK_F5 = 0x74
    VK_F6 = 0x75
    VK_F7 = 0x76
    VK_F8 = 0x77
    VK_F9 = 0x78
    VK_F10 = 0x79
    VK_F11 = 0x7A
    VK_F12 = 0x7B
    VK_F13 = 0x7C
    VK_F14 = 0x7D
    VK_F15 = 0x7E
    VK_F16 = 0x7F
    VK_F17 = 0x80
    VK_F18 = 0x81
    VK_F19 = 0x82
    VK_F20 = 0x83
    VK_F21 = 0x84
    VK_F22 = 0x85
    VK_F23 = 0x86
    VK_F24 = 0x87
    VK_NUMLOCK = 0x90
    VK_SCROLL = 0x91
    VK_LSHIFT = 0xA0
    VK_RSHIFT = 0xA1
    VK_LCONTROL = 0xA2
    VK_RCONTROL = 0xA3
    VK_LMENU = 0xA4  # Left Alt
    VK_RMENU = 0xA5  # Right Alt
    VK_OEM_1 = 0xBA      # ;:
    VK_OEM_PLUS = 0xBB   # =+
    VK_OEM_COMMA = 0xBC  # ,<
    VK_OEM_MINUS = 0xBD  # -_
    VK_OEM_PERIOD = 0xBE # .>
    VK_OEM_2 = 0xBF      # /?
    VK_OEM_3 = 0xC0      # `~
    VK_OEM_4 = 0xDB      # [{
    VK_OEM_5 = 0xDC      # \|
    VK_OEM_6 = 0xDD      # ]}
    VK_OEM_7 = 0xDE      # '"
    VK_OEM_8 = 0xDF      # ` ¬ on UK keyboards, ! § on French - absent on US
    VK_OEM_102 = 0xE2    # The extra ISO key beside Left Shift: < > (Spanish), \ | (UK)
    # Multimedia / browser keys (common remap targets for the Copilot key)
    VK_BROWSER_BACK = 0xA6
    VK_BROWSER_FORWARD = 0xA7
    VK_BROWSER_REFRESH = 0xA8
    VK_BROWSER_STOP = 0xA9
    VK_BROWSER_SEARCH = 0xAA
    VK_BROWSER_FAVORITES = 0xAB
    VK_BROWSER_HOME = 0xAC
    VK_VOLUME_MUTE = 0xAD
    VK_VOLUME_DOWN = 0xAE
    VK_VOLUME_UP = 0xAF
    VK_MEDIA_NEXT_TRACK = 0xB0
    VK_MEDIA_PREV_TRACK = 0xB1
    VK_MEDIA_STOP = 0xB2
    VK_MEDIA_PLAY_PAUSE = 0xB3
    VK_LAUNCH_MAIL = 0xB4
    VK_LAUNCH_MEDIA_SELECT = 0xB5
    VK_LAUNCH_APP1 = 0xB6
    VK_LAUNCH_APP2 = 0xB7  # Calculator on most keyboards


# Key name to virtual key code mapping
KEY_NAME_TO_VK: Dict[str, int] = {
    # Letters
    'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45,
    'f': 0x46, 'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A,
    'k': 0x4B, 'l': 0x4C, 'm': 0x4D, 'n': 0x4E, 'o': 0x4F,
    'p': 0x50, 'q': 0x51, 'r': 0x52, 's': 0x53, 't': 0x54,
    'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58, 'y': 0x59,
    'z': 0x5A,
    # Numbers
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    # Function keys
    'f1': VirtualKey.VK_F1, 'f2': VirtualKey.VK_F2, 'f3': VirtualKey.VK_F3,
    'f4': VirtualKey.VK_F4, 'f5': VirtualKey.VK_F5, 'f6': VirtualKey.VK_F6,
    'f7': VirtualKey.VK_F7, 'f8': VirtualKey.VK_F8, 'f9': VirtualKey.VK_F9,
    'f10': VirtualKey.VK_F10, 'f11': VirtualKey.VK_F11, 'f12': VirtualKey.VK_F12,
    'f13': VirtualKey.VK_F13, 'f14': VirtualKey.VK_F14, 'f15': VirtualKey.VK_F15,
    'f16': VirtualKey.VK_F16, 'f17': VirtualKey.VK_F17, 'f18': VirtualKey.VK_F18,
    'f19': VirtualKey.VK_F19, 'f20': VirtualKey.VK_F20, 'f21': VirtualKey.VK_F21,
    'f22': VirtualKey.VK_F22, 'f23': VirtualKey.VK_F23, 'f24': VirtualKey.VK_F24,
    # Modifiers
    'shift': VirtualKey.VK_SHIFT, 'lshift': VirtualKey.VK_LSHIFT, 'rshift': VirtualKey.VK_RSHIFT,
    'ctrl': VirtualKey.VK_CONTROL, 'lctrl': VirtualKey.VK_LCONTROL, 'rctrl': VirtualKey.VK_RCONTROL,
    'alt': VirtualKey.VK_MENU, 'lalt': VirtualKey.VK_LMENU, 'ralt': VirtualKey.VK_RMENU,
    'win': VirtualKey.VK_LWIN, 'lwin': VirtualKey.VK_LWIN, 'rwin': VirtualKey.VK_RWIN,
    # Special keys
    'escape': VirtualKey.VK_ESCAPE, 'esc': VirtualKey.VK_ESCAPE,
    'tab': VirtualKey.VK_TAB,
    'capslock': VirtualKey.VK_CAPITAL, 'caps': VirtualKey.VK_CAPITAL,
    'space': VirtualKey.VK_SPACE,
    'enter': VirtualKey.VK_RETURN, 'return': VirtualKey.VK_RETURN,
    'backspace': VirtualKey.VK_BACK, 'back': VirtualKey.VK_BACK,
    'delete': VirtualKey.VK_DELETE, 'del': VirtualKey.VK_DELETE,
    'insert': VirtualKey.VK_INSERT, 'ins': VirtualKey.VK_INSERT,
    'home': VirtualKey.VK_HOME,
    'end': VirtualKey.VK_END,
    'pageup': VirtualKey.VK_PRIOR, 'pgup': VirtualKey.VK_PRIOR,
    'pagedown': VirtualKey.VK_NEXT, 'pgdn': VirtualKey.VK_NEXT,
    'printscreen': VirtualKey.VK_SNAPSHOT, 'prtsc': VirtualKey.VK_SNAPSHOT,
    'scrolllock': VirtualKey.VK_SCROLL,
    'pause': VirtualKey.VK_PAUSE,
    'numlock': VirtualKey.VK_NUMLOCK,
    # Arrow keys
    'up': VirtualKey.VK_UP, 'down': VirtualKey.VK_DOWN,
    'left': VirtualKey.VK_LEFT, 'right': VirtualKey.VK_RIGHT,
    # Numpad
    'num0': VirtualKey.VK_NUMPAD0, 'num1': VirtualKey.VK_NUMPAD1,
    'num2': VirtualKey.VK_NUMPAD2, 'num3': VirtualKey.VK_NUMPAD3,
    'num4': VirtualKey.VK_NUMPAD4, 'num5': VirtualKey.VK_NUMPAD5,
    'num6': VirtualKey.VK_NUMPAD6, 'num7': VirtualKey.VK_NUMPAD7,
    'num8': VirtualKey.VK_NUMPAD8, 'num9': VirtualKey.VK_NUMPAD9,
    'numplus': VirtualKey.VK_ADD, 'numminus': VirtualKey.VK_SUBTRACT,
    'nummultiply': VirtualKey.VK_MULTIPLY, 'numdivide': VirtualKey.VK_DIVIDE,
    'numdecimal': VirtualKey.VK_DECIMAL,
    # Punctuation
    'semicolon': VirtualKey.VK_OEM_1, ';': VirtualKey.VK_OEM_1,
    'equals': VirtualKey.VK_OEM_PLUS, '=': VirtualKey.VK_OEM_PLUS,
    'comma': VirtualKey.VK_OEM_COMMA, ',': VirtualKey.VK_OEM_COMMA,
    'minus': VirtualKey.VK_OEM_MINUS, '-': VirtualKey.VK_OEM_MINUS,
    'period': VirtualKey.VK_OEM_PERIOD, '.': VirtualKey.VK_OEM_PERIOD,
    'slash': VirtualKey.VK_OEM_2, '/': VirtualKey.VK_OEM_2,
    'grave': VirtualKey.VK_OEM_3, '`': VirtualKey.VK_OEM_3,
    'lbracket': VirtualKey.VK_OEM_4, '[': VirtualKey.VK_OEM_4,
    'backslash': VirtualKey.VK_OEM_5, '\\': VirtualKey.VK_OEM_5,
    'rbracket': VirtualKey.VK_OEM_6, ']': VirtualKey.VK_OEM_6,
    'quote': VirtualKey.VK_OEM_7, "'": VirtualKey.VK_OEM_7,
    # Keys a US keyboard does not have. Their names are positions, like the
    # rest of this group; what they type depends on the layout.
    'oem8': VirtualKey.VK_OEM_8,
    'oem102': VirtualKey.VK_OEM_102,
    # Layout-neutral names for the punctuation keys above - the Windows names,
    # which never suggest a character the key might not type on your layout
    'oem1': VirtualKey.VK_OEM_1, 'oem2': VirtualKey.VK_OEM_2,
    'oem3': VirtualKey.VK_OEM_3, 'oem4': VirtualKey.VK_OEM_4,
    'oem5': VirtualKey.VK_OEM_5, 'oem6': VirtualKey.VK_OEM_6,
    'oem7': VirtualKey.VK_OEM_7,
    'oemplus': VirtualKey.VK_OEM_PLUS, 'oemcomma': VirtualKey.VK_OEM_COMMA,
    'oemminus': VirtualKey.VK_OEM_MINUS, 'oemperiod': VirtualKey.VK_OEM_PERIOD,
    # Context-menu / application key
    'apps': VirtualKey.VK_APPS, 'menu': VirtualKey.VK_APPS,
    # Multimedia
    'mute': VirtualKey.VK_VOLUME_MUTE, 'volumemute': VirtualKey.VK_VOLUME_MUTE,
    'volumedown': VirtualKey.VK_VOLUME_DOWN, 'volumeup': VirtualKey.VK_VOLUME_UP,
    'nexttrack': VirtualKey.VK_MEDIA_NEXT_TRACK, 'prevtrack': VirtualKey.VK_MEDIA_PREV_TRACK,
    'mediastop': VirtualKey.VK_MEDIA_STOP, 'playpause': VirtualKey.VK_MEDIA_PLAY_PAUSE,
    'mediaselect': VirtualKey.VK_LAUNCH_MEDIA_SELECT,
    'calculator': VirtualKey.VK_LAUNCH_APP2, 'mail': VirtualKey.VK_LAUNCH_MAIL,
    'launchapp1': VirtualKey.VK_LAUNCH_APP1, 'launchapp2': VirtualKey.VK_LAUNCH_APP2,
    'sleep': VirtualKey.VK_SLEEP,
    # Browser
    'browserback': VirtualKey.VK_BROWSER_BACK, 'browserforward': VirtualKey.VK_BROWSER_FORWARD,
    'browserrefresh': VirtualKey.VK_BROWSER_REFRESH, 'browserhome': VirtualKey.VK_BROWSER_HOME,
    'browsersearch': VirtualKey.VK_BROWSER_SEARCH, 'browserstop': VirtualKey.VK_BROWSER_STOP,
    'browserfavorites': VirtualKey.VK_BROWSER_FAVORITES,
    # Mouse buttons. Middle and the two side buttons work both ways - as the
    # key that triggers a rule, and as what a rule sends. Left and right click
    # can only be *sent*: a rule that swallowed them could leave you unable to
    # click your way out of it.
    'middleclick': VirtualKey.VK_MBUTTON, 'mouse3': VirtualKey.VK_MBUTTON,
    'mouse4': VirtualKey.VK_XBUTTON1, 'mouse5': VirtualKey.VK_XBUTTON2,
    'mouse1': VirtualKey.VK_LBUTTON, 'leftclick': VirtualKey.VK_LBUTTON,
    'mouse2': VirtualKey.VK_RBUTTON, 'rightclick': VirtualKey.VK_RBUTTON,
}

# Sources handled by the mouse hook rather than the keyboard hook
MOUSE_SOURCE_VKS: Set[int] = {
    int(VirtualKey.VK_MBUTTON), int(VirtualKey.VK_XBUTTON1), int(VirtualKey.VK_XBUTTON2)
}

# Buttons a rule can *send*: the ones above plus left and right click
MOUSE_TARGET_VKS: Set[int] = MOUSE_SOURCE_VKS | {
    int(VirtualKey.VK_LBUTTON), int(VirtualKey.VK_RBUTTON)
}

# ...and the two that may never trigger a rule, so clicking always works
NO_SOURCE_VKS: Set[int] = {int(VirtualKey.VK_LBUTTON), int(VirtualKey.VK_RBUTTON)}

# How each button is pressed and released through SendInput
MOUSE_EVENTS: Dict[int, Tuple[int, int, int]] = {
    int(VirtualKey.VK_LBUTTON): (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, 0),
    int(VirtualKey.VK_RBUTTON): (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, 0),
    int(VirtualKey.VK_MBUTTON): (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP, 0),
    int(VirtualKey.VK_XBUTTON1): (MOUSEEVENTF_XDOWN, MOUSEEVENTF_XUP, XBUTTON1),
    int(VirtualKey.VK_XBUTTON2): (MOUSEEVENTF_XDOWN, MOUSEEVENTF_XUP, XBUTTON2),
}

# The layout-neutral names, by key. Every punctuation key has one.
OEM_KEY_NAMES: Dict[int, str] = {
    int(code): name for name, code in KEY_NAME_TO_VK.items()
    if re.fullmatch(r'oem(\d+|plus|comma|minus|period)', name)
}

# Reverse mapping. The oemN aliases never replace a key's familiar name, so
# configs and lists keep writing '/' and ';' exactly as before; only the keys
# that have no other name (oem8, oem102) are written with theirs.
VK_TO_KEY_NAME: Dict[int, str] = dict(OEM_KEY_NAMES)
VK_TO_KEY_NAME.update({v: k for k, v in KEY_NAME_TO_VK.items() if k not in OEM_KEY_NAMES.values()})

# Modifier virtual keys grouped into "families". The low-level hook reports the
# side-specific code (VK_LSHIFT) while users type the generic name ("shift"), so
# every comparison happens on the family name instead of the raw code.
MODIFIER_FAMILY: Dict[int, str] = {
    int(VirtualKey.VK_SHIFT): 'shift',
    int(VirtualKey.VK_LSHIFT): 'shift',
    int(VirtualKey.VK_RSHIFT): 'shift',
    int(VirtualKey.VK_CONTROL): 'ctrl',
    int(VirtualKey.VK_LCONTROL): 'ctrl',
    int(VirtualKey.VK_RCONTROL): 'ctrl',
    int(VirtualKey.VK_MENU): 'alt',
    int(VirtualKey.VK_LMENU): 'alt',
    int(VirtualKey.VK_RMENU): 'alt',
    int(VirtualKey.VK_LWIN): 'win',
    int(VirtualKey.VK_RWIN): 'win',
}

FAMILY_GENERIC_VK: Dict[str, int] = {
    'shift': int(VirtualKey.VK_SHIFT),
    'ctrl': int(VirtualKey.VK_CONTROL),
    'alt': int(VirtualKey.VK_MENU),
    'win': int(VirtualKey.VK_LWIN),
}

MODIFIER_VKS: Set[int] = set(MODIFIER_FAMILY)

# The Fn key is deliberately absent. On the overwhelming majority of laptops
# the keyboard controller handles Fn itself and Windows never receives it at
# all - it simply receives a *different* key for the combination. There is no
# hook, driver-free or otherwise, that can see a key the hardware never sends,
# so rather than offer an "fn" modifier that silently never matches, the app
# records whatever the combination really produces. See FN_KEY_NOTICE.
FN_KEY_NOTICE = (
    "Most keyboards never send the Fn key to Windows - the keyboard handles it "
    "internally and sends a different key for the combination. So Fn cannot be "
    "used as a modifier on its own. Press the whole combination (Fn+F12) during "
    "detection instead: whatever your keyboard really sends is recorded, and that "
    "can be mapped to anything."
)

# Programs worth offering in one click. The value is whatever _launch accepts:
# an executable on PATH, a full path, or a protocol URI for a packaged app.
COMMON_APPS: List[Tuple[str, str]] = [
    ("Calculator", "calc.exe"),
    ("File Explorer", "explorer.exe"),
    ("Notepad", "notepad.exe"),
    ("Snipping Tool", "ms-screenclip:"),
    ("Windows Terminal", "wt.exe"),
    ("Command Prompt", "cmd.exe"),
    ("Task Manager", "taskmgr.exe"),
    ("Settings", "ms-settings:"),
    ("Paint", "mspaint.exe"),
    ("Character Map", "charmap.exe"),
    ("Control Panel", "control.exe"),
    ("Registry Editor", "regedit.exe"),
]

# Ready-made targets for the "send key(s)" action, grouped for the picker.
# Every value goes through parse_key_string, so these are just key names.
COMMON_TARGETS: List[Tuple[str, List[Tuple[str, str]]]] = [
    ("Volume & media", [
        ("Mute", "mute"),
        ("Volume up", "volumeup"),
        ("Volume down", "volumedown"),
        ("Play / Pause", "playpause"),
        ("Next track", "nexttrack"),
        ("Previous track", "prevtrack"),
        ("Stop", "mediastop"),
        ("Calculator key", "calculator"),
        ("Mail key", "mail"),
    ]),
    ("Function keys", [(f"F{n}", f"f{n}") for n in range(1, 25)]),
    ("Editing", [
        ("Copy", "ctrl+c"),
        ("Cut", "ctrl+x"),
        ("Paste", "ctrl+v"),
        ("Undo", "ctrl+z"),
        ("Redo", "ctrl+y"),
        ("Save", "ctrl+s"),
        ("Select all", "ctrl+a"),
        ("Find", "ctrl+f"),
    ]),
    ("Windows", [
        ("Screenshot region", "win+shift+s"),
        ("Lock screen", "win+l"),
        ("Show desktop", "win+d"),
        ("Emoji picker", "win+period"),
        ("Task view", "win+tab"),
        ("Clipboard history", "win+v"),
        ("Menu key", "apps"),
        ("Escape", "escape"),
    ]),
    ("Browser", [
        ("Back", "browserback"),
        ("Forward", "browserforward"),
        ("Refresh", "browserrefresh"),
        ("Home", "browserhome"),
        ("Search", "browsersearch"),
    ]),
]


# The key reference shown to users: every key name, grouped and explained.
# Each entry is (name to type, what it is). Aliases - other names for the same
# key - are worked out from KEY_NAME_TO_VK by key_reference(), and a test makes
# sure every name the parser accepts appears here one way or the other.
KEY_REFERENCE_GROUPS: List[Tuple[str, str, List[Tuple[str, str]]]] = [
    ("Letters", "", [(c, c.upper()) for c in "abcdefghijklmnopqrstuvwxyz"]),
    ("Numbers", "The number row. Numpad digits are listed separately.",
     [(d, d) for d in "0123456789"]),
    ("Function keys", "F13–F24 exist on few keyboards, but make good private shortcuts. "
                      "The Copilot key sends shift+win+f23.",
     [(f"f{n}", f"F{n}") for n in range(1, 25)]),
    ("Modifiers", "ctrl / shift / alt / win match either side. Use the l- and r- names "
                  "to remap one side only, e.g. ralt → ctrl.", [
        ("ctrl", "Either Ctrl"), ("shift", "Either Shift"),
        ("alt", "Either Alt"), ("win", "Windows key"),
        ("lctrl", "Left Ctrl"), ("rctrl", "Right Ctrl"),
        ("lshift", "Left Shift"), ("rshift", "Right Shift"),
        ("lalt", "Left Alt"), ("ralt", "Right Alt (AltGr)"),
        ("lwin", "Left Windows"), ("rwin", "Right Windows"),
    ]),
    ("Navigation", "", [
        ("up", "Up arrow"), ("down", "Down arrow"),
        ("left", "Left arrow"), ("right", "Right arrow"),
        ("home", "Home"), ("end", "End"),
        ("pageup", "Page Up"), ("pagedown", "Page Down"),
        ("insert", "Insert"), ("delete", "Delete"),
    ]),
    ("Editing & special", "", [
        ("escape", "Escape"), ("tab", "Tab"), ("capslock", "Caps Lock"),
        ("space", "Space bar"), ("enter", "Enter"), ("backspace", "Backspace"),
        ("apps", "Menu / context-menu key ▤"), ("printscreen", "Print Screen"),
        ("scrolllock", "Scroll Lock"), ("pause", "Pause / Break"),
    ]),
    ("Punctuation", "These names are key positions, named as on a US keyboard. A "
                    "character after a name is what that key types in your keyboard "
                    "layout. You can also type a symbol straight into a key field - ñ, <, "
                    "ç, + - and it becomes whichever key types it on your keyboard. For a "
                    "fixed character in every layout, use the “Type text” action.", [
        ("period", ". period"), ("comma", ", comma"), ("semicolon", "; semicolon"),
        ("quote", "' quote"), ("slash", "/ slash"), ("backslash", "\\ backslash"),
        ("minus", "- minus"), ("equals", "= equals"), ("grave", "` backtick"),
        ("lbracket", "[ left bracket"), ("rbracket", "] right bracket"),
        ("oem102", "The extra key beside Left Shift on non-US keyboards: "
                   "< > on Spanish, German and French, \\ | on UK"),
        ("oem8", "A key US keyboards lack: ` ¬ on UK, ! § on French"),
    ]),
    ("Numpad", "", [
        *[(f"num{d}", f"Numpad {d}") for d in range(10)],
        ("numplus", "Numpad +"), ("numminus", "Numpad −"),
        ("nummultiply", "Numpad ×"), ("numdivide", "Numpad ÷"),
        ("numdecimal", "Numpad ."), ("numlock", "Num Lock"),
    ]),
    ("Volume & media", "", [
        ("mute", "Mute"), ("volumeup", "Volume up"), ("volumedown", "Volume down"),
        ("playpause", "Play / Pause"), ("nexttrack", "Next track"),
        ("prevtrack", "Previous track"), ("mediastop", "Stop"),
        ("mediaselect", "Media player key"), ("calculator", "Calculator key"),
        ("mail", "Mail key"), ("launchapp1", "Launch app 1 (often This PC)"),
        ("sleep", "Sleep"),
    ]),
    ("Browser", "", [
        ("browserback", "Back"), ("browserforward", "Forward"),
        ("browserrefresh", "Refresh"), ("browserhome", "Home page"),
        ("browsersearch", "Search"), ("browserstop", "Stop loading"),
        ("browserfavorites", "Favorites"),
    ]),
    ("Mouse buttons", "Middle and the side buttons work both ways. Left and right click "
                      "can only be sent by a rule, never remapped away - so clicking always "
                      "works.", [
        ("mouse3", "Middle button (wheel click)"),
        ("mouse4", "Side button — usually Back"),
        ("mouse5", "Side button — usually Forward"),
        ("leftclick", "Left click — can be sent, not remapped"),
        ("rightclick", "Right click — can be sent, not remapped"),
    ]),
]


def key_reference() -> List[Dict]:
    """
    The key reference, ready to display.

    Returns one dict per group - ``title``, ``note`` and ``keys`` - where each
    key has its ``name``, a readable ``label``, any ``aliases`` and whether it
    may be used as a ``target`` (mouse buttons may not). ``typed`` is the
    character a punctuation key types on the active layout, when its label
    does not already show it - "ñ" for grave on a Spanish keyboard, nothing
    for any key on a US one.
    """
    listed = {name for _, _, keys in KEY_REFERENCE_GROUPS for name, _ in keys}
    groups = []
    for title, note, keys in KEY_REFERENCE_GROUPS:
        entries = []
        for name, label in keys:
            vk = int(KEY_NAME_TO_VK[name])
            aliases = [other for other, code in KEY_NAME_TO_VK.items()
                       if int(code) == vk and other != name and other not in listed]
            typed = keyboard_layout.key_to_char(vk) if vk in OEM_KEY_NAMES else None
            entries.append({
                "name": name,
                "label": label,
                "aliases": aliases,
                "typed": typed if typed and typed not in label else "",
                # Which side of a rule this key may be used on
                "source": vk not in NO_SOURCE_VKS,
                "target": True,
            })
        groups.append({"title": title, "note": note, "keys": entries})
    return groups


# --- Shift + numpad with NumLock on -------------------------------------
#
# With NumLock on, Windows turns Shift+Numpad8 into the Up arrow. It does so
# by *faking a Shift release*, sending the numpad key's navigation meaning, and
# faking the Shift press again afterwards - recorded from a live hook:
#
#     down LSHIFT scan 0x02A     the real key
#     up   LSHIFT scan 0x22A     <- fake release
#     down UP     scan 0x048     <- numpad 8, without the "extended" flag
#     up   UP     scan 0x048
#     down LSHIFT scan 0x02A     <- Windows presses Shift again
#
# A game therefore sees Shift let go (sprint/crouch drops) and gets Up instead
# of Numpad 8. Both halves are recognisable: the fake Shift events carry scan
# code 0x22A (left) or 0x236 (right), which a real Shift never sends, and the
# arrow cluster's own keys always carry the extended flag, which numpad keys
# never do. So the fix can be exact - see _keep_numpad_digits.

FAKE_SHIFT_SCANS = frozenset({0x22A, 0x236})

SHIFT_VKS = frozenset({
    int(VirtualKey.VK_SHIFT), int(VirtualKey.VK_LSHIFT), int(VirtualKey.VK_RSHIFT)
})

# What each numpad key turns into under Shift, and the digit it really is
NUMPAD_NAV_TO_DIGIT: Dict[int, int] = {
    int(VirtualKey.VK_INSERT): int(VirtualKey.VK_NUMPAD0),
    int(VirtualKey.VK_END): int(VirtualKey.VK_NUMPAD1),
    int(VirtualKey.VK_DOWN): int(VirtualKey.VK_NUMPAD2),
    int(VirtualKey.VK_NEXT): int(VirtualKey.VK_NUMPAD3),
    int(VirtualKey.VK_LEFT): int(VirtualKey.VK_NUMPAD4),
    int(VirtualKey.VK_CLEAR): int(VirtualKey.VK_NUMPAD5),
    int(VirtualKey.VK_RIGHT): int(VirtualKey.VK_NUMPAD6),
    int(VirtualKey.VK_HOME): int(VirtualKey.VK_NUMPAD7),
    int(VirtualKey.VK_UP): int(VirtualKey.VK_NUMPAD8),
    int(VirtualKey.VK_PRIOR): int(VirtualKey.VK_NUMPAD9),
    int(VirtualKey.VK_DELETE): int(VirtualKey.VK_DECIMAL),
}


# A combination is matched as (set-of-modifier-families, main key code)
Signature = Tuple[frozenset, int]


# The order modifiers are written in, so two ways of typing the same chord
# still read the same. Fn comes first because that is how it sits on a keyboard.
MODIFIER_ORDER: Dict[str, int] = {'ctrl': 0, 'alt': 1, 'shift': 2, 'win': 3}


def vk_name(vk: int) -> str:
    """
    Name for a virtual key code, always parseable by parse_key_string.

    Codes with no friendly name become ``vk0x5D``. Keyboards do emit keys we
    have no name for - especially under Fn - and they should still be mappable.
    """
    name = VK_TO_KEY_NAME.get(vk)
    return name if name else f"vk0x{vk:02X}"


def sort_modifiers(families) -> List[str]:
    """Modifier family names in a stable, keyboard-shaped order."""
    return sorted(set(families), key=lambda m: MODIFIER_ORDER.get(m, 9))


def combo_signature(vk_codes: Tuple[int, ...]) -> Signature:
    """Reduce a key combination to a comparable (modifiers, main key) signature."""
    modifiers = [vk for vk in vk_codes if vk in MODIFIER_FAMILY]
    others = [vk for vk in vk_codes if vk not in MODIFIER_FAMILY]

    if others:
        main = others[-1]
        families = {MODIFIER_FAMILY[vk] for vk in modifiers}
    elif modifiers:
        # Modifier-only combo: the last modifier is the trigger key
        main = modifiers[-1]
        families = {MODIFIER_FAMILY[vk] for vk in modifiers[:-1]}
    else:
        raise ValueError("Empty key combination")

    return frozenset(families), main

# --- Keyboard layouts ----------------------------------------------------
#
# Key names are *positions*. Letters, digits and F-keys sit in the same place
# on every layout, so their names are safe, but the punctuation keys are not:
# the key a US keyboard labels ` is the ñ key on a Spanish one, and Spanish
# (like every ISO keyboard) has an extra key beside Left Shift - < > - that a
# US keyboard lacks altogether.
#
# So a *character* someone types into a key field is looked up in their active
# layout: "ñ" becomes the key that types ñ, "<" the key that types <, and "@"
# on a Spanish layout becomes ctrl+alt+2 (AltGr+2). The result is stored as a
# position, exactly like any other rule, so a saved setup never changes meaning
# when the layout does. On a US layout every lookup lands on the key the old
# fixed names already meant, so nothing changes there.

# What VkKeyScanEx's shift state byte asks for, as the modifiers we send.
# 6 (Ctrl+Alt) is how Windows spells AltGr.
_SHIFT_STATE_MODIFIERS = (
    (0x01, int(VirtualKey.VK_SHIFT)),
    (0x02, int(VirtualKey.VK_CONTROL)),
    (0x04, int(VirtualKey.VK_MENU)),
)


class KeyboardLayout:
    """
    The active keyboard layout, asked through Windows.

    "Active" means the layout of the window in front - the one being typed in,
    which while someone fills in a key field is our own. Tests replace the
    module's ``keyboard_layout`` with a fake that knows a fixed layout.
    """

    MAPVK_VK_TO_CHAR = 2

    def __init__(self):
        self._user32 = None
        try:
            # A private handle, so declaring these signatures cannot affect
            # any other caller of the shared user32 object
            api = ctypes.WinDLL('user32')
            api.GetForegroundWindow.restype = wintypes.HWND
            api.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
            api.GetWindowThreadProcessId.restype = wintypes.DWORD
            api.GetKeyboardLayout.argtypes = [wintypes.DWORD]
            api.GetKeyboardLayout.restype = ctypes.c_void_p
            api.GetKeyboardLayoutList.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
            api.GetKeyboardLayoutList.restype = ctypes.c_int
            api.VkKeyScanExW.argtypes = [wintypes.WCHAR, ctypes.c_void_p]
            api.VkKeyScanExW.restype = ctypes.c_short
            api.MapVirtualKeyExW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
            api.MapVirtualKeyExW.restype = wintypes.UINT
            api.GetKeyState.argtypes = [ctypes.c_int]
            api.GetKeyState.restype = ctypes.c_short
            self._user32 = api
        except (AttributeError, OSError):
            logger.debug("Keyboard layout lookups unavailable", exc_info=True)

    def _active(self):
        api = self._user32
        hwnd = api.GetForegroundWindow()
        thread = api.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
        return api.GetKeyboardLayout(thread) or api.GetKeyboardLayout(0)

    def _installed(self) -> List[int]:
        api = self._user32
        count = api.GetKeyboardLayoutList(0, None)
        if count <= 0:
            return []
        layouts = (ctypes.c_void_p * count)()
        count = api.GetKeyboardLayoutList(count, layouts)
        return [hkl for hkl in layouts[:count] if hkl]

    def char_to_key(self, char: str, active_only: bool = False) -> Optional[Tuple[int, int]]:
        """
        The key that types ``char``: (virtual key, shift state), or None.

        The active layout is asked first. Failing that, the other installed
        layouts are, so that someone who keeps US and Spanish layouts can
        write "ñ" while US happens to be active. ``active_only`` skips that:
        a key about to be *typed* must come from the layout that will read it.
        """
        if self._user32 is None or len(char) != 1:
            return None
        try:
            active = self._active()
            others = [] if active_only else [h for h in self._installed() if h != active]
            for hkl in [active] + others:
                result = self._user32.VkKeyScanExW(char, hkl)
                vk, state = result & 0xFF, (result >> 8) & 0xFF
                # -1 is "not on this layout"; states above 7 need keys
                # (Kana, Hankaku...) that we have no way to send
                if result != -1 and vk != 0xFF and state <= 0x07:
                    return vk, state
        except Exception:
            logger.debug("Could not look up %r in the keyboard layout", char, exc_info=True)
        return None

    def is_dead_key(self, vk: int) -> bool:
        """Does ``vk`` wait for the next letter (´ then e gives é)?"""
        if self._user32 is None:
            return False
        try:
            return bool(self._user32.MapVirtualKeyExW(vk, self.MAPVK_VK_TO_CHAR, self._active())
                        & 0x80000000)
        except Exception:
            return False

    def caps_lock(self) -> bool:
        """Is Caps Lock on? It flips the case of letters typed as keys."""
        try:
            return bool(self._user32 and self._user32.GetKeyState(0x14) & 1)
        except Exception:
            return False

    def key_to_char(self, vk: int) -> Optional[str]:
        """The character ``vk`` types on the active layout without Shift, if any."""
        if self._user32 is None:
            return None
        try:
            # The top bit flags a dead key (´ waits for a vowel); the
            # character is still the one printed on it
            code = self._user32.MapVirtualKeyExW(vk, self.MAPVK_VK_TO_CHAR, self._active())
            code &= 0xFFFF
        except Exception:
            logger.debug("Could not read key 0x%02X from the keyboard layout", vk, exc_info=True)
            return None
        char = chr(code) if code else ""
        return char.lower() if char.isprintable() and not char.isspace() else None


keyboard_layout = KeyboardLayout()


# Accents as their own characters - what is printed on a dead key
_SPACING_ACCENTS = {
    '\u0301': '\u00b4',   # acute      ´  é
    '\u0300': '`',         # grave      `  è
    '\u0308': '\u00a8',   # diaeresis  ¨  ü
    '\u0302': '^',         # circumflex ^  ê
    '\u0303': '~',         # tilde      ~  ã
}


def dead_key_sequence(layout, char: str) -> Optional[List[Tuple[int, int]]]:
    """
    The keys that type an accented letter through a dead key, or None.

    On a Spanish keyboard é has no key of its own: you press ´, then e. So
    é is split into e and its accent, and if the layout has that accent on a
    dead key, the answer is [(´ key, shift), (e key, shift)].
    """
    decomposed = unicodedata.normalize('NFD', char)
    if len(decomposed) != 2 or decomposed[1] not in _SPACING_ACCENTS:
        return None
    accent = layout.char_to_key(_SPACING_ACCENTS[decomposed[1]], active_only=True)
    letter = layout.char_to_key(decomposed[0], active_only=True)
    # Not a dead key: pressing it would type the accent on its own
    if not accent or not letter or not layout.is_dead_key(accent[0]):
        return None
    return [accent, letter]


def _key_string_parts(key_string: str) -> List[str]:
    """
    Split 'ctrl+shift+a' at its +'s. A '+' that is itself the key - 'ctrl++',
    or just '+' - is the last part: on Spanish and German keyboards + has a
    key of its own.
    """
    text = key_string.lower().strip()
    if text == '+':
        return ['+']
    if text.endswith('++'):
        return text[:-2].split('+') + ['+']
    return text.split('+')


def _typed_character(part: str) -> bool:
    """A symbol someone typed, as opposed to a key name, letter or digit."""
    return len(part) == 1 and not part.isalnum()


def parse_key_string(key_string: str) -> Tuple[int, ...]:
    """
    Parse a key string like 'ctrl+shift+a' into a tuple of VK codes.

    Names (ctrl, f5, slash, oem102), letters, digits and raw codes (vk0x5D)
    mean fixed keys. A symbol with no name of its own - ñ, <, ç, º - is looked
    up in the keyboard layout and becomes whatever types it there, Shift or
    AltGr included.

    Raises:
        ValueError: If a key name is not recognized
    """
    keys = []

    def add_modifier(vk):
        # "shift+>" must not press Shift twice
        if all(MODIFIER_FAMILY.get(k) != MODIFIER_FAMILY[vk] for k in keys):
            keys.append(vk)

    for part in _key_string_parts(key_string):
        part = part.strip()
        if not part:
            continue

        if part in KEY_NAME_TO_VK:
            keys.append(KEY_NAME_TO_VK[part])
            continue

        # Raw code, as produced by vk_name() for keys we have no name for.
        # Accepts vk0x5D and vk93 alike.
        match = re.fullmatch(r'vk(0x[0-9a-f]+|\d+)', part)
        if match:
            code = int(match.group(1), 0)
            if not 0 < code <= 0xFF:
                raise ValueError(f"Key code out of range: '{part}' (use 0x01-0xFF)")
            keys.append(code)
            continue

        if len(part) == 1:
            typed = keyboard_layout.char_to_key(part)
            if typed:
                vk, state = typed
                for bit, modifier in _SHIFT_STATE_MODIFIERS:
                    if state & bit:
                        add_modifier(modifier)
                keys.append(vk)
                continue
            raise ValueError(f"'{part}' is not on any keyboard layout installed here. "
                             "Use 🎯 Detect, or the “Type text” action for a character.")

        raise ValueError(f"Unknown key: '{part}'. Use 'list' command to see available keys.")

    if not keys:
        raise ValueError("No valid keys specified")

    # Sort modifiers first for consistent ordering
    modifiers = sorted([k for k in keys if k in MODIFIER_VKS])
    non_modifiers = [k for k in keys if k not in MODIFIER_VKS]

    return tuple(modifiers + non_modifiers)


def layout_key_name(vk: int) -> str:
    """
    Name for ``vk`` as someone using the active layout would write it.

    For punctuation keys that is the character the key types - 'ñ' rather
    than '`' on a Spanish keyboard - but only when typing that character
    back would give this same key; otherwise its layout-neutral oemN name.
    Every other key keeps its usual name. On a US layout the answer is
    always the same as vk_name(), so English setups read as they always have.
    """
    if vk not in OEM_KEY_NAMES:
        return vk_name(vk)
    char = keyboard_layout.key_to_char(vk)
    if char:
        # The character must lead back to this key both ways it can be read:
        # parsed as stored, and looked up as typed (from_typed). Otherwise a
        # name shown in a field could save back as a different key.
        try:
            if parse_key_string(char) == (vk,) and (
                    not _typed_character(char) or keyboard_layout.char_to_key(char) == (vk, 0)):
                return char
        except ValueError:
            pass
        return OEM_KEY_NAMES[vk]
    return vk_name(vk)


def layout_key_string(vk_codes) -> str:
    """A combination written with layout_key_name, still parseable."""
    names = [layout_key_name(vk) for vk in vk_codes]
    # A + key only reads back as the last key ("ctrl++"); anywhere else
    # the separators would swallow it
    return '+'.join(OEM_KEY_NAMES[int(VirtualKey.VK_OEM_PLUS)] if n == '+' and i < len(names) - 1
                    else n for i, n in enumerate(names))


def key_label(key_string: str) -> str:
    """
    A stored key string as the user's keyboard shows it, for lists and
    messages: 'CTRL+`' reads 'CTRL+Ñ' on a Spanish layout, and is unchanged on
    a US one. Display only - rules are still identified by the stored string.
    """
    try:
        return layout_key_string(parse_key_string(key_string)).upper()
    except ValueError:
        return key_string


def from_typed(key_string: str) -> str:
    """
    Rewrite what someone typed into a key field so it means what they meant.

    A symbol like '/' has a fixed meaning for compatibility - the US slash key
    - but someone on a Spanish keyboard who types "/" means Shift+7, which is
    what types / for them. Each typed symbol is replaced by the keys that type
    it on the active layout. Names, letters and digits pass through, and so
    does everything on a US layout, where the two meanings agree.
    """
    parts = [p.strip() for p in _key_string_parts(key_string)]
    if not any(_typed_character(p) for p in parts):
        return key_string.strip()

    out: List[str] = []
    for part in parts:
        if not part:
            continue
        typed = keyboard_layout.char_to_key(part) if _typed_character(part) else None
        if typed is None:
            out.append(part)
            continue
        vk, state = typed
        written = {MODIFIER_FAMILY.get(int(KEY_NAME_TO_VK[p])) for p in out if p in KEY_NAME_TO_VK}
        for bit, modifier in _SHIFT_STATE_MODIFIERS:
            family = MODIFIER_FAMILY[modifier]
            if state & bit and family not in written:
                out.append(family)
        out.append(layout_key_name(vk))
    return '+'.join(out)


# Extended keys that require the extended flag
EXTENDED_KEYS = {
    VirtualKey.VK_INSERT, VirtualKey.VK_DELETE, VirtualKey.VK_HOME,
    VirtualKey.VK_END, VirtualKey.VK_PRIOR, VirtualKey.VK_NEXT,
    VirtualKey.VK_LEFT, VirtualKey.VK_RIGHT, VirtualKey.VK_UP, VirtualKey.VK_DOWN,
    VirtualKey.VK_SNAPSHOT, VirtualKey.VK_DIVIDE, VirtualKey.VK_NUMLOCK,
    VirtualKey.VK_RCONTROL, VirtualKey.VK_RMENU,
}


# ULONG_PTR: dwExtraInfo is an opaque integer, NOT a pointer. Declaring it as a
# pointer and dereferencing it faults on events injected by other processes.
ULONG_PTR = ctypes.c_size_t


# Windows structures
class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR)
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR)
    ]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", wintypes.POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR)
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD)
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR)
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("ki", KEYBDINPUT),
        ("mi", MOUSEINPUT),
        ("hi", HARDWAREINPUT)
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", INPUT_UNION)
    ]


# Load Windows DLLs
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Hook callback types
HOOKPROC = ctypes.CFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, ctypes.POINTER(KBDLLHOOKSTRUCT))
MOUSEHOOKPROC = ctypes.CFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, ctypes.POINTER(MSLLHOOKSTRUCT))


# What a mapping does when it fires. "keys" sends target_keys; "text" types
# `value` as literal characters; "launch" starts a program, file or shell
# command; "url" opens a web address.
#
# "keys" and "text" differ in one important way. A virtual key is a position
# on the keyboard, and the app receiving it turns it into a character through
# whatever layout is active - so "period" types "." in English and "ю" in
# Russian. "text" sends the character itself (KEYEVENTF_UNICODE), which no
# layout can reinterpret.
MAPPING_ACTIONS = ("keys", "text", "launch", "url")


@dataclass
class KeyMapping:
    """Represents a key mapping configuration"""
    source_keys: Tuple[int, ...]  # Source key(s) - tuple of VK codes
    target_keys: Tuple[int, ...]  # Target key(s) - tuple of VK codes
    enabled: bool = True
    description: str = ""
    # What the key does: send keys, or launch a program / open a URL
    action: str = "keys"
    # Program, file, shell command or URL - used when action is not "keys"
    value: str = ""
    # Optional second role: what the key does when held down instead of tapped
    # (e.g. CapsLock -> Escape on tap, Ctrl while held)
    hold_keys: Tuple[int, ...] = ()
    # Executable this rule is limited to, lowercase and without a path
    # ("" = every application)
    app: str = ""
    # Text rules only: press real keys for each character instead of sending
    # Unicode characters. Blender, among others, ignores Unicode characters.
    as_keys: bool = False


@dataclass
class BlockedKey:
    """Represents a blocked/disabled key"""
    key: Tuple[int, ...]  # Key(s) to block - tuple of VK codes
    enabled: bool = True
    description: str = ""
    app: str = ""


@dataclass
class Settings:
    """Global behaviour switches"""
    toggle_hotkey: str = ""          # e.g. "ctrl+alt+f12" - pauses/resumes everything
    tap_timeout_ms: int = 250        # tap vs hold threshold for dual-role keys
    run_at_startup: bool = False
    start_minimized: bool = False
    start_on_launch: bool = False    # activate the remapper as soon as the app opens
    # Master switch for "text" rules. Off, they step aside and the physical
    # key does whatever it normally does - rules are kept, not deleted.
    type_text_enabled: bool = True
    # Gaming: stop Windows turning Shift+Numpad into arrow keys (NumLock on).
    # Off by default - outside games, Shift+Numpad-arrow selecting text is
    # exactly what people expect.
    numpad_ignores_shift: bool = False
    # Blocking only: keep every blocked key working and ignore all remapping
    # (mappings and the Copilot key action). The rules are kept, not deleted.
    blocks_only: bool = False
    # Pause between the keys a rule sends, in milliseconds. 0 sends them all
    # at once, as always. Some programs - Blender reads raw input - can miss
    # a modifier sent in the same instant as its key; a few ms fixes that.
    key_delay_ms: int = 0


KEY_DELAY_MAX_MS = 200


@dataclass(frozen=True)
class CapturedChord:
    """One key press recorded by the 🎯 Detect feature."""
    modifiers: Tuple[str, ...] = ()
    vk: int = 0
    scan_code: int = 0

    def key_string(self) -> str:
        """The chord as a rule would spell it, e.g. ``fn+f12``."""
        return '+'.join(sort_modifiers(self.modifiers) + [vk_name(self.vk)])

    def hardware_text(self) -> str:
        """What the keyboard actually reported - shown for diagnosis."""
        return f"vk 0x{self.vk:02X} · scan 0x{self.scan_code:02X}"

    def is_named_key(self) -> bool:
        return self.vk in VK_TO_KEY_NAME


@dataclass
class PendingDualRole:
    """A dual-role key that is down but has not committed to tap or hold yet"""
    mapping: "KeyMapping"
    pressed_at: float
    hold_sent: bool = False


@dataclass
class RemapperState:
    """Tracks the current state of the remapper"""
    active_modifiers: Set[int] = field(default_factory=set)
    pressed_keys: Set[int] = field(default_factory=set)
    # vk -> target keys to release when the physical key comes back up
    # (None when the key was swallowed outright)
    suppressed_keys: Dict[int, Optional[Tuple[int, ...]]] = field(default_factory=dict)
    # vk -> dual-role key waiting to resolve as tap or hold
    pending_dual: Dict[int, PendingDualRole] = field(default_factory=dict)
    # Windows has faked a Shift release around a numpad key and not yet
    # pressed Shift again
    shift_faked_up: bool = False
    # navigation vk -> numpad digit, for numpad keys converted on the way down
    numpad_converted: Dict[int, int] = field(default_factory=dict)
    # Win/Alt keys we let go of and pressed again for the user. Releasing
    # one of those with nothing in between would pop the Start menu or a
    # menu bar, so its physical release gets a dummy key first.
    restored_modifiers: Set[int] = field(default_factory=set)


# --- Copilot key ------------------------------------------------------------
#
# The dedicated "Copilot" key on 2024+ Windows laptops is not a new scan code:
# the firmware emits a chord. On virtually every OEM that chord is
# Left Shift + Left Win + F23, but a few keyboards use Win+C or a bare F23, so
# the chord is stored in the config and can be re-detected per machine.

COPILOT_MODES = ("disable", "keys", "launch", "url", "passthrough")

DEFAULT_COPILOT_MODIFIERS: Tuple[str, ...] = ('shift', 'win')
DEFAULT_COPILOT_KEY = int(VirtualKey.VK_F23)


@dataclass
class CopilotConfig:
    """What the OEM Copilot key should do."""
    enabled: bool = False
    modifiers: Tuple[str, ...] = DEFAULT_COPILOT_MODIFIERS  # families: shift/ctrl/alt/win
    key: int = DEFAULT_COPILOT_KEY
    mode: str = "disable"      # one of COPILOT_MODES
    value: str = ""            # key combo / program path / URL, depending on mode
    description: str = ""

    @property
    def signature(self) -> Signature:
        return frozenset(self.modifiers), self.key

    def chord_text(self) -> str:
        """Human readable chord, e.g. 'SHIFT+WIN+F23'."""
        parts = sort_modifiers(self.modifiers) + [vk_name(self.key)]
        return '+'.join(p.upper() for p in parts)

    def action_text(self) -> str:
        if self.mode == "disable":
            return "Do nothing (key disabled)"
        if self.mode == "keys":
            return f"Send keys: {self.value}"
        if self.mode == "launch":
            return f"Launch: {self.value}"
        if self.mode == "url":
            return f"Open URL: {self.value}"
        return "Pass through (unchanged)"


def settings_from_dict(data: Optional[Dict]) -> Settings:
    """Build a Settings from saved JSON, tolerating missing/old fields."""
    if not isinstance(data, dict):
        return Settings()

    defaults = Settings()
    try:
        tap_timeout = int(data.get("tap_timeout_ms", defaults.tap_timeout_ms))
    except (TypeError, ValueError):
        tap_timeout = defaults.tap_timeout_ms
    try:
        key_delay = int(data.get("key_delay_ms", defaults.key_delay_ms))
    except (TypeError, ValueError):
        key_delay = defaults.key_delay_ms

    return Settings(
        toggle_hotkey=str(data.get("toggle_hotkey", "")),
        tap_timeout_ms=max(50, min(2000, tap_timeout)),
        run_at_startup=bool(data.get("run_at_startup", False)),
        start_minimized=bool(data.get("start_minimized", False)),
        start_on_launch=bool(data.get("start_on_launch", False)),
        type_text_enabled=bool(data.get("type_text_enabled", True)),
        numpad_ignores_shift=bool(data.get("numpad_ignores_shift", False)),
        blocks_only=bool(data.get("blocks_only", False)),
        key_delay_ms=max(0, min(KEY_DELAY_MAX_MS, key_delay)),
    )


def copilot_from_dict(data: Optional[Dict]) -> CopilotConfig:
    """Build a CopilotConfig from saved JSON, tolerating missing/old fields."""
    if not isinstance(data, dict):
        return CopilotConfig()

    raw_key = data.get("key", DEFAULT_COPILOT_KEY)
    if isinstance(raw_key, str):
        key = int(KEY_NAME_TO_VK.get(raw_key.lower().strip(), DEFAULT_COPILOT_KEY))
    else:
        try:
            key = int(raw_key)
        except (TypeError, ValueError):
            key = DEFAULT_COPILOT_KEY

    modifiers = tuple(
        m for m in data.get("modifiers", DEFAULT_COPILOT_MODIFIERS)
        if m in FAMILY_GENERIC_VK
    )

    mode = data.get("mode", "disable")
    if mode not in COPILOT_MODES:
        mode = "disable"

    return CopilotConfig(
        enabled=bool(data.get("enabled", False)),
        modifiers=modifiers,
        key=key,
        mode=mode,
        value=str(data.get("value", "")),
        description=str(data.get("description", "")),
    )


def normalize_app_list(app: str) -> str:
    """
    An app filter as stored: lowercase executable names, sorted, joined by
    ", ". Accepts full paths, quotes, and commas or semicolons between apps.
    """
    names = set()
    for part in re.split(r'[,;\n]', app or ""):
        part = part.strip().strip('"').strip()
        if part:
            names.add(os.path.basename(part).lower())
    return ", ".join(sorted(names))


def app_list(app: str) -> List[str]:
    """The apps in a stored filter - empty for a rule that applies everywhere."""
    return [name for name in (app or "").split(", ") if name]


class KeyRemapper:
    """
    Low-level Windows key remapper with gaming support.
    Uses Windows hooks for maximum compatibility with games and applications.
    """
    
    def __init__(self):
        # Rules are keyed by (source keys, app) so the same key can behave
        # differently per application
        self.mappings: Dict[Tuple[Tuple[int, ...], str], KeyMapping] = {}
        self.blocked_keys: Dict[Tuple[Tuple[int, ...], str], BlockedKey] = {}
        self.copilot = CopilotConfig()
        self.settings = Settings()
        self.state = RemapperState()
        self.hook_handle = None
        self.hook_callback = None
        self.mouse_hook_handle = None
        self.mouse_hook_callback = None
        self.running = False
        self.paused = False
        self.message_thread = None
        self._lock = threading.Lock()

        # Normalized lookup tables, rebuilt whenever mappings/blocks change
        self._mapping_index: Dict[Tuple[Signature, str], KeyMapping] = {}
        self._blocked_index: Dict[Tuple[Signature, str], BlockedKey] = {}
        self._copilot_target: Tuple[int, ...] = ()
        self._toggle_signature: Optional[Signature] = None
        self._has_app_rules = False
        self._needs_mouse_hook = False

        # Foreground executable cache (the hook must stay fast)
        self._fg_exe = ""
        self._fg_checked = 0.0
        self._fg_hwnd = None

        # Hook lifecycle
        self._message_thread_id = None
        self._hook_ready = threading.Event()
        self._hook_installed = False

        # Chord capture (used by "detect my Copilot key")
        self._capture_callback: Optional[Callable] = None
        self._capture_drain = False
        self._capture_started_hook = False

        # Slow actions (launching apps, opening URLs) must never run inside the
        # hook callback: Windows silently drops hooks that take too long.
        self._action_queue: "queue.Queue[Tuple[str, str]]" = queue.Queue()
        self._action_thread: Optional[threading.Thread] = None

        # With a key delay set, sent keys are spaced out by a thread of their
        # own: sleeping in the hook would freeze all typing, and would not even
        # help - Windows holds injected keys until the hook returns.
        self._send_queue: "queue.Queue[Tuple]" = queue.Queue()
        self._send_thread: Optional[threading.Thread] = None
        self._sleep = time.sleep

        # Notified (from the hook thread) whenever pause state flips
        self.on_pause_changed: Optional[Callable[[bool], None]] = None

        # Marker to identify our own injected events
        self._injection_marker = 0xDEADBEEF

        # Register cleanup on exit
        atexit.register(self.stop)

    # ------------------------------------------------------------------
    # Lookup index
    # ------------------------------------------------------------------

    def _rebuild_index(self):
        """Rebuild the normalized signature lookup tables. Caller holds the lock."""
        # A rule for several apps is filed under each of them, so the hook
        # still finds it with one lookup for the app in front
        self._mapping_index = {}
        for (keys, app), mapping in self.mappings.items():
            try:
                signature = combo_signature(keys)
            except ValueError:
                continue
            for one_app in app_list(app) or [""]:
                self._mapping_index[(signature, one_app)] = mapping

        self._blocked_index = {}
        for (keys, app), blocked in self.blocked_keys.items():
            try:
                signature = combo_signature(keys)
            except ValueError:
                continue
            for one_app in app_list(app) or [""]:
                self._blocked_index[(signature, one_app)] = blocked

        self._has_app_rules = any(app for _, app in self.mappings) or \
            any(app for _, app in self.blocked_keys)

        rule_keys = [keys for keys, _ in self.mappings] + [keys for keys, _ in self.blocked_keys]
        self._needs_mouse_hook = any(
            vk in MOUSE_SOURCE_VKS for keys in rule_keys for vk in keys
        )

    def _lookup(self, index: Dict, families: frozenset, vk: int, app: str):
        """
        Find a rule for the pressed key.

        Tries the app-specific rule first, then the global one, and falls back
        to the generic modifier code (the hook reports VK_LSHIFT, users type
        "shift").
        """
        candidates = [vk]
        family = MODIFIER_FAMILY.get(vk)
        if family:
            candidates.append(FAMILY_GENERIC_VK[family])

        for scope in ((app, "") if app else ("",)):
            for candidate in candidates:
                entry = index.get(((families, candidate), scope))
                if entry is not None:
                    return entry
        return None

    # ------------------------------------------------------------------
    # Foreground application (per-app profiles)
    # ------------------------------------------------------------------

    def _foreground_exe(self) -> str:
        """
        Executable name of the focused window, lowercased.

        Cached for a fifth of a second: this runs inside the hook and the answer
        cannot change between two keystrokes of the same burst anyway.
        """
        if not self._has_app_rules:
            return ""

        now = time.monotonic()
        hwnd = user32.GetForegroundWindow()
        if hwnd == self._fg_hwnd and (now - self._fg_checked) < 0.2:
            return self._fg_exe

        self._fg_hwnd = hwnd
        self._fg_checked = now
        self._fg_exe = ""

        try:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return ""

            # PROCESS_QUERY_LIMITED_INFORMATION works without elevation
            handle = kernel32.OpenProcess(0x1000, False, pid.value)
            if not handle:
                return ""
            try:
                buffer = ctypes.create_unicode_buffer(520)
                size = wintypes.DWORD(len(buffer))
                if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                    self._fg_exe = os.path.basename(buffer.value).lower()
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            logger.debug("Could not resolve foreground process", exc_info=True)

        return self._fg_exe

    def parse_key_string(self, key_string: str) -> Tuple[int, ...]:
        """Parse a key string like 'ctrl+shift+a' - see the module function."""
        return parse_key_string(key_string)

    def vk_to_string(self, vk_codes: Tuple[int, ...]) -> str:
        """VK codes as a stored key string - what configs and rule lists use"""
        return '+'.join(vk_name(vk).upper() for vk in vk_codes)

    @staticmethod
    def key_text(vk_codes: Tuple[int, ...]) -> str:
        """VK codes as the user's keyboard layout shows them, for messages"""
        return layout_key_string(vk_codes).upper()

    def target_text(self, mapping: KeyMapping) -> str:
        """Readable description of what a mapping does, for lists and warnings."""
        if mapping.action == "launch":
            return f"▶ {mapping.value}"
        if mapping.action == "url":
            return f"🌐 {mapping.value}"
        if mapping.action == "text":
            # repr-style quoting keeps a lone space or comma visible
            return f"{'⌨' if mapping.as_keys else '✎'} “{mapping.value}”"
        return self.key_text(mapping.target_keys)

    @staticmethod
    def normalize_app(app: str) -> str:
        """
        Reduce an app filter to bare lowercase executable names.

        Several apps may be given, separated by commas: "Blender.exe,
        C:\\Apps\\krita.exe" becomes "blender.exe, krita.exe". The result is
        sorted and de-duplicated, so the same set of apps always reads the
        same - and a single app is written exactly as it always was.
        """
        return normalize_app_list(app)

    def _take_apps(self, rules: Dict, keys: Tuple[int, ...], app: str):
        """
        Take ``app``'s apps away from other rules on the same key.

        One key can only do one thing in one app. Adding F1 for blender.exe
        when another F1 rule covers "blender.exe, krita.exe" leaves that rule
        with krita.exe - the same replace-on-add that a rule with the exact
        same scope has always had. A rule left with no apps is removed.
        Caller holds the lock.
        """
        taken = set(app_list(app))
        if not taken:
            return
        signature = combo_signature(keys)
        for rule_key in list(rules):
            rule_keys, rule_app = rule_key
            if rule_key == (keys, app) or combo_signature(rule_keys) != signature:
                continue
            apps = app_list(rule_app)
            remaining = [a for a in apps if a not in taken]
            if len(remaining) == len(apps):
                continue
            rule = rules.pop(rule_key)
            if remaining:
                rule.app = ", ".join(remaining)
                rules[(rule_keys, rule.app)] = rule
            logger.info("Moved %s in %s to the new rule", self.vk_to_string(rule_keys),
                        ", ".join(sorted(taken & set(apps))))

    def find_conflict(self, source: str, app: str = "", ignore: Tuple = None) -> Optional[str]:
        """
        Describe an existing rule that would collide with ``source``.

        Returns None when the combination is free.
        """
        try:
            keys = self.parse_key_string(source)
            signature = combo_signature(keys)
        except ValueError:
            return None

        apps = set(app_list(self.normalize_app(app)))

        def overlap(rule_app: str) -> Optional[str]:
            """The scope two rules share, as text - None if they share none"""
            rule_apps = set(app_list(rule_app))
            if not apps and not rule_apps:
                return ""
            shared = apps & rule_apps
            return f" in {', '.join(sorted(shared))}" if shared else None

        with self._lock:
            for (rule_keys, rule_app), mapping in self.mappings.items():
                if (rule_keys, rule_app) == ignore or combo_signature(rule_keys) != signature:
                    continue
                scope = overlap(rule_app)
                if scope is not None:
                    return (f"{self.key_text(rule_keys)}{scope} is already remapped to "
                            f"{self.target_text(mapping)}")

            for (rule_keys, rule_app), _ in self.blocked_keys.items():
                if (rule_keys, rule_app) == ignore or combo_signature(rule_keys) != signature:
                    continue
                scope = overlap(rule_app)
                if scope is not None:
                    return f"{self.key_text(rule_keys)}{scope} is already blocked"

        return None

    def add_mapping(self, source: str, target: str, description: str = "",
                    hold: str = "", app: str = "",
                    action: str = "keys", value: str = "", as_keys: bool = False) -> bool:
        """
        Add a key mapping.

        Args:
            source: Source key(s) string (e.g., 'capslock', 'ctrl+a', 'f1')
            target: Target key(s) string (e.g., 'escape', 'ctrl+c') - only used
                when ``action`` is "keys"
            description: Optional description
            hold: Optional second role - what the key does when held down
            app: Optional executable this mapping is limited to
            action: "keys", "text", "launch" (start a program/file) or "url"
            value: The program, file, command or URL, when action is not "keys"
            as_keys: For "text": type it by pressing keys, not as characters

        Returns:
            True if mapping was added successfully
        """
        if action not in MAPPING_ACTIONS:
            logger.warning("Unknown mapping action: %s", action)
            return False

        try:
            source_keys = self.parse_key_string(source)
            hold_keys = self.parse_key_string(hold) if hold.strip() else ()
            app = self.normalize_app(app)

            if action == "keys":
                target_keys = self.parse_key_string(target)
                value = ""
            else:
                target_keys = ()
                # Whitespace is content for text (", " or a trailing space),
                # but only noise around a path or URL
                if action != "text":
                    value = value.strip()
                if not value:
                    logger.warning("A %s mapping needs a value", action)
                    return False
                if hold_keys:
                    logger.warning("Hold roles only work with the 'keys' action")
                    return False

            if hold_keys and len(source_keys) > 1:
                logger.warning("Hold actions only work on single keys, not combinations")
                return False

            # Left and right click always keep working: a rule can send them,
            # but never swallow them
            if any(vk in NO_SOURCE_VKS for vk in source_keys):
                logger.warning("Left and right click cannot be remapped away")
                return False

            mapping = KeyMapping(
                source_keys=source_keys,
                target_keys=target_keys,
                enabled=True,
                description=description or f"{source} -> {value or target}",
                hold_keys=hold_keys,
                app=app,
                action=action,
                value=value,
                as_keys=bool(as_keys) and action == "text",
            )

            with self._lock:
                self._take_apps(self.mappings, source_keys, app)
                self.mappings[(source_keys, app)] = mapping
                self._rebuild_index()

            logger.info("Added mapping: %s -> %s%s%s", source, value or target,
                        f" (hold: {hold})" if hold_keys else "",
                        f" [{app}]" if app else "")
            return True

        except ValueError as exc:
            logger.warning("Could not add mapping %r -> %r: %s", source, target, exc)
            return False

    def remove_mapping(self, source: str, app: str = "") -> bool:
        """Remove a key mapping by source key string"""
        try:
            source_keys = self.parse_key_string(source)
            key = (source_keys, self.normalize_app(app))

            with self._lock:
                if key in self.mappings:
                    del self.mappings[key]
                    self._rebuild_index()
                    logger.info("Removed mapping: %s", source)
                    return True
                else:
                    return False

        except ValueError:
            return False

    def toggle_mapping(self, source: str, app: str = "") -> bool:
        """Toggle a mapping on/off"""
        try:
            key = (self.parse_key_string(source), self.normalize_app(app))

            with self._lock:
                if key in self.mappings:
                    self.mappings[key].enabled = not self.mappings[key].enabled
                    return True
                return False

        except ValueError:
            return False

    def block_key(self, key: str, description: str = "", app: str = "") -> bool:
        """
        Block/disable a key completely (key press will be ignored).

        Args:
            key: Key(s) string to block (e.g., '/', 'ctrl+/', 'f1')
            description: Optional description
            app: Optional executable this block is limited to

        Returns:
            True if key was blocked successfully
        """
        try:
            key_codes = self.parse_key_string(key)
            app = self.normalize_app(app)

            if any(vk in NO_SOURCE_VKS for vk in key_codes):
                logger.warning("Left and right click cannot be blocked")
                return False

            blocked = BlockedKey(
                key=key_codes,
                enabled=True,
                description=description or f"Block {key}",
                app=app,
            )

            with self._lock:
                self._take_apps(self.blocked_keys, key_codes, app)
                self.blocked_keys[(key_codes, app)] = blocked
                self._rebuild_index()

            logger.info("Blocked key: %s%s", key, f" [{app}]" if app else "")
            return True

        except ValueError as exc:
            logger.warning("Could not block %r: %s", key, exc)
            return False

    def unblock_key(self, key: str, app: str = "") -> bool:
        """Unblock a previously blocked key"""
        try:
            index_key = (self.parse_key_string(key), self.normalize_app(app))

            with self._lock:
                if index_key in self.blocked_keys:
                    del self.blocked_keys[index_key]
                    self._rebuild_index()
                    logger.info("Unblocked key: %s", key)
                    return True
                else:
                    return False

        except ValueError:
            return False

    def toggle_blocked_key(self, key: str, app: str = "") -> bool:
        """Toggle a blocked key on/off"""
        try:
            index_key = (self.parse_key_string(key), self.normalize_app(app))

            with self._lock:
                if index_key in self.blocked_keys:
                    self.blocked_keys[index_key].enabled = not self.blocked_keys[index_key].enabled
                    return True
                return False

        except ValueError:
            return False

    def list_blocked_keys(self) -> List[Dict]:
        """Get a list of all blocked keys"""
        result = []
        with self._lock:
            for blocked in self.blocked_keys.values():
                result.append({
                    "key": self.vk_to_string(blocked.key),
                    "enabled": blocked.enabled,
                    "description": blocked.description,
                    "app": blocked.app,
                })
        return result

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def apply_settings(self, settings: Settings) -> bool:
        """Install global settings. Returns False if the toggle hotkey is invalid."""
        signature = None
        hotkey = settings.toggle_hotkey.strip()
        if hotkey:
            try:
                signature = combo_signature(self.parse_key_string(hotkey))
            except ValueError as exc:
                logger.warning("Invalid toggle hotkey %r: %s", hotkey, exc)
                return False

        with self._lock:
            self.settings = settings
            self._toggle_signature = signature

        logger.info("Settings applied (toggle hotkey: %s)", hotkey or "none")
        return True

    def _release_held_targets(self):
        """Release anything we are currently holding down on the user's behalf."""
        for target in self.state.suppressed_keys.values():
            if target:
                self._send_key_combination(target, key_up=True)
        self.state.suppressed_keys.clear()

        for pending in self.state.pending_dual.values():
            if pending.hold_sent:
                self._send_key_combination(pending.mapping.hold_keys, key_up=True)
        self.state.pending_dual.clear()

        # A converted numpad key still held down would otherwise stay down
        for digit in self.state.numpad_converted.values():
            self._inject_key(digit, key_up=True)
        self.state.numpad_converted.clear()
        self.state.shift_faked_up = False

    def backup_config(self, reason: str, directory: Path = None) -> Optional[Path]:
        """
        Save the current rules and settings to a timestamped safety copy.

        Called before Reset and Load, which both replace everything at once -
        so neither can lose a setup that was never saved anywhere else.
        Returns the file written, or None if it could not be written.
        """
        folder = Path(directory) if directory else CONFIG_DIR / "backups"
        stamp = time.strftime("%Y-%m-%d %H-%M-%S")
        path = folder / f"{stamp} before {reason}.json"
        counter = 2
        while path.exists():                       # two backups in the same second
            path = folder / f"{stamp} before {reason} ({counter}).json"
            counter += 1

        if not self.save_config(path):
            return None
        logger.info("Backed up the current setup to %s", path)

        # Keep the folder from growing forever
        backups = sorted(folder.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
        for old in backups[BACKUPS_KEPT:]:
            try:
                old.unlink()
            except OSError:
                logger.debug("Could not remove old backup %s", old, exc_info=True)
        return path

    def has_work(self) -> bool:
        """True when starting the hook would change anything."""
        if self.settings.blocks_only:
            # Mappings and the Copilot action are ignored in this mode, so they
            # are no reason to install a hook
            return bool(self.blocked_keys or self.settings.numpad_ignores_shift)
        return bool(self.mappings or self.blocked_keys or self.copilot.enabled
                    or self.settings.numpad_ignores_shift)

    def reset_to_defaults(self):
        """
        Wipe every rule and setting, returning the remapper to a fresh install.

        The hook keeps running if it was running - with nothing left to do it
        simply passes every key straight through.
        """
        self._release_held_targets()

        with self._lock:
            self.mappings.clear()
            self.blocked_keys.clear()
            self._rebuild_index()
            self.copilot = CopilotConfig()
            self._copilot_target = ()
            self.settings = Settings()
            self._toggle_signature = None

        self.paused = False
        logger.info("Reset to defaults")

    def set_paused(self, paused: bool):
        """Pause or resume all remapping without releasing the hook"""
        if self.paused == paused:
            return
        self.paused = paused
        # Never leave an injected key stuck down across a pause
        self._release_held_targets()
        logger.info("Remapper %s", "paused" if paused else "resumed")
        if self.on_pause_changed:
            try:
                self.on_pause_changed(paused)
            except Exception:
                logger.exception("Pause callback failed")

    def _send_key(self, vk_code: int, key_up: bool = False):
        """Send a single key (or mouse button) event using SendInput"""
        if vk_code in MOUSE_TARGET_VKS:
            self._send_mouse_button(vk_code, key_up)
            return

        flags = 0
        if key_up:
            flags |= KEYEVENTF_KEYUP
        if vk_code in EXTENDED_KEYS:
            flags |= KEYEVENTF_EXTENDEDKEY
        
        # Get scan code
        scan_code = user32.MapVirtualKeyW(vk_code, 0)
        
        inp = INPUT()
        inp.type = INPUT_KEYBOARD
        inp.union.ki.wVk = vk_code
        inp.union.ki.wScan = scan_code
        inp.union.ki.dwFlags = flags
        inp.union.ki.time = 0
        inp.union.ki.dwExtraInfo = self._injection_marker
        
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    
    def _send_mouse_button(self, vk_code: int, key_up: bool = False):
        """
        Press or release a mouse button.

        A click is a different kind of event from a keystroke, so it cannot go
        through the keyboard path. Press and release follow the physical key,
        which is what makes "hold the key to drag" work.
        """
        down, up, which = MOUSE_EVENTS[vk_code]

        event = INPUT()
        event.type = INPUT_MOUSE
        event.union.mi.dx = 0
        event.union.mi.dy = 0
        event.union.mi.mouseData = which
        event.union.mi.dwFlags = up if key_up else down
        event.union.mi.time = 0
        event.union.mi.dwExtraInfo = self._injection_marker

        user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT))

    def _send_text(self, text: str):
        """
        Type literal characters, independent of the keyboard layout.

        Each UTF-16 code unit goes out as a KEYEVENTF_UNICODE down/up pair: the
        character rides in wScan and arrives as VK_PACKET, so nothing downstream
        maps it through a layout. Characters outside the BMP (emoji) are two
        code units and are sent as both halves of the surrogate pair.

        All events go in a single SendInput call so another program's input
        cannot land in the middle of the text.
        """
        data = text.encode('utf-16-le')
        units = [int.from_bytes(data[i:i + 2], 'little') for i in range(0, len(data), 2)]
        if not units:
            return

        events = (INPUT * (len(units) * 2))()
        for index, unit in enumerate(units):
            for offset, flags in ((0, KEYEVENTF_UNICODE),
                                  (1, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)):
                event = events[index * 2 + offset]
                event.type = INPUT_KEYBOARD
                event.union.ki.wVk = 0
                event.union.ki.wScan = unit
                event.union.ki.dwFlags = flags
                event.union.ki.time = 0
                event.union.ki.dwExtraInfo = self._injection_marker

        user32.SendInput(len(events), events, ctypes.sizeof(INPUT))

    # --- sending, with or without a key delay ---------------------------

    def _key_delay(self) -> float:
        """Seconds to wait after each sent key; 0 sends at once."""
        return max(0, self.settings.key_delay_ms) / 1000

    def _inject_key(self, vk_code: int, key_up: bool = False):
        """Send one key event - now, or in turn on the sender thread."""
        if self._use_sender():
            self._queue_send(("key", vk_code, key_up))
        else:
            self._send_key(vk_code, key_up)

    def _inject_text(self, text: str):
        """Type text - in one go, or one character at a time with a key delay."""
        if self._use_sender():
            self._queue_send(("text", text))
        else:
            self._send_text(text)

    def _use_sender(self) -> bool:
        """
        Queue this send? Yes with a delay set - and also while anything is
        still queued, so that switching the delay off mid-burst can never let
        a key's release overtake its press.
        """
        if threading.current_thread() is self._send_thread:
            return False
        return bool(self._key_delay()) or self._send_queue.unfinished_tasks > 0

    # Characters that are keys of their own rather than something a layout types
    _TEXT_KEYS = {'\n': int(VirtualKey.VK_RETURN), '\t': int(VirtualKey.VK_TAB)}

    def _type_with_keys(self, text: str):
        """
        Type ``text`` by pressing the keys that produce it.

        For programs that ignore Unicode characters (Blender reads raw key
        presses). Each character becomes the key, plus Shift or AltGr, that
        types it on the active layout - the layout of the program in front,
        which is the one that will read the keys. Accented letters go through
        the layout's dead keys (´ then e), and Caps Lock is allowed for.
        A character the layout cannot type is sent as a character after all.
        """
        caps = keyboard_layout.caps_lock()
        for char in text.replace('\r\n', '\n'):
            if char == '\r':
                continue
            if char in self._TEXT_KEYS:
                presses = [(self._TEXT_KEYS[char], 0)]
            else:
                typed = keyboard_layout.char_to_key(char, active_only=True)
                presses = [typed] if typed else dead_key_sequence(keyboard_layout, char)
            if not presses:
                self._inject_text(char)
                continue
            for index, (vk, state) in enumerate(presses):
                # Caps Lock already flips the case of the letter (the last
                # press); a dead accent key before it is not a letter
                if caps and index == len(presses) - 1 and char.lower() != char.upper():
                    state ^= 0x01
                modifiers = [m for bit, m in _SHIFT_STATE_MODIFIERS if state & bit]
                for modifier in modifiers:
                    self._inject_key(modifier)
                self._inject_key(vk)
                self._inject_key(vk, key_up=True)
                for modifier in reversed(modifiers):
                    self._inject_key(modifier, key_up=True)

    def _queue_send(self, item: Tuple):
        if not (self._send_thread and self._send_thread.is_alive()):
            self._send_thread = threading.Thread(
                target=self._send_worker, name="KeyRemapperSender", daemon=True)
            self._send_thread.start()
        self._send_queue.put(item)

    def _send_worker(self):
        """
        Send queued keys in order, pausing after each one.

        One thread, one queue: a key's release can never overtake its press,
        and a rule's keys can never interleave with the next rule's.
        """
        while True:
            item = self._send_queue.get()
            try:
                delay = self._key_delay()
                if item[0] == "key":
                    self._send_key(item[1], key_up=item[2])
                    self._sleep(delay)
                elif item[0] == "text":
                    for char in item[1]:
                        self._send_text(char)
                        self._sleep(delay)
            except Exception:
                logger.exception("Could not send %r", item)
            finally:
                self._send_queue.task_done()

    def wait_for_sent_keys(self):
        """Block until every queued key has been sent (tests, shutdown)."""
        self._send_queue.join()

    def _send_key_combination(self, vk_codes: Tuple[int, ...], key_up: bool = False):
        """Send a key combination"""
        if key_up:
            # Release in reverse order
            for vk in reversed(vk_codes):
                self._inject_key(vk, key_up=True)
        else:
            # Press in order
            for vk in vk_codes:
                self._inject_key(vk, key_up=False)
    
    def _send_dummy_key(self):
        """
        Press an unassigned virtual key.

        When we swallow a key that was pressed while Windows is held down, the
        OS never sees a "real" key in between and pops the Start menu on the Win
        release. Injecting an unassigned key marks the Win press as consumed.
        """
        self._inject_key(DUMMY_KEY, key_up=False)
        self._inject_key(DUMMY_KEY, key_up=True)

    # Which physical key Windows treats a generic modifier as, when sent
    _GENERIC_SIDE = {
        int(VirtualKey.VK_SHIFT): int(VirtualKey.VK_LSHIFT),
        int(VirtualKey.VK_CONTROL): int(VirtualKey.VK_LCONTROL),
        int(VirtualKey.VK_MENU): int(VirtualKey.VK_LMENU),
    }

    def _still_held_removed(self, keys: Tuple[int, ...]) -> Tuple[int, ...]:
        """
        ``keys`` without the modifiers the user is still physically holding.

        Releasing a rule's ctrl+shift+z must not release a Ctrl and Shift the
        user is still holding down - their next key would arrive without them.
        Only the very same key counts: a held Right Ctrl does not keep the
        (left) Ctrl a rule pressed, or that one would stay stuck down.
        """
        held = self.state.active_modifiers
        return tuple(vk for vk in keys if self._GENERIC_SIDE.get(vk, vk) not in held)

    def _restore_modifiers(self, modifiers):
        """Press again the modifiers we let go of while the user holds them."""
        for vk in modifiers:
            self._inject_key(vk)
            if MODIFIER_FAMILY.get(vk) in ('win', 'alt'):
                self.state.restored_modifiers.add(vk)

    def _release_physical_modifiers(self):
        """Virtually release modifiers the user is physically holding.

        Needed before injecting a replacement combination, otherwise the held
        Shift/Win of the original chord leaks into the keys we send.
        """
        for vk in sorted(self.state.active_modifiers):
            self._inject_key(vk, key_up=True)

    def _is_injected(self, kb_struct: KBDLLHOOKSTRUCT) -> bool:
        """Check if the event was injected by us"""
        if kb_struct.flags & LLKHF_INJECTED:
            return kb_struct.dwExtraInfo == self._injection_marker
        return False

    # ------------------------------------------------------------------
    # Copilot key
    # ------------------------------------------------------------------

    def set_copilot(self, config: CopilotConfig) -> bool:
        """Install a Copilot key configuration. Returns False if it is invalid."""
        if config.mode not in COPILOT_MODES:
            logger.warning("Unknown Copilot mode: %s", config.mode)
            return False

        target: Tuple[int, ...] = ()
        if config.mode == "keys":
            try:
                target = self.parse_key_string(config.value)
            except ValueError as exc:
                logger.warning("Invalid Copilot target keys %r: %s", config.value, exc)
                return False
        elif config.mode in ("launch", "url") and not config.value.strip():
            logger.warning("Copilot mode %s needs a value", config.mode)
            return False

        with self._lock:
            self.copilot = config
            self._copilot_target = target

        logger.info("Copilot key %s: %s -> %s",
                    "enabled" if config.enabled else "disabled",
                    config.chord_text(), config.action_text())
        return True

    def _copilot_matches(self, vk_code: int, families: frozenset) -> bool:
        copilot = self.copilot
        if not copilot.enabled or copilot.mode == "passthrough":
            return False
        return vk_code == copilot.key and families == frozenset(copilot.modifiers)

    def _copilot_is_modifier_target(self) -> bool:
        """True when the Copilot key stands in for a modifier-only key."""
        target = self._copilot_target
        return bool(target) and all(
            vk in MODIFIER_VKS or vk == int(VirtualKey.VK_APPS) for vk in target
        )

    def _trigger_copilot(self, families: frozenset) -> Tuple[int, ...]:
        """
        Run the configured Copilot action. Must stay fast - we are in the hook.

        Returns the keys that are now held down and must be released when the
        Copilot key comes back up (empty for one-shot actions).
        """
        copilot = self.copilot

        # Keep the Start menu from appearing when the held Win key is released
        if 'win' in families:
            self._send_dummy_key()

        if copilot.mode == "disable":
            return ()

        if copilot.mode == "keys":
            target = self._copilot_target
            if target:
                self._release_physical_modifiers()
                self._send_key_combination(target, key_up=False)
                if self._copilot_is_modifier_target():
                    # Stand-in for Right Alt / Menu / Right Ctrl and friends:
                    # mirror the physical key so holding it holds the modifier.
                    # (Most firmware releases the chord immediately, which then
                    # behaves as a tap - the useful result either way.)
                    return target
                self._send_key_combination(target, key_up=True)
        elif copilot.mode in ("launch", "url"):
            self._release_physical_modifiers()
            self._queue_action(copilot.mode, copilot.value)

        return ()

    def _queue_action(self, action: str, value: str):
        """
        Hand a slow action to the worker thread.

        Launching a program takes far longer than Windows allows a low-level
        hook to run, so nothing of the sort happens on the hook thread.
        """
        self._ensure_action_worker()
        self._action_queue.put((action, value))

    def run_action(self, action: str, value: str, as_keys: bool = False):
        """Run an action right now (used by the Test buttons)."""
        if action == "text" and value and as_keys:
            self._type_with_keys(value)
        elif action == "text" and value:
            self._inject_text(value)
        elif action in ("launch", "url") and value.strip():
            self._queue_action(action, value)

    def _ensure_action_worker(self):
        if self._action_thread and self._action_thread.is_alive():
            return
        self._action_thread = threading.Thread(
            target=self._action_worker, name="KeyRemapperActions", daemon=True
        )
        self._action_thread.start()

    def _action_worker(self):
        """Runs launch/open actions off the hook thread."""
        while True:
            mode, value = self._action_queue.get()
            try:
                if mode == "url":
                    url = value.strip()
                    if not url.startswith(("http://", "https://", "ms-", "file:")):
                        url = "https://" + url
                    webbrowser.open(url)
                    logger.info("Opened URL: %s", url)
                elif mode == "launch":
                    self._launch(value)
            except Exception:
                logger.exception("Action failed: %s %r", mode, value)

    # "ms-settings:", "shell:AppsFolder\\...", "mailto:" - anything the shell
    # can open by protocol. Two or more characters before the colon, so a
    # drive letter ("C:\\...") can never be mistaken for a scheme.
    _URI_SCHEME = re.compile(r'^[a-zA-Z][a-zA-Z0-9+.\-]+:')

    @classmethod
    def _launch(cls, command: str):
        """Start a program, document, folder or packaged app."""
        target = command.strip().strip('"')
        if os.path.exists(target):
            os.startfile(target)  # type: ignore[attr-defined]
        elif cls._URI_SCHEME.match(target):
            # Packaged apps have no .exe to run - the shell resolves these
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            # Allows "notepad", "calc.exe" and commands with arguments
            subprocess.Popen(command, shell=True)
        logger.info("Launched: %s", command)

    # ------------------------------------------------------------------
    # Chord capture ("what does my Copilot key actually send?")
    # ------------------------------------------------------------------

    def start_capture(self, callback: Callable[[Optional["CapturedChord"]], None]) -> bool:
        """
        Swallow all keyboard input until one chord is pressed, then report it.

        The callback receives a :class:`CapturedChord` or ``None`` if the user
        pressed Escape to cancel. It runs on the hook thread, so GUI code must
        marshal back to its own thread.
        """
        if self._capture_callback is not None:
            return False

        self._capture_started_hook = not self.running
        if not self.running and not self.start():
            return False

        self._capture_callback = callback
        logger.info("Chord capture started")
        return True

    def cancel_capture(self):
        """Abort an in-progress capture without reporting a chord."""
        if self._capture_callback is not None:
            self._finish_capture(None)

    def run_copilot_action(self):
        """Run the configured Copilot action right now (used by the Test button)."""
        self._trigger_copilot(frozenset())

    def _finish_capture(self, chord):
        callback = self._capture_callback
        self._capture_callback = None
        self._capture_drain = True

        if self._capture_started_hook:
            self._capture_started_hook = False
            # Stopping the hook from inside its own callback would deadlock
            threading.Thread(target=self.stop, daemon=True).start()

        if callback:
            try:
                callback(chord)
            except Exception:
                logger.exception("Capture callback failed")

    def _handle_capture(self, vk_code: int, is_keydown: bool, family: Optional[str],
                        scan_code: int = 0) -> int:
        if is_keydown:
            if vk_code == int(VirtualKey.VK_ESCAPE) and not self.state.active_modifiers:
                logger.info("Chord capture cancelled")
                self._finish_capture(None)
            elif family is None:
                families = tuple(sort_modifiers(
                    MODIFIER_FAMILY[m] for m in self.state.active_modifiers
                ))
                chord = CapturedChord(
                    modifiers=families, vk=vk_code, scan_code=scan_code
                )
                logger.info("Chord captured: %s (%s)",
                            chord.key_string(), chord.hardware_text())
                self._finish_capture(chord)
        return 1  # swallow everything while capturing

    # ------------------------------------------------------------------
    # Dual-role (tap vs hold) keys
    # ------------------------------------------------------------------

    def _start_dual_role(self, vk_code: int, mapping: KeyMapping) -> int:
        """A dual-role key went down: emit nothing yet, wait for tap or hold."""
        if vk_code in self.state.pending_dual:
            return 1  # auto-repeat while held - still undecided
        self.state.pending_dual[vk_code] = PendingDualRole(
            mapping=mapping, pressed_at=time.monotonic()
        )
        return 1

    def _commit_dual_holds(self):
        """
        Another key was pressed while a dual-role key was down, so the
        dual-role key is being used as a modifier: send its hold role now.
        """
        for pending in self.state.pending_dual.values():
            if not pending.hold_sent:
                pending.hold_sent = True
                self._send_key_combination(pending.mapping.hold_keys, key_up=False)

    def _resolve_dual_role(self, vk_code: int) -> int:
        """The dual-role key came back up: decide between tap and hold."""
        pending = self.state.pending_dual.pop(vk_code, None)
        if pending is None:
            return 0

        if pending.hold_sent:
            self._send_key_combination(pending.mapping.hold_keys, key_up=True)
        else:
            held_ms = (time.monotonic() - pending.pressed_at) * 1000
            if held_ms <= self.settings.tap_timeout_ms:
                self._send_key_combination(pending.mapping.target_keys, key_up=False)
                self._send_key_combination(pending.mapping.target_keys, key_up=True)
            else:
                # Held on its own for a long time and never used as a modifier:
                # emit the hold role as a press so the key is never a no-op.
                self._send_key_combination(pending.mapping.hold_keys, key_up=False)
                self._send_key_combination(pending.mapping.hold_keys, key_up=True)
        return 1

    # ------------------------------------------------------------------
    # Hook
    # ------------------------------------------------------------------

    def _handle_key_event(self, vk_code: int, is_keydown: bool, is_keyup: bool,
                          scan_code: int = 0, extended: bool = False) -> bool:
        """
        Shared keyboard/mouse rule engine.

        Returns True when the event should be swallowed.
        """
        digit = self._keep_numpad_digits(vk_code, is_keydown, is_keyup, scan_code, extended)
        if digit is True:
            return True                # a fake Shift event: swallowed
        if digit:
            # The numpad key the user really pressed goes through the rules like
            # any other key; if nothing claims it, it is delivered as itself
            if not self._process_key_event(digit, is_keydown, is_keyup, scan_code):
                self._inject_key(digit, key_up=is_keyup)
            return True

        return self._process_key_event(vk_code, is_keydown, is_keyup, scan_code)

    def _keep_numpad_digits(self, vk_code: int, is_keydown: bool, is_keyup: bool,
                            scan_code: int, extended: bool):
        """
        Undo Windows' Shift+Numpad trick (see FAKE_SHIFT_SCANS).

        Returns True to swallow a fake Shift event, the numpad digit a
        navigation event really came from, or None to leave the event alone.
        """
        held = self.state.numpad_converted

        # A key converted on the way down is converted on the way up too, even
        # if the setting was switched off or the remapper paused meanwhile -
        # otherwise the digit would be left stuck down
        if is_keyup and not extended and vk_code in held:
            return held.pop(vk_code)

        if not self.settings.numpad_ignores_shift or self.paused:
            return None

        if scan_code in FAKE_SHIFT_SCANS:
            # Swallowing the fake release is what keeps Shift held in the game
            self.state.shift_faked_up = is_keyup
            return True

        if vk_code in SHIFT_VKS:
            # Windows pressing Shift again, or the user really letting go
            self.state.shift_faked_up = False
            return None

        if extended or not is_keydown:
            return None                # the real arrow cluster, and plain releases

        digit = NUMPAD_NAV_TO_DIGIT.get(vk_code)
        if digit and (self.state.shift_faked_up or vk_code in held):
            held[vk_code] = digit      # auto-repeat keeps converting while held
            return digit
        return None

    def _process_key_event(self, vk_code: int, is_keydown: bool, is_keyup: bool,
                           scan_code: int = 0) -> bool:
        """The rules themselves. Returns True when the event should be swallowed."""
        family = MODIFIER_FAMILY.get(vk_code)

        # Track physical key state
        if is_keydown:
            self.state.pressed_keys.add(vk_code)
            if family:
                self.state.active_modifiers.add(vk_code)
        elif is_keyup:
            self.state.pressed_keys.discard(vk_code)
            if family:
                self.state.active_modifiers.discard(vk_code)

        if self._capture_callback is not None:
            self._handle_capture(vk_code, is_keydown, family, scan_code)
            return True

        if self._capture_drain:
            # Swallow the tail of the captured chord (e.g. the Win/Shift
            # releases) so it cannot leak into the desktop
            if not self.state.pressed_keys:
                self._capture_drain = False
            return True

        # Modifier families currently held, excluding the key itself
        families = frozenset(
            MODIFIER_FAMILY[m] for m in self.state.active_modifiers if m != vk_code
        )

        # Pause / resume hotkey - handled even while paused
        if self._toggle_signature is not None:
            if is_keydown and (families, vk_code) == self._toggle_signature:
                self.set_paused(not self.paused)
                self.state.suppressed_keys[vk_code] = None
                return True

        # Release of a key we swallowed on the way down. This runs before the
        # pause check so a key held across a pause still gets its release.
        if is_keyup:
            if vk_code in self.state.restored_modifiers:
                self.state.restored_modifiers.discard(vk_code)
                self._send_dummy_key()
                self._inject_key(vk_code, key_up=True)
                return True
            if self._resolve_dual_role(vk_code):
                return True
            if vk_code in self.state.suppressed_keys:
                target = self.state.suppressed_keys.pop(vk_code)
                if target:
                    self._send_key_combination(self._still_held_removed(target), key_up=True)
                return True
            return False

        if self.paused or not is_keydown:
            return False

        # A real key press means any pending dual-role key is acting as a modifier
        if self.state.pending_dual and vk_code not in self.state.pending_dual:
            self._commit_dual_holds()

        # "Blocked keys only": everything that *replaces* a key steps aside,
        # so only blocking is left. The rules themselves are untouched.
        blocks_only = self.settings.blocks_only

        # 1. Copilot key
        if not blocks_only and self._copilot_matches(vk_code, families):
            self.state.suppressed_keys[vk_code] = self._trigger_copilot(families)
            return True

        app = self._foreground_exe()

        with self._lock:
            blocked = self._lookup(self._blocked_index, families, vk_code, app)
            mapping = self._lookup(self._mapping_index, families, vk_code, app)

        # 2. Blocked keys
        if blocked is not None and blocked.enabled:
            self.state.suppressed_keys[vk_code] = None
            return True

        # A text rule with typing switched off in Settings steps aside
        # entirely, so the physical key is back to doing its normal job
        if (mapping is not None and mapping.action == "text"
                and not self.settings.type_text_enabled):
            mapping = None

        if blocks_only:
            return False

        # 3. Remapped keys
        if mapping is not None and mapping.enabled:
            if mapping.action == "text":
                # Typed on every press, auto-repeat included - holding the
                # key repeats the text just as holding "." repeats a dot.
                # Held modifiers are left alone: a Unicode packet is not
                # altered by Shift, and releasing them would break whatever
                # the user types next while still holding them.
                self.state.suppressed_keys[vk_code] = None
                if 'win' in families:
                    self._send_dummy_key()
                if mapping.as_keys:
                    # Real key presses *are* changed by held modifiers - a held
                    # Ctrl would turn the text into shortcuts - so let go
                    # first, and press them again afterwards: the user is
                    # still holding them for whatever they press next
                    held = sorted(self.state.active_modifiers)
                    if 'alt' in families and 'win' not in families:
                        self._send_dummy_key()     # a bare Alt release opens menus
                    self._release_physical_modifiers()
                    self._type_with_keys(mapping.value)
                    self._restore_modifiers(held)
                else:
                    self._inject_text(mapping.value)
                return True

            if mapping.action in ("launch", "url"):
                self.state.suppressed_keys[vk_code] = None
                # Same courtesy as the Copilot key: don't let a held Windows
                # key pop the Start menu, and don't leak held modifiers into
                # whatever we are about to open.
                if 'win' in families:
                    self._send_dummy_key()
                self._release_physical_modifiers()
                self._queue_action(mapping.action, mapping.value)
                return True

            if mapping.hold_keys:
                return bool(self._start_dual_role(vk_code, mapping))
            self.state.suppressed_keys[vk_code] = mapping.target_keys
            self._send_key_combination(mapping.target_keys, key_up=False)
            return True

        return False

    def _keyboard_callback(self, nCode: int, wParam, lParam) -> int:
        """Low-level keyboard hook callback (runs on the message-loop thread)"""
        if nCode < 0:
            return user32.CallNextHookEx(None, nCode, wParam, lParam)

        try:
            kb = lParam.contents

            # Skip our own injected events
            if self._is_injected(kb):
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            if self._handle_key_event(
                kb.vkCode,
                wParam in (WM_KEYDOWN, WM_SYSKEYDOWN),
                wParam in (WM_KEYUP, WM_SYSKEYUP),
                kb.scanCode,
                bool(kb.flags & LLKHF_EXTENDED),
            ):
                return 1

        except Exception:
            logger.exception("Error in keyboard hook")

        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    def _mouse_callback(self, nCode: int, wParam, lParam) -> int:
        """
        Low-level mouse hook callback.

        Only the middle and side buttons are considered - remapping left/right
        could leave the user unable to click their way back out.
        """
        if nCode < 0 or wParam == WM_MOUSEMOVE:
            return user32.CallNextHookEx(None, nCode, wParam, lParam)

        try:
            if wParam not in (WM_MBUTTONDOWN, WM_MBUTTONUP, WM_XBUTTONDOWN, WM_XBUTTONUP):
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            ms = lParam.contents
            if ms.flags & LLKHF_INJECTED and ms.dwExtraInfo == self._injection_marker:
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            if wParam in (WM_MBUTTONDOWN, WM_MBUTTONUP):
                vk_code = int(VirtualKey.VK_MBUTTON)
            else:
                which = (ms.mouseData >> 16) & 0xFFFF
                vk_code = int(VirtualKey.VK_XBUTTON1 if which == XBUTTON1
                              else VirtualKey.VK_XBUTTON2)

            if self._handle_key_event(
                vk_code,
                wParam in (WM_MBUTTONDOWN, WM_XBUTTONDOWN),
                wParam in (WM_MBUTTONUP, WM_XBUTTONUP),
            ):
                return 1

        except Exception:
            logger.exception("Error in mouse hook")

        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    def _message_loop(self):
        """
        Own the hooks from a dedicated thread.

        A WH_KEYBOARD_LL hook is dispatched on the thread that installed it, and
        that thread must pump messages. Installing it here keeps the hook alive
        regardless of what the GUI (or a blocking CLI prompt) is doing.
        """
        self._message_thread_id = kernel32.GetCurrentThreadId()

        try:
            self.hook_callback = HOOKPROC(self._keyboard_callback)
            self.hook_handle = user32.SetWindowsHookExW(
                WH_KEYBOARD_LL, self.hook_callback, None, 0
            )
            self._hook_installed = bool(self.hook_handle)
            if not self._hook_installed:
                logger.error("SetWindowsHookEx failed (error %s)", ctypes.get_last_error())

            # The mouse hook sees every movement, so only install it when a rule
            # actually uses a mouse button
            if self._hook_installed and self._needs_mouse_hook:
                self.mouse_hook_callback = MOUSEHOOKPROC(self._mouse_callback)
                self.mouse_hook_handle = user32.SetWindowsHookExW(
                    WH_MOUSE_LL, self.mouse_hook_callback, None, 0
                )
                if not self.mouse_hook_handle:
                    logger.error("Mouse hook failed (error %s)", ctypes.get_last_error())
        finally:
            self._hook_ready.set()

        if not self._hook_installed:
            return

        msg = wintypes.MSG()
        while self.running:
            result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result == 0 or result == -1:
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self.mouse_hook_handle:
            user32.UnhookWindowsHookEx(self.mouse_hook_handle)
            self.mouse_hook_handle = None
        self.mouse_hook_callback = None

        if self.hook_handle:
            user32.UnhookWindowsHookEx(self.hook_handle)
            self.hook_handle = None
        self.hook_callback = None
        logger.info("Keyboard hook released")

    def start(self) -> bool:
        """Start the key remapper"""
        if self.running:
            return False

        self.running = True
        self.paused = False
        self._hook_ready.clear()
        self._hook_installed = False
        self.state = RemapperState()

        self.message_thread = threading.Thread(
            target=self._message_loop, name="KeyRemapperHook", daemon=True
        )
        self.message_thread.start()

        # Wait for the hook to be installed so callers get a real result
        if not self._hook_ready.wait(timeout=5.0) or not self._hook_installed:
            self.running = False
            logger.error("Key remapper failed to start")
            return False

        logger.info("Key remapper started successfully")
        return True

    def stop(self):
        """Stop the key remapper"""
        if not self.running:
            return

        self.running = False
        self.paused = False
        self._capture_callback = None
        self._capture_drain = False

        try:
            self._release_held_targets()
        except Exception:
            logger.debug("Could not release held keys on stop", exc_info=True)

        # Wake the message loop so it can unhook on its own thread
        if self._message_thread_id:
            user32.PostThreadMessageW(
                self._message_thread_id,
                0x0012,  # WM_QUIT
                0, 0
            )
            self._message_thread_id = None

        thread = self.message_thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        self.message_thread = None

        self.state = RemapperState()
        logger.info("Key remapper stopped")

    def save_config(self, filepath: Path = None) -> bool:
        """Save current mappings, blocked keys and Copilot setup to a JSON file"""
        filepath = Path(filepath) if filepath else CONFIG_FILE
        try:
            copilot = self.copilot
            settings = self.settings
            config = {
                "version": 9,
                "mappings": [
                    {
                        "source": self.vk_to_string(m.source_keys),
                        "target": self.vk_to_string(m.target_keys),
                        "action": m.action,
                        "value": m.value,
                        "as_keys": m.as_keys,
                        "hold": self.vk_to_string(m.hold_keys) if m.hold_keys else "",
                        "app": m.app,
                        "enabled": m.enabled,
                        "description": m.description
                    }
                    for m in self.mappings.values()
                ],
                "blocked_keys": [
                    {
                        "key": self.vk_to_string(b.key),
                        "app": b.app,
                        "enabled": b.enabled,
                        "description": b.description
                    }
                    for b in self.blocked_keys.values()
                ],
                "settings": {
                    "toggle_hotkey": settings.toggle_hotkey,
                    "tap_timeout_ms": settings.tap_timeout_ms,
                    "run_at_startup": settings.run_at_startup,
                    "start_minimized": settings.start_minimized,
                    "start_on_launch": settings.start_on_launch,
                    "type_text_enabled": settings.type_text_enabled,
                    "numpad_ignores_shift": settings.numpad_ignores_shift,
                    "blocks_only": settings.blocks_only,
                    "key_delay_ms": settings.key_delay_ms,
                },
                "copilot": {
                    "enabled": copilot.enabled,
                    "modifiers": list(copilot.modifiers),
                    "key": VK_TO_KEY_NAME.get(copilot.key, copilot.key),
                    "mode": copilot.mode,
                    "value": copilot.value,
                    "description": copilot.description
                }
            }

            filepath.parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)

            return True

        except OSError:
            logger.exception("Failed to save config to %s", filepath)
            return False

    def load_config(self, filepath: Path = None) -> bool:
        """Load mappings, blocked keys and Copilot setup from a JSON file"""
        if filepath is None:
            filepath = CONFIG_FILE
            # One-time migration from the old "next to the script" location
            if not filepath.exists() and LEGACY_CONFIG_FILE.exists():
                logger.info("Migrating config from %s", LEGACY_CONFIG_FILE)
                filepath = LEGACY_CONFIG_FILE
        filepath = Path(filepath)

        try:
            if not filepath.exists():
                logger.info("No config file found at %s", filepath)
                return False

            with open(filepath, 'r', encoding='utf-8') as f:
                config = json.load(f)

            # Check it really is a setup *before* clearing anything: any other
            # JSON file would otherwise wipe every rule and load nothing
            known = ("mappings", "blocked_keys", "settings", "copilot")
            if not isinstance(config, dict) or not any(k in config for k in known):
                logger.warning("%s is not a Key Remapper configuration", filepath)
                return False
            for section in ("mappings", "blocked_keys"):
                if not isinstance(config.get(section, []), list):
                    logger.warning("%s has a malformed %s section", filepath, section)
                    return False

            with self._lock:
                self.mappings.clear()
                self.blocked_keys.clear()
                self._rebuild_index()

            # Load mappings
            for mapping_data in config.get("mappings", []):
                source = mapping_data.get("source", "")
                target = mapping_data.get("target", "")
                description = mapping_data.get("description", "")
                hold = mapping_data.get("hold", "")
                app = mapping_data.get("app", "")
                # Configs from before v5 have no action - they all send keys
                action = mapping_data.get("action", "keys")
                value = mapping_data.get("value", "")

                if not source or (action == "keys" and not target):
                    continue

                if self.add_mapping(source, target, description, hold=hold, app=app,
                                    action=action, value=value,
                                    as_keys=bool(mapping_data.get("as_keys", False))):
                    # Handle enabled state
                    if not mapping_data.get("enabled", True):
                        self.toggle_mapping(source, app)

            # Load blocked keys
            for blocked_data in config.get("blocked_keys", []):
                key = blocked_data.get("key", "")
                description = blocked_data.get("description", "")
                app = blocked_data.get("app", "")

                if key:
                    self.block_key(key, description, app=app)

                    # Handle enabled state
                    if not blocked_data.get("enabled", True):
                        self.toggle_blocked_key(key, app)

            # Load Copilot key setup
            self.set_copilot(copilot_from_dict(config.get("copilot")))

            # Load global settings
            self.apply_settings(settings_from_dict(config.get("settings")))

            logger.info("Loaded config from %s", filepath)
            return True

        except (OSError, ValueError):
            logger.exception("Failed to load config from %s", filepath)
            return False

    def list_mappings(self) -> List[Dict]:
        """Get a list of all current mappings"""
        result = []
        with self._lock:
            for mapping in self.mappings.values():
                result.append({
                    "source": self.vk_to_string(mapping.source_keys),
                    "target": self.vk_to_string(mapping.target_keys),
                    "action": mapping.action,
                    "value": mapping.value,
                    "as_keys": mapping.as_keys,
                    "display_target": self.target_text(mapping),
                    "hold": self.vk_to_string(mapping.hold_keys) if mapping.hold_keys else "",
                    "app": mapping.app,
                    "enabled": mapping.enabled,
                    "description": mapping.description
                })
        return result


# A private handle so GetLastError is reliable. The module-wide `kernel32`
# is not loaded with use_last_error, and ctypes only preserves the error code
# for libraries that are.
_kernel32_err = ctypes.WinDLL('kernel32', use_last_error=True)
_kernel32_err.CreateMutexW.restype = wintypes.HANDLE
_kernel32_err.CreateMutexW.argtypes = [wintypes.LPCVOID, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32_err.CreateEventW.restype = wintypes.HANDLE
_kernel32_err.CreateEventW.argtypes = [wintypes.LPCVOID, wintypes.BOOL, wintypes.BOOL,
                                       wintypes.LPCWSTR]
_kernel32_err.OpenEventW.restype = wintypes.HANDLE
_kernel32_err.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32_err.SetEvent.argtypes = [wintypes.HANDLE]
_kernel32_err.WaitForSingleObject.restype = wintypes.DWORD
_kernel32_err.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32_err.CloseHandle.argtypes = [wintypes.HANDLE]

ERROR_ALREADY_EXISTS = 183
EVENT_MODIFY_STATE = 0x0002
WAIT_OBJECT_0 = 0
INFINITE = 0xFFFFFFFF


class SingleInstance:
    """
    Keeps one copy of the app running at a time.

    The first instance owns a named mutex and waits on a named event. A second
    one finds the mutex taken, signals the event and exits - so launching the
    app again while it sits hidden in the tray brings that window back instead
    of starting a second keyboard hook.

    Both names are scoped to the logon session, which needs no elevation:
    two different users can each run their own copy.
    """

    def __init__(self, scope: str = APP_NAME):
        # `scope` names the pair of objects. Anything other than the default is
        # a private namespace - which is how the tests avoid colliding with a
        # copy of the app the developer happens to have running.
        self.mutex_name = f"Local\\{scope}_instance"
        self.event_name = f"Local\\{scope}_show"
        self._mutex = None
        self._event = None
        self._thread = None
        self.is_first = True

    def acquire(self) -> bool:
        """True when we are the only copy. False means one is already running."""
        try:
            self._mutex = _kernel32_err.CreateMutexW(None, False, self.mutex_name)
            already = ctypes.get_last_error() == ERROR_ALREADY_EXISTS
        except OSError:
            logger.debug("Could not create the instance mutex", exc_info=True)
            return True

        # A mutex we could not create at all must never stop the app starting
        self.is_first = True if not self._mutex else not already
        if not self.is_first:
            # CreateMutexW hands back a handle even when the object already
            # exists. Drop it now so this copy does not keep the mutex alive
            # past the moment it gives up.
            _kernel32_err.CloseHandle(self._mutex)
            self._mutex = None
            logger.info("Another instance is already running")
        return self.is_first

    def signal_existing(self) -> bool:
        """Ask the copy that is already running to show its window."""
        handle = _kernel32_err.OpenEventW(EVENT_MODIFY_STATE, False, self.event_name)
        if not handle:
            logger.info("The running instance did not answer")
            return False
        try:
            return bool(_kernel32_err.SetEvent(handle))
        finally:
            _kernel32_err.CloseHandle(handle)

    def listen(self, callback: Callable[[], None]):
        """Call *callback* (on a worker thread) whenever another copy starts."""
        # Auto-reset, initially unsignalled
        self._event = _kernel32_err.CreateEventW(None, False, False, self.event_name)
        if not self._event:
            logger.debug("Could not create the instance event")
            return

        def wait():
            while True:
                if _kernel32_err.WaitForSingleObject(self._event, INFINITE) != WAIT_OBJECT_0:
                    return
                try:
                    callback()
                except Exception:
                    logger.exception("Instance callback failed")

        self._thread = threading.Thread(
            target=wait, name="KeyRemapperInstance", daemon=True
        )
        self._thread.start()

    def release(self):
        for handle in (self._event, self._mutex):
            if handle:
                try:
                    _kernel32_err.CloseHandle(handle)
                except OSError:
                    pass
        self._event = self._mutex = None


STARTUP_REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup_command(minimized: bool = True) -> str:
    """The command Windows should run at logon."""
    if getattr(sys, 'frozen', False):
        command = f'"{sys.executable}"'
    else:
        gui = Path(__file__).parent / "key_remapper_gui.py"
        command = f'"{sys.executable}" "{gui}"'
    return f"{command} --minimized" if minimized else command


def set_run_at_startup(enabled: bool, minimized: bool = True) -> bool:
    """Add or remove the logon entry under HKCU (no elevation needed)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REGISTRY_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ,
                                  startup_command(minimized))
                logger.info("Run at startup enabled")
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                    logger.info("Run at startup disabled")
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        logger.exception("Could not update the run-at-startup entry")
        return False


def is_run_at_startup() -> bool:
    """Whether the logon entry currently exists."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REGISTRY_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
        return True
    except OSError:
        return False


def check_admin() -> bool:
    """
    Check if running with administrator privileges.

    Informational only: the remapper works fine unelevated. Elevation is only
    needed to affect windows that themselves run elevated.
    """
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def _wrap_notice(text: str, width: int = 68) -> List[str]:
    """Wrap a notice for the text-mode menus."""
    words, lines, current = text.split(), [], ""
    for word in words:
        if current and len(current) + 1 + len(word) > width:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    return lines


def capture_chord(remapper: "KeyRemapper", timeout: float = 15.0) -> Optional[CapturedChord]:
    """Block until one chord is captured. Returns None on cancel or timeout."""
    result: List[Optional[CapturedChord]] = []
    done = threading.Event()

    def on_chord(chord):
        result.append(chord)
        done.set()

    if not remapper.start_capture(on_chord):
        return None
    if not done.wait(timeout=timeout):
        remapper.cancel_capture()
        return None
    return result[0] if result else None


def print_available_keys():
    """Print all available key names"""
    print("\n=== Available Key Names ===\n")
    
    categories = {
        "Letters": [k for k in KEY_NAME_TO_VK.keys() if len(k) == 1 and k.isalpha()],
        "Numbers": [k for k in KEY_NAME_TO_VK.keys() if len(k) == 1 and k.isdigit()],
        "Function Keys": [k for k in KEY_NAME_TO_VK.keys() if k.startswith('f') and k[1:].isdigit()],
        "Modifiers": ['shift', 'lshift', 'rshift', 'ctrl', 'lctrl', 'rctrl',
                      'alt', 'lalt', 'ralt', 'win', 'lwin', 'rwin'],
        "Navigation": ['up', 'down', 'left', 'right', 'home', 'end', 'pageup', 'pgup', 'pagedown', 'pgdn'],
        "Special": ['escape', 'esc', 'tab', 'capslock', 'caps', 'space', 'enter', 'return', 'backspace', 'delete', 'insert', 'apps'],
        "Numpad": [k for k in KEY_NAME_TO_VK.keys() if k.startswith('num')],
        "Media": ['playpause', 'nexttrack', 'prevtrack', 'mediastop', 'mute',
                  'volumeup', 'volumedown', 'calculator', 'mail', 'mediaselect',
                  'launchapp1', 'launchapp2', 'sleep'],
        "Browser": [k for k in KEY_NAME_TO_VK.keys() if k.startswith('browser')],
        "Mouse": ['mouse3', 'middleclick', 'mouse4', 'mouse5',
                  'leftclick', 'mouse1', 'rightclick', 'mouse2'],
    }
    
    for category, keys in categories.items():
        available = [k for k in keys if k in KEY_NAME_TO_VK]
        if available:
            print(f"{category}:")
            print(f"  {', '.join(sorted(available))}")
            print()

    print("Punctuation (key positions; what each types on your keyboard layout):")
    punctuation = next(g for g in key_reference() if g["title"] == "Punctuation")
    for key in punctuation["keys"]:
        typed = f"  - types {key['typed']}" if key["typed"] else ""
        print(f"  {key['name']:<10} {key['label']}{typed}")
    print("  Or type the symbol itself (ñ, <, ç, +): it becomes the key that types it.")
    print()

    print("Anything else your keyboard sends:")
    print("  vk0x5D / vk93 - a raw virtual key code, as 🎯 Detect reports it")
    print()
    print("A note on the Fn key:")
    for line in _wrap_notice(FN_KEY_NOTICE, 68):
        print(f"  {line}")
    print()


def configure_copilot_cli(remapper: KeyRemapper):
    """Text-mode Copilot key configuration."""
    copilot = remapper.copilot

    print("\n" + "=" * 50)
    print("Copilot Key")
    print("=" * 50)
    print("The Copilot key does not have its own scan code - the keyboard")
    print(f"firmware sends a chord. Current chord: {copilot.chord_text()}")
    print("(the default, SHIFT+WIN+F23, is what almost every OEM uses)")
    print()
    print("  1. Detect my Copilot key")
    print("  2. Disable it")
    print("  3. Send other key(s) instead")
    print("  4. Launch a program")
    print("  5. Open a URL")
    print("  6. Leave it alone (pass through)")
    print("  0. Back")

    choice = input("\nEnter choice: ").strip()

    if choice == '1':
        print("\nPress your Copilot key now (Escape cancels)...")
        chord = capture_chord(remapper)
        if chord:
            copilot = CopilotConfig(
                enabled=copilot.enabled, modifiers=chord.modifiers, key=chord.vk,
                mode=copilot.mode, value=copilot.value
            )
            remapper.set_copilot(copilot)
            remapper.save_config()
            print(f"\n✓ Detected: {copilot.chord_text()}  ({chord.hardware_text()})")
        else:
            print("Cancelled or timed out.")

    elif choice in ('2', '3', '4', '5', '6'):
        mode = {'2': 'disable', '3': 'keys', '4': 'launch',
                '5': 'url', '6': 'passthrough'}[choice]
        value = ""
        if mode == 'keys':
            value = input("Key(s) to send (e.g. ctrl+shift+p): ").strip()
        elif mode == 'launch':
            value = input("Program or file to launch: ").strip()
        elif mode == 'url':
            value = input("URL to open: ").strip()

        updated = CopilotConfig(
            enabled=(mode != 'passthrough'),
            modifiers=copilot.modifiers,
            key=copilot.key,
            mode=mode,
            value=value,
        )
        if remapper.set_copilot(updated):
            remapper.save_config()
            print(f"\n✓ Copilot key: {updated.action_text()}")
        else:
            print("\n✗ Invalid value.")

    if choice != '0':
        input("\nPress Enter to continue...")


def interactive_menu(remapper: KeyRemapper):
    """Interactive command-line menu"""
    
    def clear_screen():
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def print_menu():
        clear_screen()
        print("=" * 50)
        print(f"       WINDOWS KEY REMAPPER v{__version__}")
        print("       Built by Li Fan")
        print("=" * 50)

        if not remapper.running:
            status = "🔴 STOPPED"
        elif remapper.paused:
            status = "🟠 PAUSED"
        else:
            status = "🟢 ACTIVE"
        print(f"\nStatus: {status}")
        print(f"Active Mappings: {len(remapper.mappings)} | Blocked Keys: {len(remapper.blocked_keys)}")
        copilot = remapper.copilot
        print(f"Copilot Key: {copilot.chord_text()} -> "
              f"{copilot.action_text() if copilot.enabled else 'not managed'}")
        print()
        print("=== Key Mappings ===")
        print("  1. Add mapping")
        print("  2. Remove mapping")
        print("  3. List mappings")
        print("  4. Toggle mapping on/off")
        print()
        print("=== Block Keys (Gaming) ===")
        print("  5. Block a key (disable completely)")
        print("  6. Unblock a key")
        print("  7. List blocked keys")
        print("  8. Toggle blocked key on/off")
        print()
        print("=== Copilot Key ===")
        print("  9. Configure the Copilot key")
        print()
        print("=== Control ===")
        print("  S. Start remapper")
        print("  X. Stop remapper")
        print("  P. Pause/resume (keeps the hook installed)")
        print("  W. Save configuration")
        print("  L. Load configuration")
        print("  K. Show available keys")
        print("  0. Exit")
        print()
    
    while True:
        try:
            print_menu()
            choice = input("Enter choice: ").strip()
            
            if choice == '1':
                print("\nAdd New Mapping")
                print("-" * 30)
                print("Format: key or modifier+key (e.g., 'capslock', 'ctrl+a', 'shift+f1')")
                source = from_typed(input("Source key(s): "))
                if not source:
                    continue

                print("\nWhat should it do?")
                print("  1. Send other key(s)   2. Type text (ignores keyboard layout)")
                print("  3. Launch a program or app   4. Open a website")
                action = {'2': 'text', '3': 'launch', '4': 'url'}.get(
                    input("Choice [1]: ").strip(), 'keys')

                target = value = hold = ""
                if action == 'keys':
                    target = from_typed(input("Target key(s): "))
                    if not target:
                        continue
                    hold = from_typed(input("When held instead (optional, single keys only): "))
                elif action == 'text':
                    # Not stripped: a trailing space or ", " is intentional
                    value = input("Text to type (exactly as entered): ")
                    if not value:
                        continue
                elif action == 'launch':
                    print("\nCommon apps: " + ", ".join(name for name, _ in COMMON_APPS))
                    value = input("Program, file or app (name or full path): ").strip()
                    match = next((cmd for name, cmd in COMMON_APPS
                                  if name.lower() == value.lower()), None)
                    value = match or value
                    if not value:
                        continue
                else:
                    value = input("URL to open: ").strip()
                    if not value:
                        continue

                app = input("Only in this app (optional, e.g. game.exe): ").strip()
                desc = input("Description (optional): ").strip()

                conflict = remapper.find_conflict(source, app)
                if conflict:
                    print(f"\n⚠️  {conflict}")
                    if input("Replace it? (y/N): ").strip().lower() != 'y':
                        input("\nCancelled. Press Enter to continue...")
                        continue

                if remapper.add_mapping(source, target, desc, hold=hold, app=app,
                                        action=action, value=value):
                    print("\n✓ Mapping added successfully!")
                    remapper.save_config()
                else:
                    print("\n✗ Failed to add mapping. Check the key names.")
                    print("  (hold actions only work on single keys, and only")
                    print("   when the mapping sends keys)")
                input("\nPress Enter to continue...")
                
            elif choice == '2':
                mappings = remapper.list_mappings()
                if not mappings:
                    print("\nNo mappings configured.")
                else:
                    print("\nCurrent Mappings:")
                    for i, m in enumerate(mappings, 1):
                        status = "✓" if m['enabled'] else "✗"
                        scope = f" [{m['app']}]" if m['app'] else ""
                        print(f"  {i}. [{status}] {key_label(m['source'])} -> "
                              f"{m['display_target']}{scope}")

                    source = from_typed(input("\nEnter source key to remove (or 'cancel'): "))
                    if source.lower() != 'cancel':
                        app = input("Which app (blank for the global rule): ").strip()
                        if remapper.remove_mapping(source, app):
                            print("✓ Mapping removed!")
                            remapper.save_config()
                        else:
                            print("✗ Mapping not found.")
                input("\nPress Enter to continue...")
                
            elif choice == '3':
                mappings = remapper.list_mappings()
                print("\n" + "=" * 40)
                print("Current Mappings:")
                print("=" * 40)
                if not mappings:
                    print("  No mappings configured.")
                else:
                    for m in mappings:
                        status = "ENABLED" if m['enabled'] else "DISABLED"
                        extras = []
                        if m['hold']:
                            extras.append(f"hold: {m['hold']}")
                        if m['app']:
                            extras.append(f"only in {m['app']}")
                        suffix = f" ({', '.join(extras)})" if extras else ""
                        print(f"  {key_label(m['source'])} -> {m['display_target']}{suffix} [{status}]")
                        if m['description']:
                            print(f"    Description: {m['description']}")
                input("\nPress Enter to continue...")
                
            elif choice == '4':
                source = from_typed(input("Enter source key to toggle: "))
                app = input("Which app (blank for the global rule): ").strip()
                if remapper.toggle_mapping(source, app):
                    print("✓ Mapping toggled!")
                    remapper.save_config()
                else:
                    print("✗ Mapping not found.")
                input("\nPress Enter to continue...")
            
            # === Block Keys Section ===
            elif choice == '5':
                print("\nBlock a Key (Disable Completely)")
                print("-" * 30)
                print("This will completely disable a key - useful for gaming.")
                print("Format: key or modifier+key (e.g., '/', 'ctrl+/', 'f1')")
                key = from_typed(input("Key to block: "))
                if not key:
                    continue
                app = input("Only in this app (optional, e.g. game.exe): ").strip()
                desc = input("Description (optional): ").strip()

                if remapper.block_key(key, desc, app=app):
                    print(f"\n✓ Key '{key}' is now blocked!")
                    remapper.save_config()
                else:
                    print("\n✗ Failed to block key. Check the key name.")
                input("\nPress Enter to continue...")
                
            elif choice == '6':
                blocked = remapper.list_blocked_keys()
                if not blocked:
                    print("\nNo keys are currently blocked.")
                else:
                    print("\nCurrently Blocked Keys:")
                    for i, b in enumerate(blocked, 1):
                        status = "✓" if b['enabled'] else "✗"
                        scope = f" [{b['app']}]" if b['app'] else ""
                        print(f"  {i}. [{status}] {key_label(b['key'])}{scope} - {b['description']}")

                    key = from_typed(input("\nEnter key to unblock (or 'cancel'): "))
                    if key.lower() != 'cancel':
                        app = input("Which app (blank for the global rule): ").strip()
                        if remapper.unblock_key(key, app):
                            print(f"✓ Key '{key}' unblocked!")
                            remapper.save_config()
                        else:
                            print("✗ Key not found in blocked list.")
                input("\nPress Enter to continue...")
                
            elif choice == '7':
                blocked = remapper.list_blocked_keys()
                print("\n" + "=" * 40)
                print("Blocked Keys:")
                print("=" * 40)
                if not blocked:
                    print("  No keys are currently blocked.")
                else:
                    for b in blocked:
                        status = "ENABLED" if b['enabled'] else "DISABLED"
                        print(f"  {key_label(b['key'])} [{status}]")
                        if b['description']:
                            print(f"    Description: {b['description']}")
                input("\nPress Enter to continue...")
                
            elif choice == '8':
                key = from_typed(input("Enter blocked key to toggle: "))
                app = input("Which app (blank for the global rule): ").strip()
                if remapper.toggle_blocked_key(key, app):
                    print("✓ Blocked key toggled!")
                    remapper.save_config()
                else:
                    print("✗ Key not found in blocked list.")
                input("\nPress Enter to continue...")
            
            # === Copilot Section ===
            elif choice == '9':
                configure_copilot_cli(remapper)

            # === Control Section ===
            elif choice.lower() == 's':
                if remapper.running:
                    print("Remapper is already running.")
                elif not remapper.has_work():
                    print("Nothing to do yet - add a mapping, a blocked key or a Copilot action.")
                else:
                    if remapper.start():
                        print("\n✓ Remapper started!")
                        print("Your key mappings and blocks are now active.")
                    else:
                        print("\n✗ Failed to start remapper.")
                input("\nPress Enter to continue...")
                
            elif choice.lower() == 'x':
                remapper.stop()
                print("\n✓ Remapper stopped.")
                input("\nPress Enter to continue...")

            elif choice.lower() == 'p':
                if not remapper.running:
                    print("\nRemapper is not running.")
                else:
                    remapper.set_paused(not remapper.paused)
                    print(f"\n✓ Remapper {'paused' if remapper.paused else 'resumed'}.")
                input("\nPress Enter to continue...")
                
            elif choice.lower() == 'w':
                if remapper.save_config():
                    print(f"\n✓ Configuration saved to {CONFIG_FILE}")
                else:
                    print("\n✗ Failed to save configuration.")
                input("\nPress Enter to continue...")
                
            elif choice.lower() == 'l':
                if remapper.load_config():
                    print(f"\n✓ Configuration loaded from {CONFIG_FILE}")
                else:
                    print("\n✗ Failed to load configuration (file may not exist).")
                input("\nPress Enter to continue...")
                
            elif choice.lower() == 'k':
                print_available_keys()
                input("\nPress Enter to continue...")
                
            elif choice == '0':
                remapper.stop()
                print("\nGoodbye!")
                break
                
            else:
                print("Invalid choice.")
                input("\nPress Enter to continue...")
                
        except KeyboardInterrupt:
            print("\n\nInterrupted. Stopping remapper...")
            remapper.stop()
            break
        except Exception:
            input("\nPress Enter to continue...")


def main():
    """Main entry point"""
    print("Initializing Key Remapper...")

    # Create remapper instance
    remapper = KeyRemapper()
    
    # Try to load existing config
    remapper.load_config()
    
    # Run interactive menu
    interactive_menu(remapper)


if __name__ == "__main__":
    main()
