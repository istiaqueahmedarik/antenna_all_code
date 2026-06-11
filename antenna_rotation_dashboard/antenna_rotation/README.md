# Antenna Rotation – PyQt6 Dashboard

A minimal PyQt6 GUI that:

- Lets you enter a **target GPS** (lat/lon)
- Receives **current GPS** over **UDP**
- Computes the **bearing angle** (0–360°) from current → target
- Sends the **bearing** to Teensy over **UDP** as a simple text command

## Message formats (UDP RX)

Send current GPS as either:

- CSV: `lat,lon` or `lat,lon,alt` (example: `23.810300,90.412500,12.3`)
- JSON: `{ "lat": 23.8103, "lon": 90.4125 }` or `{ "lat": 23.8103, "lon": 90.4125, "alt": 12.3 }`

Altitude is treated as meters (`alt` / `alt_m`). If omitted, altitude defaults to `0`.

The dashboard shows altitude under **Current GPS** when the packet includes it.

## Outgoing command to Teensy (UDP TX)

By default the app sends a line like:

```text
AZ:123.45
```

This means: “rotate antenna to absolute azimuth 123.45° (from True North)”.

Recommended: Teensy reads the AS5600 angle and performs the rotation control loop locally.
The PC app only sends the **desired azimuth**.

Network settings are hardcoded in [app/config.py](app/config.py).

## Run (Linux)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Network settings are hardcoded in [main.py](main.py).

## Quick UDP test

In the GUI set **Bind Port** to `5005`, click **Start RX**, then in another terminal:

```bash
echo "23.810300,90.412500,12.3" | nc -u -w1 127.0.0.1 5005
```

To view outgoing angles (default `127.0.0.1:6006`):

```bash
nc -u -l 8888
```

## Notes

- The app automatically sends `AZ:<bearing>` to Teensy whenever it has valid current+destination GPS.
- If your GPS device sends a different format, tell me the exact packet format and I can adjust the parser.

The app auto-starts UDP listening on launch to keep the UI minimal.

## Teensy stepper control

Your current Teensy sketch uses plain-text UDP commands (`LEFT`, `RIGHT`, `STOP`).
To rotate to a **specific angle**, Teensy (or the PC) must also know the antenna’s **current azimuth** (via homing + step counting or a sensor).

See [TEENSY_CONTROL.md](TEENSY_CONTROL.md) for the recommended approach (send `AZ:123.45` and rotate by the shortest error).
