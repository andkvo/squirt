from flask import Flask, jsonify, request
from gpiozero import OutputDevice
from gpiozero.pins.mock import MockFactory
from datetime import datetime
import sqlite3
import signal
import sys

import os

app = Flask(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), 'telemetry.db')


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS lights_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            duration_seconds REAL
        )
    ''')
    conn.commit()
    conn.close()


def log_event(action, duration_seconds=None):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        'INSERT INTO lights_events (action, timestamp, duration_seconds) VALUES (?, ?, ?)',
        (action, datetime.now().isoformat(), duration_seconds)
    )
    conn.commit()
    conn.close()


def get_last_on_event():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute(
        'SELECT timestamp FROM lights_events WHERE action = "on" ORDER BY id DESC LIMIT 1'
    )
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None


init_db()

# Use mock pins when not running on a Raspberry Pi
if os.environ.get('MOCK_GPIO'):
    from gpiozero import Device
    Device.pin_factory = MockFactory()

LIGHTS_PIN = 5
lights = OutputDevice(LIGHTS_PIN)


def shutdown_handler(signum, frame):
    if lights.value:
        duration = None
        last_on = get_last_on_event()
        if last_on:
            on_time = datetime.fromisoformat(last_on)
            duration = (datetime.now() - on_time).total_seconds()
        lights.off()
        log_event('off', duration)
    sys.exit(0)


signal.signal(signal.SIGINT, shutdown_handler)
signal.signal(signal.SIGTERM, shutdown_handler)


@app.route('/lights', methods=['GET'])
def get_status():
    return jsonify({'on': bool(lights.value)})


@app.route('/lights/on', methods=['POST'])
def turn_on():
    lights.on()
    log_event('on')
    return jsonify({'on': True})


@app.route('/lights/off', methods=['POST'])
def turn_off():
    duration = None
    last_on = get_last_on_event()
    if last_on:
        on_time = datetime.fromisoformat(last_on)
        duration = (datetime.now() - on_time).total_seconds()
    lights.off()
    log_event('off', duration)
    return jsonify({'on': False, 'duration_seconds': duration})


@app.route('/lights/telemetry', methods=['GET'])
def get_telemetry():
    limit = request.args.get('limit', 10, type=int)
    offset = request.args.get('offset', 0, type=int)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    total_count = conn.execute('SELECT COUNT(*) FROM lights_events').fetchone()[0]

    cursor = conn.execute(
        'SELECT action, timestamp, duration_seconds FROM lights_events ORDER BY id DESC LIMIT ? OFFSET ?',
        (limit, offset)
    )
    events = [dict(row) for row in cursor.fetchall()]

    total_on_time = sum(e['duration_seconds'] or 0 for e in events if e['action'] == 'off')
    on_count = sum(1 for e in events if e['action'] == 'on')
    conn.close()

    current_on_seconds = None
    if lights.value:
        last_on = get_last_on_event()
        if last_on:
            on_time = datetime.fromisoformat(last_on)
            current_on_seconds = (datetime.now() - on_time).total_seconds()

    return jsonify({
        'events': events,
        'current_on_seconds': current_on_seconds,
        'summary': {
            'total_on_seconds': total_on_time,
            'on_count': on_count
        },
        'pagination': {
            'limit': limit,
            'offset': offset,
            'total': total_count
        }
    })


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
