#!/usr/bin/env python3
"""
Light scheduler client that turns lights on before sundown and off after sunrise.

Usage:
    # Run once (for cron)
    python light_scheduler.py

    # Run as daemon
    python light_scheduler.py --daemon

    # Dry run to see what would happen
    python light_scheduler.py --dry-run

Configure location and server URL via environment variables or edit defaults below.
"""

import argparse
import os
import sys
import time
from datetime import datetime, timedelta

import requests
from astral import LocationInfo
from astral.sun import sun

# Configuration - override via environment variables
SERVER_URL = os.environ.get('SQUIRT_SERVER_URL', 'http://localhost:5000')
LATITUDE = float(os.environ.get('SQUIRT_LATITUDE', '40.7128'))  # Default: NYC
LONGITUDE = float(os.environ.get('SQUIRT_LONGITUDE', '-74.0060'))  # Default: NYC
TIMEZONE = os.environ.get('SQUIRT_TIMEZONE', 'America/New_York')

# Offset in minutes
BEFORE_SUNSET_MINUTES = 30
AFTER_SUNRISE_MINUTES = 30

# Daemon check interval in seconds
CHECK_INTERVAL = 60


def get_sun_times(date=None):
    """Get sunrise and sunset times for the configured location."""
    if date is None:
        date = datetime.now()

    location = LocationInfo(
        name='Home',
        region='',
        timezone=TIMEZONE,
        latitude=LATITUDE,
        longitude=LONGITUDE
    )

    s = sun(location.observer, date=date, tzinfo=location.timezone)
    return s['sunrise'], s['sunset']


def get_lights_status():
    """Get current lights status from server."""
    try:
        response = requests.get(f'{SERVER_URL}/lights', timeout=10)
        response.raise_for_status()
        return response.json()['on']
    except requests.RequestException as e:
        print(f'Error getting lights status: {e}', file=sys.stderr)
        return None


def set_lights(on: bool):
    """Turn lights on or off."""
    endpoint = f'{SERVER_URL}/lights/{"on" if on else "off"}'
    try:
        response = requests.post(endpoint, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f'Error setting lights: {e}', file=sys.stderr)
        return None


def should_lights_be_on(now=None):
    """
    Determine if lights should be on based on sun times.

    Lights should be ON from 30 min before sunset until 30 min after sunrise (next day).
    """
    if now is None:
        now = datetime.now(tz=None)

    # Get today's sun times
    sunrise_today, sunset_today = get_sun_times(now.date())

    # Make times naive for comparison
    sunrise_today = sunrise_today.replace(tzinfo=None)
    sunset_today = sunset_today.replace(tzinfo=None)

    # Calculate thresholds
    lights_on_time = sunset_today - timedelta(minutes=BEFORE_SUNSET_MINUTES)
    lights_off_time = sunrise_today + timedelta(minutes=AFTER_SUNRISE_MINUTES)

    # If we're past sunset threshold, lights should be on
    if now >= lights_on_time:
        return True, f'After sunset threshold ({lights_on_time.strftime("%H:%M")})'

    # If we're before sunrise threshold, lights should be on (from last night)
    if now <= lights_off_time:
        return True, f'Before sunrise threshold ({lights_off_time.strftime("%H:%M")})'

    # Otherwise, it's daytime - lights should be off
    return False, f'Daytime (on at {lights_on_time.strftime("%H:%M")}, off at {lights_off_time.strftime("%H:%M")})'


def run_check(dry_run=False):
    """Run a single check and adjust lights if needed."""
    now = datetime.now()
    should_be_on, reason = should_lights_be_on(now)

    print(f'[{now.strftime("%Y-%m-%d %H:%M:%S")}] {reason}')
    print(f'  Lights should be: {"ON" if should_be_on else "OFF"}')

    if dry_run:
        print('  (dry run - no action taken)')
        return

    current_status = get_lights_status()
    if current_status is None:
        print('  Could not get current status')
        return

    print(f'  Lights currently: {"ON" if current_status else "OFF"}')

    if should_be_on != current_status:
        print(f'  Switching lights {"ON" if should_be_on else "OFF"}...')
        result = set_lights(should_be_on)
        if result:
            print(f'  Done: {result}')
    else:
        print('  No change needed')


def run_daemon():
    """Run as a daemon, checking periodically."""
    print(f'Starting light scheduler daemon')
    print(f'  Server: {SERVER_URL}')
    print(f'  Location: {LATITUDE}, {LONGITUDE} ({TIMEZONE})')
    print(f'  Check interval: {CHECK_INTERVAL}s')
    print()

    while True:
        try:
            run_check()
        except Exception as e:
            print(f'Error during check: {e}', file=sys.stderr)
        print()
        time.sleep(CHECK_INTERVAL)


def main():
    parser = argparse.ArgumentParser(
        description='Control grow lights based on sunrise/sunset times'
    )
    parser.add_argument(
        '--daemon', '-d',
        action='store_true',
        help='Run as daemon (continuous checking)'
    )
    parser.add_argument(
        '--dry-run', '-n',
        action='store_true',
        help='Show what would happen without making changes'
    )
    parser.add_argument(
        '--status', '-s',
        action='store_true',
        help='Show sun times and current status, then exit'
    )

    args = parser.parse_args()

    if args.status:
        now = datetime.now()
        sunrise, sunset = get_sun_times(now.date())
        print(f'Location: {LATITUDE}, {LONGITUDE} ({TIMEZONE})')
        print(f'Sunrise: {sunrise.strftime("%H:%M")}')
        print(f'Sunset: {sunset.strftime("%H:%M")}')
        print(f'Lights ON at: {(sunset - timedelta(minutes=BEFORE_SUNSET_MINUTES)).strftime("%H:%M")}')
        print(f'Lights OFF at: {(sunrise + timedelta(minutes=AFTER_SUNRISE_MINUTES)).strftime("%H:%M")}')
        print()
        should_be_on, reason = should_lights_be_on(now)
        print(f'Current time: {now.strftime("%H:%M")}')
        print(f'Lights should be: {"ON" if should_be_on else "OFF"} ({reason})')
        current = get_lights_status()
        if current is not None:
            print(f'Lights actually: {"ON" if current else "OFF"}')
        return

    if args.daemon:
        run_daemon()
    else:
        run_check(dry_run=args.dry_run)


if __name__ == '__main__':
    main()
