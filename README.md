# Piwercycle

Piwercycle is a small Flask app for pulsing Raspberry Pi GPIO pins through a simple web UI. It is designed for relay-driven tasks such as power, reset, and auxiliary control lines.

## Features

- Primary relay trigger with configurable pulse duration
- Extended trigger for long-press style actions (example force powering off a PC)
- Optional reset output
- Optional third relay output with configurable label
- Active-low and active-high relay support

## Requirements

- Raspberry Pi with GPIO access
- Python 3.9+
- A relay board or other output hardware compatible with `RPi.GPIO`.  I used the Waveshare board: http://www.waveshare.com/wiki/RPi_Relay_Board

## Installation

```bash
git clone https://github.com/christheradioguy/piwercycle piwercycle
cd piwercycle
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml
```

Edit `config.yaml` to match your wiring.  For the Waveshare board linked above the GPIOs are on BCM ports 20,21 and 26.

## Configuration

The application loads configuration from:

1. `PIWERCYCLE_CONFIG` if set
2. `config.yaml` in the project root

Key settings:

- `gpio.relay_pin`: primary relay BCM pin
- `gpio.reset_pin`: optional reset BCM pin
- `gpio.relay3_pin`: optional third relay BCM pin
- `gpio.active_low`: whether the relay board is active low
- `relay.trigger_duration`: default short trigger length
- `relay.extended_duration`: default long trigger length
- `reset.trigger_duration`: default reset pulse length
- `relay3.label`: UI label for the third relay button
- `relay3.trigger_duration`: default third relay pulse length

## Running

```bash
python3 app.py
```

Then open `http://<raspberry-pi-ip>:5000/`.


