# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Squirt is a seed starting automation system designed for Raspberry Pi Model 3. It controls gardening/seed starting hardware through GPIO pins.

## Hardware Configuration

- **Platform**: Raspberry Pi Model 3
- **Lights**: Connected to GPIO pin 5 (via relay)

## Development Commands

```bash
# Create virtual environment and install dependencies (first time only)
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

# Run the server (on Raspberry Pi)
./venv/bin/python app.py

# Run with mock GPIO (for development off-Pi)
MOCK_GPIO=1 ./venv/bin/python app.py
```

## API Endpoints

- `GET /lights` - Get lights status
- `POST /lights/on` - Turn lights on
- `POST /lights/off` - Turn lights off
- `GET /lights/telemetry` - Get telemetry data

Server runs on port 5000.
