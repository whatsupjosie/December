# 2i for Windows

2i (the writing program) as a Windows app. It opens 2i the same way
`2i\Open 2i.cmd` does, with the same switch:

1. **PubCast is running** (it answers on port 8000): the app opens 2i inside
   PubCast, at `http://127.0.0.1:8000/2i`. You sign in with PubCast's own
   sign-in page. The window title is "2i (inside PubCast)".
2. **PubCast is not running**: the app starts 2i on its own from the PubCast
   folder (`2i\open_2i.py`, port 28742) and opens it. The account, the password
   and the manuscripts are PubCast's own, in the same data folder
   (`reach_userdata` beside the PubCast folder, or `PUBCAST_DATA_DIR`). The
   window title is "2i". Closing the window closes 2i's host and frees the
   data folder for PubCast.
3. **Neither can run** (no PubCast folder found, no Python 3.10 or newer, or
   2i's packages are not installed): the app opens its own copy of 2i from the
   files installed with it, offline and with no sign-in, and says why. The
   window title is "2i (offline, no sign-in)".

The window reaches only the one place 2i was opened on. Every other request
(the internet, other ports on this computer) is refused by the app itself, and
Electron's spell-check download is turned off.

## Where the app looks for the PubCast folder

In this order, using the first folder that has `2i\open_2i.py` and
`modules\auth.py`:

1. The `PUBCAST_HOME` environment variable.
2. The folder named on the first line of `%APPDATA%\2i\pubcast-folder.txt`.
   Use this after moving the PubCast folder. In PowerShell 5:

       Set-Content -Path "$env:APPDATA\2i\pubcast-folder.txt" -Value "C:\Users\you\December"

3. The folder the app was built from (`npm run dist` writes it into the app).
4. When run with `npm start`, the repository it is in.

Python is found as `PUBCAST_PYTHON`, then `py -3`, then `python`. To install
2i's packages (PowerShell 5, in the PubCast folder):

    py -3 -m pip install -r 2i\requirements-2i.txt

## Build the one-click installer

    cd tools\desktop-2i
    npm install
    npm run dist

This stages 2i and the few `static\` files its typewriter look needs into `app\`
(the offline copy), notes the folder it was built from in `app\source.json`,
packs them with Electron into `dist\win-unpacked`, then compiles
`installer.nsi` into `dist\2i-Setup-<version>.exe`. The installer asks nothing:
it installs for the current user (no administrator), adds Start menu and Desktop
shortcuts, and opens 2i.

`make-installer.mjs` uses the NSIS compiler that electron-builder downloads, so
it runs on Linux without Wine as well as on Windows. `node_modules\`, `app\` and
`dist\` are not committed.

## Run it without installing

    npm start

## Check it

`tools\twoi_checks\desktop_app_probe.py` launches the app and drives its own
window through all three ways of opening: on its own, inside PubCast on the
same data folder, and offline. It signs in, types, saves, restarts, and uses
2i Chat and its archive. It needs `npm install` here first and Playwright for
Python (no Playwright browser: it drives the app's own window).

    py -3 tools\twoi_checks\desktop_app_probe.py

## Where her writing is kept

With sign-in (inside PubCast or on its own): in PubCast's data folder, the same
manuscripts either way.

Offline: in the app's own data folder, `%APPDATA%\2i`, which updating and
uninstalling do not touch. That folder holds the autosave and recovery copies
and the personal spell-check dictionary. It is a recovery copy, not a backup:
use Save a copy or Export to keep a manuscript somewhere you choose.

## Known

- The installer and app are not code-signed, so Windows SmartScreen may say
  "unrecognized app" on first run (More info, then Run anyway).
- The app has Electron's default icon.
- While the app runs 2i on its own, PubCast can't start on the same data folder
  (it says the folder is in use by 2i on its own). Close the 2i window first.
