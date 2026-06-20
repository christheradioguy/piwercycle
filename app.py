import os
import threading
import time

from flask import Flask, jsonify, render_template, request
import RPi.GPIO as GPIO
import yaml

app = Flask(__name__)


def load_config():
    """Load YAML configuration from the first available supported path."""
    base_dir = os.path.dirname(__file__)
    config_path = os.environ.get('PIWERCYCLE_CONFIG')
    candidate_paths = [config_path] if config_path else []
    candidate_paths.append(os.path.join(base_dir, 'config.yaml'))

    for path in candidate_paths:
        if path and os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as config_file:
                return yaml.safe_load(config_file), path

    raise FileNotFoundError(
        'No configuration file found. Copy config.example.yaml to config.yaml '
        'or set PIWERCYCLE_CONFIG to a custom path.'
    )


config, CONFIG_PATH = load_config()

# GPIO Configuration from config file
RELAY_PIN = config['gpio']['relay_pin']
RESET_PIN = config['gpio'].get('reset_pin')
RELAY3_PIN = config['gpio'].get('relay3_pin')
TRIGGER_DURATION = config['relay']['trigger_duration']
EXTENDED_DURATION = config['relay'].get('extended_duration', 15)
RESET_DURATION = config.get('reset', {}).get('trigger_duration', TRIGGER_DURATION)
RELAY3_DURATION = config.get('relay3', {}).get('trigger_duration', TRIGGER_DURATION)
RELAY3_LABEL = config.get('relay3', {}).get('label', 'Relay 3')
ACTIVE_LOW = config['gpio'].get('active_low', True)  # Default to active LOW

# Determine the inactive and active states based on relay type
INACTIVE_STATE = GPIO.HIGH if ACTIVE_LOW else GPIO.LOW
ACTIVE_STATE = GPIO.LOW if ACTIVE_LOW else GPIO.HIGH

PIN_LABELS = {
    'relay': RELAY_PIN,
    'reset': RESET_PIN,
    'relay3': RELAY3_PIN,
}

ACTION_CONFIG = {
    'relay': {
        'pin': RELAY_PIN,
        'default_duration': TRIGGER_DURATION,
        'message_label': 'Relay',
    },
    'reset': {
        'pin': RESET_PIN,
        'default_duration': RESET_DURATION,
        'message_label': 'Reset',
    },
    'relay3': {
        'pin': RELAY3_PIN,
        'default_duration': RELAY3_DURATION,
        'message_label': RELAY3_LABEL,
    },
}

# Setup GPIO
GPIO.setwarnings(False)  # Suppress warnings about channels already in use
GPIO.setmode(GPIO.BCM)

def setup_pin(name, pin):
    """Initialize a configured GPIO output pin."""
    if pin is None:
        return
    try:
        GPIO.cleanup(pin)
    except Exception:
        pass
    GPIO.setup(pin, GPIO.OUT, initial=INACTIVE_STATE)
    print(f"[INIT] {name.capitalize()} GPIO Pin {pin} configured as OUTPUT")
    GPIO.output(pin, INACTIVE_STATE)


def trigger_pin(name, duration=None):
    """Trigger the requested GPIO output for the specified duration."""
    action = ACTION_CONFIG.get(name)
    pin = action['pin'] if action else None
    if pin is None:
        raise ValueError(f'{name.capitalize()} pin is not configured')

    if duration is None:
        duration = action['default_duration']

    print(f"[{name.upper()}] Setting pin {pin} to {'LOW' if ACTIVE_STATE == GPIO.LOW else 'HIGH'} (ON) for {duration}s")
    GPIO.output(pin, ACTIVE_STATE)
    time.sleep(duration)
    print(f"[{name.upper()}] Setting pin {pin} to {'LOW' if INACTIVE_STATE == GPIO.LOW else 'HIGH'} (OFF)")
    GPIO.output(pin, INACTIVE_STATE)


