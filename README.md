# Key Remapper for Windows 11 and 10

**A free, open-source keyboard remapper and key blocker for Windows 11 and Windows 10.** Remap
any key to another key or shortcut, block keys in games, remap or disable the Copilot key, launch
apps from a key, and give keys different jobs in different apps, such as Blender, Photoshop, Clip
Studio Paint, Krita or a game. Works with Spanish, German, French, UK and other non-US keyboard
layouts. One portable `.exe`, no install and no admin rights needed.

**Jump to:** [Download](#installation) · [Copilot key](#-copilot-key) ·
[Non-US keyboards](#-non-us-keyboards-spanish-german-french-uk) ·
[Type text and Blender](#-type-text-layout-independent) · [Per-app shortcuts](#per-app-profiles) ·
[Troubleshooting](#troubleshooting)

Remap keys, including dual-role keys that do one thing when tapped and another when held:
<br><img width="584" height="506" alt="Key Remapper key mappings tab: remap keys and shortcuts on Windows 11" src="https://github.com/user-attachments/assets/7ae9b9cc-cdc3-4032-87db-f1825fc8ea77" />

Block keys to prevent unintentional keypress:
<br><img width="583" height="510" alt="Key Remapper blocked keys tab: disable keys on Windows" src="https://github.com/user-attachments/assets/0a21861c-d65a-4594-9f82-c0a541bbb47b" />

Complete Co-Pilot Key Remapping & Customization (Or disable forever):
<br><img width="586" height="551" alt="Key Remapper Copilot key tab: remap or disable the Copilot key" src="https://github.com/user-attachments/assets/02cc619d-99ea-4217-bd30-53a4976926b7" />

Option to auto-start at launch for uninterruped remapping and key blocking:
<br><img width="582" height="635" alt="Key Remapper settings: start with Windows, pause hotkey and typing options" src="https://github.com/user-attachments/assets/81ecb5f4-b0b5-4928-8afc-354fe5a88873" />

Easily visualize all available mapping options:
<br><img width="480" height="682" alt="Key Remapper key reference listing every key name by category" src="https://github.com/user-attachments/assets/3179efcf-df99-4eb7-9d1e-56607e0335d5" />

Ignore keyboard layout to map special characters to modifier keys:
<br><img width="375" height="530" alt="Type text rule that types the same character in every keyboard layout" src="https://github.com/user-attachments/assets/ba9d31f5-8f9a-45db-bc74-fb94d2584b7a" />

**Version 2.9** | Built by Li Fan, 2026

📥 **Download**: Grab `KeyRemapper.exe` from the
[latest release](https://github.com/linkmodo/key_remapper/releases/latest) — a single file, no
Python needed. Windows will show a SmartScreen warning the first time.

Runs as a normal user. Administrator rights are only needed if you want it to affect
windows that themselves run elevated (some games, Task Manager, etc.).

> *Created out of frustration at being unable to disable or remap keys within a particular game.*

## ✨ What's New in Version 2.9

- **One rule for several apps** — type `blender.exe, krita.exe` in *Only in these apps* and the
  rule works in both. Existing single-app rules are unchanged.
  See [Per-app profiles](#per-app-profiles)
- **Type text works in Blender** — tick *Send as key presses* on a Type text rule and it presses
  the keys that type each character, instead of sending characters that Blender ignores.
  See [Type text does nothing in Blender](#type-text-does-nothing-in-blender-or-a-game)
- **Delay between sent keys** — a Settings option for programs that miss keys sent all at once.
  Off by default. See [A mapping works everywhere except one program](#a-mapping-works-everywhere-except-one-program)
- **Modifiers you hold stay held** — hold Ctrl+Shift, tap a key whose rule sends
  `ctrl+shift+z`, and Ctrl+Shift are still down for the next key you press. Before, releasing the
  rule released them too, so the next key arrived without them
- **Fixed: 🎯 Detect added `alt+` to every key** when NumLock was on and a key was pressed
  without clicking *Start capturing* first. Windows reports NumLock in the same bit some systems
  use for Alt, and that bit was read as Alt
- **262 unit tests**, up from 221

## ✨ What's New in Version 2.8

- **Spanish and other non-US keyboards** — type `ñ`, `<`, `ç`, `º`, `¡` or `+` straight into any
  key field and it becomes the key that types it on *your* keyboard layout. The extra key
  beside Left Shift (`< >` on Spanish, German and French keyboards) has a name at last:
  `oem102`. See [Non-US keyboards](#-non-us-keyboards-spanish-german-french-uk)
- **Keys are shown as your keyboard prints them** — on a Spanish layout the rule lists,
  🎯 Detect and the key picker say `Ñ` where they used to say `` ` ``. Nothing changes on a
  US keyboard, and saved setups keep working unchanged
- **221 unit tests**, up from 195

## ✨ What's New in Version 2.7

- **Select several rules at once** — click rows in Key Mappings or Blocked Keys to build up a
  selection (click again to deselect), then **Remove Selected** or **Toggle On/Off** acts on all
  of them. The toolbar shows how many are selected and has a **✖ Clear selection** button.
  See [Selecting several rules](#-selecting-several-rules)
- **Blocked keys only** — a Settings option that keeps every blocked key working and ignores
  every mapping, for using the app purely as a key blocker without deleting your mappings.
  See [Blocked keys only](#-blocked-keys-only)
- **A key can press a mouse button** — `rshift` → `rightclick`, `lshift` → `leftclick`,
  `f13` → `mouse4`. Hold the key and the button stays down, so dragging works. Left and right
  click can be sent but never remapped away, so clicking always works.
  See [A key as a mouse button](#-a-key-as-a-mouse-button)
- **195 unit tests**, up from 166

## ✨ What's New in Version 2.6

- **Numpad stays a numpad while Shift is held** — with NumLock on, Windows turns
  Shift+Numpad into arrow keys and briefly releases Shift, which breaks numpad bindings
  and drops a held sprint or crouch. A new **Settings → Gaming** option stops both.
  Off by default. See [Numpad + Shift in games](#-numpad--shift-in-games)
- **Start works for every kind of setup** — the remapper used to refuse to start unless at
  least one mapping or block existed, which locked out Copilot-key-only setups; it now
  starts whenever there is anything for it to do
- **Nothing replaces your setup without a backup** — Reset and Load now save a timestamped
  copy of your current setup first (the last 10 are kept in
  `%APPDATA%\KeyRemapper\backups`)
- **Save Config makes a real copy** — it suggests your Documents folder and refuses to save over
  the live settings file, which Reset and every change overwrite. Previously its default
  *was* that file, so a "backup" made with the defaults could be wiped by the next Reset
- **Load Config sticks** — a loaded setup now becomes the live one and is still there after a
  restart, and the Settings tab updates to match (before, the next Apply could quietly put the
  old settings back). Files that aren't a Key Remapper setup are refused without touching
  anything
- **Closing the window can be cancelled** — the "keep running in the tray?" prompt now has
  a Cancel button, and its X works; before, the X was greyed out and there was no way back
- **166 unit tests**, up from 135, plus a live check against real Windows input

## ✨ What's New in Version 2.5.1

- **A proper key reference** — 📋 Show Keys now opens every key name grouped by category
  (letters, modifiers, navigation, punctuation, numpad, media, browser, mouse…) with a
  plain-English description, the alternative names each key accepts, and a search box
- **⌨ beside every key field** in Add Mapping and Block Key opens the same list, and
  clicking keys fills the field for you: click `ctrl`, then `s`, and the field reads
  `ctrl+s`. *Remove last* and *Clear* undo mistakes; mouse buttons are greyed out where
  they can't be used

## ✨ What's New in Version 2.5

- **Type text that ignores your keyboard layout** — a new *Type text* action sends
  characters instead of keys, so switching between, say, English and Russian no longer
  changes what a remapped key types. Map Right Ctrl to `.` and Shift+Right Ctrl to `,`
  and you have a dedicated period/comma key in every layout.
  See [Type text](#-type-text-layout-independent)
- **Basic text expansion for free** — the same action types whole strings: an email
  address, a signature, a snippet
- **A switch to pause it all** — Settings → *Typing text* turns every text rule off and
  on again at once; the rules are kept and show as *(off)* while paused
- **Clearer buttons** — whichever of Start/Stop is inactive keeps readable text on a
  darker fill, and gray buttons now light up blue on hover instead of a barely
  different gray
- **127 unit tests**, up from 104

## ✨ What's New in Version 2.4

- **A key can now launch an app** — set a mapping's action to *Launch a program or
  app* and pick Calculator, File Explorer, Terminal and friends from a list, browse
  for any `.exe`, or paste a `shell:AppsFolder\…` link for a Store app.
  *Open a website* does the same for URLs. See [Launch an app from a key](#-launch-an-app-from-a-key)
- **A picker for volume, media and function keys** — Mute, Volume Up/Down, Play/Pause,
  F1–F24, Copy/Paste and the browser keys are two clicks away instead of a name you
  had to know
- **Keys with no name are mappable** — 🎯 Detect writes `vk0x5D` for anything exotic
  your keyboard sends instead of giving up. This is what makes most Fn combinations
  usable, since Fn itself is invisible — see [The Fn key](#-the-fn-key)
- **Detect shows the raw hardware code** (`vk 0x7B · scan 0x58`), which is the only way
  to tell two keys that share a virtual key code apart
- **Only one copy runs at a time** — launching the app while it sits in the tray reopens
  that window instead of installing a second keyboard hook
- **It says when it hides** — minimising to the tray shows a notification once per run,
  so a hidden app never looks like it crashed
- **104 unit tests**, up from 58

## ✨ What's New in Version 2.3

- **Scrollbars only appear when there is something to scroll** — every panel hides its
  scrollbar while the content fits
- **Reset everything to defaults** — one button in Settings clears all rules, the Copilot
  action and every setting, and removes the logon entry
- **Nothing is blocked out of the box.** A stale development config meant `/` could arrive
  pre-blocked; a fresh install now starts completely empty
- **Rewritten Help/About** — leads with what the app does, with the project link and a
  ☕ Donate button at the end

## ✨ What's New in Version 2.2

- **Give the Copilot key back its old job**: one click turns it into **Right Alt**, **Windows**,
  **Menu ▤** or **Right Ctrl** — whichever key your laptop sacrificed for it
- **Per-app profiles**: scope any mapping or block to a single executable, so `F1` can mean one
  thing in your game and nothing anywhere else
- **Tap vs hold (dual-role keys)**: CapsLock can send Escape when tapped and act as Ctrl when held
- **Pause hotkey**: suspend every mapping without stopping the remapper, from a hotkey or the tray
- **Mouse side buttons** (`mouse3`/`mouse4`/`mouse5`) usable as sources
- **Run at logon** and **start hidden in the tray**, with a new **Settings** tab
- **Edit mappings in place** (double-click a row) with conflict warnings before you overwrite
- **🎯 Detect now uses the low-level hook**, so Win, F13-F24 and Copilot combinations are
  detectable instead of "type it manually"
- **58 unit tests** covering the rule engine, including the Copilot chord and the mouse hook

## ✨ What's New in Version 2.1

- **Copilot Key tab**: detect what your laptop's Copilot key actually sends, then disable it,
  send different keys, or launch any program, file or website — see [Copilot Key](#-copilot-key)
- **Modifier combinations now work**: `ctrl+`/`shift+`/`alt+`/`win+` combos are matched by
  modifier *family*, so the left/right key the hardware reports no longer matters.
  (Previously any combination involving a modifier silently never fired.)
- **Config and log moved to `%APPDATA%\KeyRemapper\`** so settings survive updates and work
  from a one-file `.exe`. An existing `key_remap_config.json` next to the app is migrated once.
- **Hook runs on its own thread**: a busy or blocked UI can no longer stall your keyboard,
  and the text-mode menu works properly.
- **Media & browser keys** available as remap targets (`playpause`, `mute`, `calculator`, …).
- **Real logging again** — every action goes to `%APPDATA%\KeyRemapper\key_remapper.log`.

## Version 2.0

- **Extended Function Keys (F13-F24)**: Full support for extended function keys including F13-F24
- **Interactive Key Detection**: 🎯 Detect buttons to capture key presses in real-time
- **Auto-Save**: All changes are automatically saved - no need to manually save config
- **Improved Key Capture**: Better handling of modifier keys and combinations

## Features

- **Modern GUI**: Clean, dark-themed interface built with customtkinter
- **Works in games and creative apps**: Uses low-level Windows hooks (`SetWindowsHookEx`) that work with most games and
  applications, including Blender, Photoshop, Clip Studio Paint and Krita
- **Non-US Keyboard Layouts**: Type `ñ`, `<`, `ç` or `º` into a key field and it becomes the right key on Spanish,
  German, French, UK and other layouts
- **Key Combinations**: Remap single keys to key combinations (e.g., `F1` → `Ctrl+S`, `F2` → `Ctrl+Shift+S`)
- **Launch Apps and Websites**: Point a key at Calculator, any `.exe`, a Store app or a URL
- **Layout-Independent Text**: Type characters or whole strings that come out the same in every keyboard layout
- **Text as Key Presses**: Type text in Blender and games, which ignore typed characters, by pressing the
  keys that type it on your layout (accents included)
- **Multimedia Keys**: Mute, volume, play/pause, track skip and the browser keys, from a picker
- **Key Blocking**: Completely disable specific keys to prevent accidental presses during gaming (e.g., block `/` key)
- **Copilot Key Control**: Detect and repurpose the dedicated Copilot key found on 2024+ laptops
- **Per-App Shortcuts**: Limit any rule to one app or share it across several (`blender.exe, krita.exe`)
- **Delay Between Sent Keys**: An optional pause for programs that miss keys sent all at once
- **Held Modifiers Stay Held**: Hold Ctrl+Shift and tap a mapped key repeatedly; the modifiers stay down
- **Key as Mouse Button**: Make a key click, right-click or press a side button, with dragging
- **Blocked Keys Only Mode**: Use the app purely as a key blocker without deleting your mappings
- **Select Several Rules**: Remove or toggle many mappings at once
- **Dual-Role Keys**: One key that taps one thing and holds another
- **Pause Hotkey**: Suspend everything without stopping the remapper
- **Mouse Side Buttons**: `mouse3`/`mouse4`/`mouse5` as remap sources
- **Single Instance**: a second launch reopens the existing window instead of double-hooking
- **Interactive Key Detection**: Click 🎯 Detect buttons to capture key presses automatically
- **System Tray**: Minimize to system tray while remapper runs in the background
- **Standalone Executable**: Build a single `.exe` file - no Python installation required
- **Auto-Save Configuration**: Changes are saved automatically to JSON file
- **Toggle Mappings**: Enable/disable individual mappings or blocked keys without removing them
- **Logging**: All actions logged to `%APPDATA%\KeyRemapper\key_remapper.log` for troubleshooting

## Requirements

### For Running from Source
- Windows 10 or Windows 11
- Python 3.8 or higher

### For Executable
- Windows 10 or Windows 11

Administrator privileges are **optional**. Elevate only if you need the remapper to reach
windows that run elevated themselves.

## Installation

### Option 1: Download the executable (easiest)

1. Download `KeyRemapper.exe` from the
   [latest release](https://github.com/linkmodo/key_remapper/releases/latest)
2. Double-click it. See the SmartScreen note below for the first-run warning.

### Option 2: Run from Source

1. Clone or download this repository
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Run the GUI:
   ```powershell
   python key_remapper_gui.py
   ```

### Option 3: Build Standalone Executable

1. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
2. Run the build script:
   ```powershell
   python build.py
   ```
3. Find the executable at `dist/KeyRemapper.exe`
4. Double-click to run

## ⚠️ Windows SmartScreen warning

The first time you run the downloaded `.exe`, Windows shows a blue box:

> **Windows protected your PC**
> Microsoft Defender SmartScreen prevented an unrecognised app from starting.

**To run it anyway: click "More info", then "Run anyway".**

### Why it happens

The executable is **not code-signed**. A signing certificate costs money per year, and this is a
free hobby project. SmartScreen flags *every* unsigned executable that it hasn't seen downloaded
many times before — it is a statement about the certificate and download count, not about
whether anything is wrong with the file. The warning fades for everyone as more people download
a given release.

Some browsers also block the download itself for the same reason. In Edge or Chrome, choose
**Keep** → **Keep anyway** in the downloads bar.

### Don't want to trust a stranger's binary?

Fair. You have three options, in order of paranoia:

1. **Verify the checksum** — confirm your download is byte-for-byte the file published here:

   ```powershell
   Get-FileHash .\KeyRemapper.exe -Algorithm SHA256
   ```

   | Release | SHA-256 |
   |---------|---------|
   | v2.8.0 | `b43f2324621f8e81c6309742bc2055d8e571bb3bcc18e3f63bae6be6b198171b` |
   | v2.7.0 | `774a49218da6fd4ed99a914426f027c2476fbb0f087ec8ca99f717263951be31` |
   | v2.6.0 | `e0daa4a3baf758e2f374a8922347d546557b2b4046cd4d0e361f9a94f5f577ea` |
   | v2.5.1 | `32f4f100586954ee5db25c2165b7d7b380eb7a9ce799d9f1f89061524287bf1e` |
   | v2.5.0 | `e8f3a50413c93744e3cc36e0f9957dc637adb942d1a468cdd1b1044ad94b2f55` |
   | v2.4.0 | `2cb3995c8c40374c681e4a76bd0914e9841721cf86af7ca76ddf64d450a0342b` |
   | v2.3.0 | `883f407b5b61655076cc8e57d2bb50c1d2f74ba9e837bf16b2dfc09e34e4eff9` |
   | v2.2.0 | `44e158dd07c9a9b9d6c1ca109fbe19b2d546778de95515fb5bf35c52805b48a0` |

   This proves the file wasn't tampered with in transit. It does not prove the code is
   trustworthy — for that, see below.

2. **Read the source** — it's all in this repository, about 2,000 lines of Python, and the
   `.exe` is just [`build.py`](build.py) running PyInstaller over it.

3. **Build it yourself** — Option 3 above. Then no download, no warning, no trust required.

### What the app actually does that looks suspicious

A key remapper is, by construction, indistinguishable from a keylogger to a scanner: it installs
a global `WH_KEYBOARD_LL` hook and therefore sees every keystroke you type. That is the whole
mechanism — there is no way to remap keys without it. So here is exactly what it does with them:

- **Your typing is never recorded.** Keystrokes are matched against your rules in memory and
  then forgotten. There is no logging in the key-handling path
  ([`_handle_key_event`](key_remapper.py)) apart from an error handler.
- **One exception, and it's one you trigger:** when you press 🎯 Detect, the key code you
  deliberately capture is written to the log so the feature can be debugged — e.g.
  `Chord captured: ('shift', 'win') + 0x86`. Nothing else you type ever reaches the log.
- **The log otherwise records actions only** — "added mapping", "remapper started" — plus the
  rules you configure, which you wrote yourself.
- **No network connections.** No telemetry, no update check, no sockets anywhere in the source.
  The only outbound action is opening a URL or launching a program *you* assigned to the
  Copilot key, which hands off to your normal browser or shell.
- **It writes to two places**: `%APPDATA%\KeyRemapper\` (config + log), and — only if you tick
  "Launch when I sign in" — one `KeyRemapper` value under
  `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Unticking it removes the value.

Every one of these is checkable in [`key_remapper.py`](key_remapper.py); `grep` for `logger.`,
`winreg`, and `webbrowser` and you'll find the lot.

## Usage

### Running the GUI

```powershell
python key_remapper_gui.py
```

If a specific game ignores your remaps, that game is probably running elevated — start the
remapper as administrator in that case.

### 🤖 Copilot Key

The Copilot key on modern Windows laptops is **not a new scan code**. The keyboard firmware
emits a hidden chord — on virtually every OEM that chord is `Left Shift + Left Win + F23`.
That is why simply "blocking F23" does nothing useful, and why releasing the key can pop the
Start menu.

Open the **Copilot Key** tab and:

| Step | What it does |
|------|--------------|
| 🎯 **Detect** | Swallows all input until you press the Copilot key, then records the exact chord your machine sends (handles the rare `win+c` / bare-`F23` keyboards) |
| **Do nothing** | Kills the key entirely, including the Start-menu side effect |
| **Send other key(s)** | Turn it into any key or combination — `ctrl+shift+p`, `playpause`, `f13`, … |
| **Launch a program or file** | Point it at an `.exe`, document, folder or shell command |
| **Open a website** | Any URL, opened in your default browser |
| **Pass through** | Leave the key alone |

#### Give it back the key your laptop removed

Most laptops made room for the Copilot key by dropping a key you were already using. One click
puts it back:

| Button | Result |
|--------|--------|
| **Right Alt** | The Copilot key behaves as `ralt` (AltGr on international layouts) |
| **Windows** | Acts as a Windows key |
| **Menu ▤** | The context-menu key that most Copilot keyboards replaced |
| **Right Ctrl** | Acts as `rctrl` |

Modifier targets are *held* for as long as the firmware holds the chord, so `Copilot`+another key
works on keyboards that keep the chord down. Most send a single burst, which lands as a tap —
exactly what you want for Menu and Windows.

Other quick presets: *Disable it*, *Screenshot* (`win+shift+s`), *Play/Pause*, *File Explorer*.
**Apply** saves immediately; the remapper must be started (▶ Start) for the key to take effect.

> Windows 11 24H2 can also remap this key from Settings, but only to signed, MSIX-packaged
> apps. This tab works with anything on your machine.

Under the hood, when the chord fires the remapper injects an unassigned virtual key so that
releasing the still-held Windows key does not open the Start menu, virtually releases the
held modifiers, and only then performs your action — so `Shift`/`Win` never leak into the
keys it sends.

### ▶ Launch an app from a key

A mapping does not have to send keys. In **Add Mapping**, *What should it do?* offers:

| Action | What you fill in |
|--------|------------------|
| **Send other key(s)** | A key or combination — with a picker for volume, media, function and browser keys |
| **Type text** | Characters to type, whatever the keyboard layout — see [Type text](#-type-text-layout-independent) |
| **Launch a program or app** | Pick from the common apps list, **📂 Browse** for an `.exe`, or type anything the shell can open |
| **Open a website** | Any URL — it opens in your default browser |

**▶ Test** runs the action once without pressing the key, so you can check a path
before committing to it.

Anything these accept:

| You type | What happens |
|----------|--------------|
| `calc.exe` | An executable on `PATH` — this one opens the Windows Calculator |
| `C:\Tools\thing.exe --flag` | A full path, arguments included |
| `D:\notes\todo.md` | Any document or folder, opened with its default program |
| `ms-settings:` | A Windows Settings page (`ms-settings:bluetooth`, …) |
| `shell:AppsFolder\<app-id>` | A Microsoft Store / packaged app |

> To find a Store app's id: run `explorer shell:AppsFolder`, right-click the app →
> *Create shortcut*, then read the target off the shortcut on your desktop.

So the classic setup — Fn+F12 opens the calculator — is: **Add Mapping** → 🎯 Detect →
press Fn+F12 → *Launch a program or app* → **Calculator** → **Add**.

Launching happens on a worker thread, never inside the keyboard hook: a low-level hook
that takes longer than `LowLevelHooksTimeout` is silently removed by Windows.

### ✎ Type text (layout-independent)

**Why it exists.** *Send other key(s)* sends a virtual key — a *position* on the keyboard.
The app receiving it turns that into a character using whatever layout is active. So a
rule sending `period` types `.` in English but `ю` in Russian: the remap follows the layout.
That is how every virtual-key remapper behaves, PowerToys included.

*Type text* sends the **characters themselves** (`SendInput` with `KEYEVENTF_UNICODE`),
which no layout can reinterpret.

| Source | Type text | Result |
|--------|-----------|--------|
| `rctrl` | `.` | Right Ctrl is a period key in every layout |
| `shift+rctrl` | `,` | …and Shift+Right Ctrl a comma |
| `ctrl+alt+m` | `me@example.com` | Text expansion |
| `f13` | `—` | A character your layout has no key for |

**▶ Test** in the dialog types the text into a box right there, so you can see exactly
what comes out. Whitespace is kept — `, ` (comma space) and a lone space are valid.

Things to know:

- **Shift does not change typed text** — it is a literal character, not a key. Give the
  shifted character its own rule, as with `shift+rctrl` above.
- **Holding the key repeats the text**, the same as holding a normal key.
- **Programs that read raw key presses won't see it** — Blender and many games. Typed
  characters arrive as text (`WM_CHAR`), not as key presses. For those, tick **Send as key
  presses** on the rule: each character is then typed by pressing the key (plus Shift or AltGr)
  that produces it on your keyboard layout. That gives up layout independence, which is why it
  is per rule and off by default. Accented letters go through your layout's dead keys (`é` is
  typed as `´` then `e` on a Spanish keyboard). Characters your layout has no way to type are
  still sent as characters. Modifiers you are holding are let go while the text is typed (a held
  Ctrl would turn letters into shortcuts) and pressed again afterwards.
- **Settings → Typing text** pauses every text rule at once. The keys go back to normal,
  the rules are kept, and the list marks them *(off)* until you switch it back on.

### ⌨️ The Fn key

**Fn is not supported as a modifier, and it is worth explaining why.**

On the overwhelming majority of keyboards, the Fn key never reaches Windows at all. It is
handled inside the keyboard's own controller, which simply emits a *different key* for the
combination. Pressing Fn+F12 does not produce "Fn plus F12" — it produces `volumeup`, or
plain `f12`, or a code with no name, depending on the hardware. No application can observe
a key the hardware never sends, and a low-level hook is no exception.

So there is no `fn` you can type in a rule, and 🎯 Detect cannot record Fn on its own.
**Fn key mapping is limited to what follows.**

**What does work — map what the combination actually sends:**

1. **Add Mapping** → 🎯 **Detect** on the source
2. Hold **Fn** and tap **F12** — press the whole combination
3. The dialog records exactly what arrived — `VOLUMEUP`, `F12`, `vk0x97`, … — and shows
   the raw code underneath (`vk 0x7B · scan 0x58`)
4. Give it a target or an app, and click **Add**

That covers the common case completely: if Fn+F12 sends `volumeup`, then mapping `volumeup`
to the Calculator gives you exactly "Fn+F12 opens the Calculator".

**The one case it cannot cover:** if Fn+F12 and a plain F12 arrive as *byte-for-byte the
same event*, nothing can distinguish them — not this app, not any other. The Detect dialog
shows the raw code precisely so you can check: press each one and compare. Different codes
mean you are fine.

#### Keys with no name

Keyboards send codes this app has no friendly name for, especially under Fn. 🎯 Detect
writes those as `vk0x5D` (or `vk93` — decimal works too) and they can be used anywhere a
key name can. Nothing your keyboard sends is off-limits.

### 🌍 Non-US keyboards (Spanish, German, French, UK…)

Key names like `slash` and `grave` are **positions**, named after what those keys print on a US
keyboard. On other layouts the same positions print different things: the key a US keyboard
calls `` ` `` is the **ñ** key on a Spanish one. Spanish keyboards, like every ISO keyboard, also
have a key that US keyboards lack: **`< >`, beside Left Shift**.

You don't need to know any of that. **Type the character you see on your keyboard**, and Key
Remapper asks Windows which key types it in your current layout:

| You type (Spanish layout) | Becomes | Meaning |
|---------------------------|---------|---------|
| `ñ` | the ñ key | |
| `<` | the `< >` key | also available by name as `oem102` |
| `>` | `shift+<` | the key, with Shift |
| `/` | `shift+7` | where `/` lives on a Spanish keyboard |
| `@` | `ctrl+alt+2` | AltGr+2 — Windows treats Ctrl+Alt as AltGr |
| `ctrl++` | Ctrl and the `+ *` key | `+` after a modifier is the plus key |

🎯 **Detect** works too, and records the key under the name your keyboard prints on it.

How it behaves:

- **Rules are saved as key positions**, exactly as before. Switching layouts later never changes
  which physical key a rule is on.
- **Lists show your layout's characters** — a rule on the ñ key reads `Ñ`, not `` ` ``.
- **On a US layout nothing changes.** Every character there already meant the key it lands on.
- **Letters and digits always mean their key**, never a shifted character. On a French keyboard,
  `1` is the 1 key, not Shift+&.
- **⌨ Show Keys** puts what each punctuation key types next to its name (`grave ñ`), and the
  search box finds keys by character.
- A symbol that needs AltGr (`@`, `€`, `[`) becomes Ctrl+Alt and that key. That works for
  remapping and sending keys, but for typing a character in any layout, *Type text* is still
  the right tool.
- A few keys have no unambiguous character, such as the dead accent key `` ` `` on Spanish
  keyboards. Those are shown by their Windows names, `oem1`–`oem8` and `oem102`, which work
  anywhere a key name does.

### 🎮 Numpad + Shift in games

**The problem.** With NumLock on, Windows turns Shift+Numpad into navigation keys —
Numpad 8 becomes Up, Numpad 7 becomes Home, and so on. To do it, Windows *fakes a Shift
release*, sends the arrow key, then fakes the Shift press again. Recorded from a live hook:

```
down  LSHIFT  scan 0x02A     you press Shift
up    LSHIFT  scan 0x22A     <- Windows fakes a release
down  UP      scan 0x048     <- Numpad 8 arrives as the Up arrow
up    UP      scan 0x048
down  LSHIFT  scan 0x02A     <- Windows presses Shift again
```

In a game, the numpad binding never fires, and anything bound to *holding* Shift (sprint,
crouch, walk) drops for an instant on every numpad press.

**The fix.** Settings → Gaming → *Keep numpad keys as numbers while Shift is held*.
The fake Shift events carry scan code `0x22A` (left) or `0x236` (right), which a real
Shift key never sends, so they are swallowed; the arrow key that follows is replaced by
the numpad digit it came from. The game receives:

```
down  LSHIFT        down  NUMPAD8        up  NUMPAD8        up  LSHIFT
```

It is exact rather than a guess:

- **Real arrow keys are never touched** — the arrow cluster sends the *extended* flag and
  the numpad never does, and Windows fakes nothing for real arrow keys anyway.
- **NumLock off is left alone** — Windows only fakes the Shift release with NumLock on,
  so Shift+numpad arrows still select text when you want navigation.
- Your rules see the real digit: a rule on `shift+num8` fires as you would expect.
- Off by default, because outside games Windows' behaviour is what people expect.

> ⚠️ **Admin rights and anti-cheat.** Most games run as administrator, and Windows only
> lets a program change a game's keyboard input when it runs with at least the same
> rights — so for most games, run Key Remapper **as administrator** (right-click →
> *Run as administrator*). The Settings tab shows whether it currently is. Some games and
> anti-cheat systems block keyboard hooks altogether; there, this option cannot work.

### 🖱 A key as a mouse button

A rule can press a mouse button instead of sending a key:

| Source | Target | Result |
|--------|--------|--------|
| `rshift` | `rightclick` | Right Shift right-clicks |
| `lshift` | `leftclick` | Left Shift left-clicks |
| `f13` | `mouse4` | F13 acts as the Back side button |

The button follows the key: hold the key and the button stays held, so you can drag with it.

**Left and right click can be sent, but never remapped away.** They are refused as a source and
cannot be blocked, so clicking is always available to undo a rule that misbehaves. Middle click
and the two side buttons work in both directions, as a source and as a target.

Key Remapper warns before saving such a rule, because two things surprise people:

- **A modifier used this way stops being a modifier.** With `rshift` → `rightclick`, that Shift
  no longer makes capitals or shortcuts. Map one side only and keep the other for normal use.
- **Some games read the mouse directly** and may ignore a click sent by software, the same
  caveat as other remaps.

Names: `leftclick`/`mouse1`, `rightclick`/`mouse2`, `middleclick`/`mouse3`, `mouse4`, `mouse5`.

### ✔ Selecting several rules

Rows in **Key Mappings** and **Blocked Keys** can be selected together:

- **Click** a row to select it; **click it again** to deselect.
- Keep clicking to add more. The toolbar shows **"3 selected"**, and **✖ Clear selection**
  empties the selection.
- **Remove Selected** / **Unblock Selected** and **Toggle On/Off** act on everything selected.
  Removing asks first and names what will go.
- **Double-click** a row to edit it. Editing works on one rule at a time, so if several are
  selected, Edit asks you to narrow it down.

Toggling keeps the selection, so you can switch a group of rules off and back on without
re-picking them.

### 🚫 Blocked keys only

**Settings → What Key Remapper does → "Blocked keys only — ignore all key mappings"**

Keeps every **blocked key** working and ignores every **mapping**, including the Copilot key
action. Your rules are kept, not deleted, so unticking the option brings them straight back.

It is for using the app as a pure key blocker — for example, disabling `/`, `win` and `escape`
while gaming — without losing the mappings you use the rest of the time.

While it is on:

- the **Key Mappings** tab shows a notice and greys out its rows, each marked *(off)*
- the **Copilot Key** tab says its action is being ignored
- **▶ Start** needs at least one blocked key, since mappings alone would now do nothing

The pause hotkey and the Gaming numpad option are unaffected — neither replaces a key.

### Per-app profiles

Leave **Only in these apps** empty and a rule applies everywhere. Fill in an executable name
(`game.exe` — a full path is fine, it gets reduced to the file name) and the rule only fires
while that window has focus. An app-specific rule beats a global one for the same key, so you
can have a global default and a per-game override.

**Several apps can share one rule.** Separate them with commas: `blender.exe, krita.exe,
photoshop.exe`. The order doesn't matter, and the list column shows `blender.exe +2`.

One key still does only one thing in a given app. If F1 is shared by Blender and Krita and you
add a different F1 rule for Blender alone, Key Remapper asks first, then the new rule takes over
in Blender and the shared one keeps working in Krita.

The foreground executable is only looked up when at least one app-scoped rule exists, and the
answer is cached briefly — the hook stays fast.

### Tap vs hold (dual-role keys)

Fill in **When held instead** and a key gets two jobs:

| Source | Target | When held | Result |
|--------|--------|-----------|--------|
| `capslock` | `escape` | `ctrl` | Tap for Escape, hold for Ctrl — the classic Vim setup |
| `space` | `space` | `shift` | Space bar doubles as Shift |

The hold role activates as soon as you press another key while holding it, or after the
**tap vs hold threshold** (Settings tab, 250 ms by default). Hold roles need a single source
key, not a combination.

### Pause hotkey

Set one in the **Settings** tab (e.g. `ctrl+alt+f12`) to suspend every mapping without
releasing the hook — useful when a remap is fighting with an app. The status turns amber, the
tray icon turns orange, and anything currently held down is released rather than left stuck.
The tray menu has **Pause / Resume** too.

### Mouse buttons

`mouse3` (middle), `mouse4` and `mouse5` (the side buttons) can be used as **sources** for
mappings and blocks — e.g. `mouse4` → `ctrl+c`. Left and right click are deliberately not
remappable, and mouse buttons cannot be a *target*. The mouse hook is only installed when a
rule actually needs it.

### Menu Options

**Key Mappings:**
1. **Add mapping** - Create a new key remap
2. **Remove mapping** - Delete an existing remap
3. **List mappings** - View all configured remaps
4. **Toggle mapping** - Enable/disable a mapping

**Block Keys (Gaming):**
5. **Block a key** - Completely disable a key (useful for gaming)
6. **Unblock a key** - Re-enable a blocked key
7. **List blocked keys** - View all blocked keys
8. **Toggle blocked key** - Enable/disable a key block

**Copilot Key:**
9. **Configure the Copilot key** - Detect it and choose what it should do

**Control:**
- **S** - Start remapper (activate all mappings and blocks)
- **X** - Stop remapper (deactivate all)
- **P** - Pause/resume without releasing the hook
- **W** - Save configuration to `key_remap_config.json`
- **L** - Load configuration from config file
- **K** - Show available keys
- **0** - Exit

### Key Name Format

Keys can be specified as:
- Single keys: `a`, `f1`, `escape`, `space`
- Combinations: `ctrl+a`, `shift+f1`, `ctrl+shift+escape`, `win+shift+f23`

**💡 Tip**: Use the 🎯 Detect buttons in the GUI to automatically capture key presses, or
click **⌨** beside any key field to pick names from a searchable list.

#### Available Key Names

| Category | Keys |
|----------|------|
| Letters | `a` - `z` |
| Numbers | `0` - `9` |
| Function | `f1` - `f12` |
| Extended Function | `f13` - `f24` (includes Copilot key: `win+shift+f23`) |
| Modifiers | `ctrl`, `lctrl`, `rctrl`, `shift`, `lshift`, `rshift`, `alt`, `lalt`, `ralt`, `win`, `lwin`, `rwin` |
| Navigation | `up`, `down`, `left`, `right`, `home`, `end`, `pageup`, `pagedown` |
| Special | `escape`, `tab`, `capslock`, `space`, `enter`, `backspace`, `delete`, `insert`, `apps` |
| Numpad | `num0` - `num9`, `numplus`, `numminus`, `nummultiply`, `numdivide` |
| Media | `playpause`, `nexttrack`, `prevtrack`, `mediastop`, `mute`, `volumeup`, `volumedown`, `calculator`, `mail`, `mediaselect`, `launchapp1`, `launchapp2`, `sleep` |
| Browser | `browserback`, `browserforward`, `browserrefresh`, `browserhome`, `browsersearch`, `browserstop`, `browserfavorites` |
| Raw codes | `vk0x5D` / `vk93` — any key with no friendly name |
| Mouse | `mouse3` / `middleclick`, `mouse4`, `mouse5` — as a source or a target |
| Mouse (target only) | `leftclick` / `mouse1`, `rightclick` / `mouse2` — can be sent, never remapped away |
| Punctuation | `semicolon`, `comma`, `period`, `slash`, `backslash`, `quote`, `grave`, `lbracket`, `rbracket` |
| Non-US keys | `oem102` (the `< >` key beside Left Shift), `oem8`; `oem1`–`oem7`, `oemplus`, `oemcomma`, `oemminus`, `oemperiod` as layout-neutral names for the punctuation keys |
| Typed symbols | `ñ`, `<`, `ç`, `+`, … — the key that types it on your layout ([details](#-non-us-keyboards-spanish-german-french-uk)) |

Modifiers are matched by family: a mapping written as `ctrl+a` fires for either Ctrl key.
Left/right distinctions still work when the modifier is the key being remapped (e.g. `ralt` → `ctrl`).

### Example Mappings

| Source | Target | Description |
|--------|--------|-------------|
| `capslock` | `escape` | Caps Lock acts as Escape (popular for Vim users) |
| `ctrl+j` | `down` | Ctrl+J acts as Down arrow |
| `f1` | `ctrl+s` | F1 saves the document |
| `ralt` | `ctrl` | Right Alt acts as Control |
| `f9` | `mute` | F9 mutes the system volume |
| `f10` / `f11` | `volumedown` / `volumeup` | Media keys on a keyboard that lacks them |
| `f12` | launch `calc.exe` | F12 opens the Windows Calculator |
| `volumeup` | launch `calc.exe` | Whatever Fn+F12 sends on your laptop, repurposed |
| `mouse5` | open `https://claude.ai` | Side button opens a site |

### Example Blocked Keys (Gaming)

| Key | Use Case |
|-----|----------|
| `/` | Prevent accidentally opening chat in games |
| `win` | Prevent Windows key from minimizing your game |
| `alt+tab` | Prevent accidental window switching |
| `escape` | Prevent accidental pause menu in some games |
| `win+shift+f23` | The raw Copilot chord — prefer the **Copilot Key** tab, which also suppresses the Start menu |

## Configuration File

Everything is saved to `%APPDATA%\KeyRemapper\key_remap_config.json`:

```json
{
    "version": 9,
    "mappings": [
        {
            "source": "CAPSLOCK",
            "target": "ESCAPE",
            "action": "keys",
            "value": "",
            "hold": "CTRL",
            "app": "",
            "enabled": true,
            "description": "Caps Lock to Escape"
        },
        {
            "source": "F12",
            "target": "",
            "action": "launch",
            "value": "calc.exe",
            "hold": "",
            "app": "",
            "enabled": true,
            "description": "Calculator"
        },
        {
            "source": "RCTRL",
            "target": "",
            "action": "text",
            "value": ".",
            "hold": "",
            "app": "",
            "enabled": true,
            "description": "Period in every layout"
        }
    ],
    "blocked_keys": [
        {
            "key": "/",
            "app": "game.exe",
            "enabled": true,
            "description": "Block slash key during gaming"
        }
    ],
    "copilot": {
        "enabled": true,
        "modifiers": ["shift", "win"],
        "key": "f23",
        "mode": "keys",
        "value": "ralt",
        "description": "Copilot key"
    },
    "settings": {
        "toggle_hotkey": "ctrl+alt+f12",
        "tap_timeout_ms": 250,
        "run_at_startup": false,
        "start_minimized": false,
        "start_on_launch": false,
        "type_text_enabled": true,
        "numpad_ignores_shift": false,
        "blocks_only": false,
        "key_delay_ms": 0
    }
}
```

A mapping's `action` is `keys` (send `target`), `text` (type `value` literally), or
`launch` / `url` (open `value`). `type_text_enabled` is the Settings switch for text rules, and `numpad_ignores_shift`
the Gaming option for Shift+Numpad. `blocks_only` keeps blocks working and ignores every
mapping. `key_delay_ms` is the pause between sent keys (0–200, 0 = off). A rule's `app` is one
executable or several, written `"blender.exe, krita.exe"`.
Copilot `mode` is one of `disable`, `keys`, `launch`, `url` or `passthrough`.
Older config files load unchanged — missing fields and sections fall back to defaults.

## Tests

```powershell
python -m unittest discover -s tests
```

262 tests drive the rule engine directly (no real hooks, no keyboard input needed), covering
remaps, blocks, per-app scoping, dual-role keys, the pause hotkey, the Copilot chord, the mouse
hook, app-launching mappings, layout-independent text (including the exact `SendInput`
events it produces), raw key codes, the key reference, Shift+Numpad correction (replaying event sequences
recorded from Windows), blocks-only mode, mouse-button targets, the single-instance guard, rules shared by several apps, text typed as key presses, the key delay (order,
spacing, and that the hook itself never waits), the Detect dialog's modifier reading, keyboard layouts (US and Spanish,
from tables read off Windows) and config
round-tripping — including that configs written by earlier versions still load.

## Troubleshooting

### "Windows protected your PC" when I run the .exe

Click **More info → Run anyway**. The executable is not code-signed, so SmartScreen flags it —
see [Windows SmartScreen warning](#-windows-smartscreen-warning) for why, how to verify the
download's checksum, and how to build it yourself instead.

### My antivirus flagged it

Expect the occasional false positive: the app installs a global keyboard hook, which is the same
API a keylogger uses, and PyInstaller one-file executables are themselves a common heuristic
trigger. The [SmartScreen section](#-windows-smartscreen-warning) documents exactly what the app
does with your keystrokes and where it writes. Building from source avoids the packed-executable
heuristic entirely.

### Shift+Numpad still turns into arrow keys in my game

1. Check **Settings → Gaming** is ticked, you clicked **✔ Apply**, and the remapper is
   started (▶ Start)
2. Run Key Remapper **as administrator** — the Settings tab says whether it is
3. NumLock must be on; with NumLock off the numpad *is* the arrow keys, by design
4. If it still fails, the game's anti-cheat is probably blocking keyboard hooks

### Remapper doesn't work in games

1. If the game runs elevated, run the remapper as administrator too
2. Some anti-cheat systems block keyboard hooks - this is by design for security

### Fn+F12 (or any Fn combination) will not detect

Fn is not a modifier this app can see — your keyboard handles it internally and never
tells Windows. That is normal and it is the majority case. Detect the **combination**
rather than the Fn key: 🎯 Detect, then hold Fn and tap F12, and whatever your keyboard
actually sends is recorded and mappable. [Full explanation](#-the-fn-key).

### I loaded my saved config and my rules were gone

Before v2.6, **💾 Save Config** suggested the very file Key Remapper saves to automatically. Saving
there and then using **Reset everything to defaults** wiped the "backup" along with everything else.
From v2.6, Reset and Load save a backup first — look in `%APPDATA%\KeyRemapper\backups` and load the
newest one from before your reset. If you have no backup, the log (`key_remapper.log` in the same
folder) lists every rule each time the app loads, so a setup can be rebuilt from it by hand.

### The app opens and immediately disappears

It did not close — it minimised to the system tray, because **Settings → "Start hidden in
the system tray"** is ticked. Windows 11 hides new tray icons behind the `^` arrow on the
taskbar; click it, then drag the K icon onto the taskbar to keep it visible. Untick that
setting if you would rather see the window on every launch. Launching the app again while
it is hidden reopens the window rather than starting a second copy.

### The app I launched from a key did not open

1. Click **▶ Test** in the mapping dialog — it runs the same code path and fails the same way
2. A Store app usually needs `shell:AppsFolder\<app-id>` rather than an `.exe` path
3. Check `%APPDATA%\KeyRemapper\key_remapper.log` — every launch and every failure is logged

### Type text does nothing in Blender (or a game)

Blender reads raw key presses and ignores typed characters, so a *Type text* rule that works in
Photoshop, Clip Studio and the browser does nothing there. Shortcut mappings (`f1` → `ctrl+z`)
are not affected: Blender receives those normally.

Edit the rule, tick **Send as key presses**, and save. To keep the character version for other
programs, make the key-press rule for `blender.exe` only.

### A mapping works everywhere except one program

A mapping sends all of its keys in the same instant. Some programs read the keyboard in a way
that can miss part of that, for example seeing `z` instead of `ctrl+z`. (Blender is not one of
them: it handles instant shortcuts fine. If it is *Type text* that fails, see above.)

**Settings → Delay between sent keys**: try 10–30 ms, click **✔ Apply**, and test again.
The keys are then sent one by one with that pause between them. *Type text* rules are typed
one character at a time as well. The pause happens away from the keyboard hook, so typing is
never held up while keys are being sent.

If it still fails, check that both programs run with the same rights. A program running as
administrator ignores keys from one that isn't.

### Keys not being remapped

1. Check that the remapper status shows "ACTIVE"
2. Verify your mapping is enabled (not disabled)
3. Check `%APPDATA%\KeyRemapper\key_remapper.log` for error messages

### The Copilot key still opens Copilot

1. Use 🎯 **Detect** on the Copilot Key tab — your keyboard may send a different chord
2. Make sure the remapper is started, and that the tab does not say "pass through"

### Program crashes

1. Check `%APPDATA%\KeyRemapper\key_remapper.log` for error details
2. Ensure you're using Python 3.8 or higher
3. Make sure you're on Windows (not Linux/Mac)

## Technical Details

- Uses `SetWindowsHookEx` with `WH_KEYBOARD_LL` for low-level keyboard interception
- The hook is installed and pumped on a dedicated thread, so UI work can never stall input
- Injects replacement keys using `SendInput` API, as virtual keys — so the active layout
  decides the character, exactly as for a physical key
- The Gaming numpad option swallows Windows' synthetic Shift events (scan codes `0x22A` /
  `0x236`) and re-sends non-extended navigation keys as the numpad digits they came from
- *Type text* rules instead send `KEYEVENTF_UNICODE` packets (`wVk = 0`, the character in
  `wScan`), which bypass the layout entirely; the whole string goes in one `SendInput` call
- *Send as key presses* looks each character up with `VkKeyScanExW` in the active layout and
  presses that key with Shift/AltGr, composing accents through the layout's dead keys
  (`MapVirtualKeyExW`); characters the layout cannot type fall back to Unicode packets
- With *Delay between sent keys* on, keys go through a queue on a sender thread that sleeps
  between them, so the hook itself never waits
- Marks injected events (`dwExtraInfo`) to prevent infinite loops
- Combinations are matched as (modifier families, main key) signatures
- Slow actions (launching apps, opening URLs) run on a worker thread — a low-level hook that
  takes longer than `LowLevelHooksTimeout` is silently removed by Windows
- Thread-safe design with proper locking

## Limitations

- Windows only (uses Windows-specific APIs)
- Some games with kernel-level anti-cheat may not work
- Left and right mouse buttons are deliberately not remappable (they can be *sent* by a
  rule, but never intercepted), so clicking always works
- Cannot remap keys used by Windows itself (e.g., Ctrl+Alt+Del)
- **The Fn key cannot be used as a modifier.** Virtually no keyboard reports it to
  Windows; map what the combination actually sends instead ([why](#-the-fn-key))
- Two keys that send an identical virtual key code *and* scan code cannot be told apart

## Support this project

Built by **Li Fan**, 2026. If Key Remapper saved you some frustration, you're very welcome to
[buy me a coffee ☕](https://paypal.me/lifan) — there's also a Donate button in the app's
**ℹ️ About** dialog.

Bug reports and feature requests are welcome on the
[issue tracker](https://github.com/linkmodo/key_remapper/issues).

## License

MIT License - Feel free to use and modify as needed.