for pin_name, pin_number in PIN_LABELS.items():
    setup_pin(pin_name, pin_number)

print(f"[INIT] Active LOW mode: {ACTIVE_LOW}")
print(f"[INIT] Initial state set to: {'HIGH' if INACTIVE_STATE == GPIO.HIGH else 'LOW'}")

@app.route('/')
def index():
    return render_template('index.html',
                         trigger_duration=TRIGGER_DURATION,
                         extended_duration=EXTENDED_DURATION,
                         reset_duration=RESET_DURATION,
                         reset_enabled=RESET_PIN is not None,
                         relay3_duration=RELAY3_DURATION,
                         relay3_enabled=RELAY3_PIN is not None,
                         relay3_label=RELAY3_LABEL)


def start_trigger(name, duration):
    """Validate duration and trigger a configured GPIO output in a thread."""
    action = ACTION_CONFIG.get(name)
    if not action or action['pin'] is None:
        raise ValueError(f'{name.capitalize()} pin is not configured')

    if not isinstance(duration, (int, float)) or duration <= 0 or duration > 60:
        raise ValueError('Duration must be between 0 and 60 seconds')

    thread = threading.Thread(target=trigger_pin, args=(name, duration))
    thread.start()
    return f"{action['message_label']} triggered for {duration} second(s)"

@app.route('/trigger', methods=['POST'])
def trigger():
    """Endpoint to trigger the relay"""
    try:
        # Get duration from request body, default to configured duration
        data = request.get_json() or {}
        duration = data.get('duration', TRIGGER_DURATION)
        message = start_trigger('relay', duration)
        return jsonify({'status': 'success', 'message': message})
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/reset', methods=['POST'])
def reset():
    """Endpoint to trigger the reset pin."""
    try:
        if RESET_PIN is None:
            return jsonify({'status': 'error', 'message': 'Reset pin is not configured'}), 400

        data = request.get_json() or {}
        duration = data.get('duration', RESET_DURATION)
        message = start_trigger('reset', duration)
        return jsonify({'status': 'success', 'message': message})
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/relay3', methods=['POST'])
def relay3():
    """Endpoint to trigger the third relay."""
    try:
        if RELAY3_PIN is None:
            return jsonify({'status': 'error', 'message': 'Relay 3 pin is not configured'}), 400

        data = request.get_json() or {}
        duration = data.get('duration', RELAY3_DURATION)
        message = start_trigger('relay3', duration)
        return jsonify({'status': 'success', 'message': message})
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/status', methods=['GET'])
def status():
    """Get current GPIO status"""
    try:
        relay_state = GPIO.input(RELAY_PIN)
        reset_state = GPIO.input(RESET_PIN) if RESET_PIN is not None else None
        relay3_state = GPIO.input(RELAY3_PIN) if RELAY3_PIN is not None else None
        return jsonify({
            'status': 'success',
            'relay_pin': RELAY_PIN,
            'relay_current_state': 'HIGH' if relay_state == GPIO.HIGH else 'LOW',
            'reset_pin': RESET_PIN,
            'reset_current_state': None if reset_state is None else ('HIGH' if reset_state == GPIO.HIGH else 'LOW'),
            'relay3_pin': RELAY3_PIN,
            'relay3_current_state': None if relay3_state is None else ('HIGH' if relay3_state == GPIO.HIGH else 'LOW'),
            'active_low': ACTIVE_LOW,
            'relay_state': 'ON' if relay_state == ACTIVE_STATE else 'OFF',
            'reset_state': None if reset_state is None else ('ON' if reset_state == ACTIVE_STATE else 'OFF'),
            'relay3_state': None if relay3_state is None else ('ON' if relay3_state == ACTIVE_STATE else 'OFF')
        })
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


if __name__ == '__main__':
    try:
        app.run(
            host=config['server']['host'],
            port=config['server']['port'],
            debug=config['server']['debug']
        )
    except KeyboardInterrupt:
        GPIO.cleanup()
