#!/bin/bash
set -e

PI_HOST="admin@lilsquirt.local"
REMOTE_DIR="/home/admin/squirt"

echo "Deploying to $PI_HOST..."

# Create remote directory if it doesn't exist
ssh "$PI_HOST" "mkdir -p $REMOTE_DIR"

# Sync files (exclude dev files and database)
rsync -avz --delete \
    --exclude '.git' \
    --exclude 'venv' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude 'telemetry.db' \
    ./ "$PI_HOST:$REMOTE_DIR/"

# Set up venv and install dependencies if needed
ssh "$PI_HOST" "cd $REMOTE_DIR && \
    if [ ! -d venv ]; then python3 -m venv venv; fi && \
    ./venv/bin/pip install -q -r requirements.txt"

# Install and start systemd service
ssh "$PI_HOST" "sudo cp $REMOTE_DIR/squirt.service /etc/systemd/system/ && \
    sudo systemctl daemon-reload && \
    sudo systemctl enable squirt && \
    sudo systemctl restart squirt"

# Set up cron job for light scheduler (every 5 minutes)
CRON_CMD="*/5 * * * * cd $REMOTE_DIR && ./venv/bin/python light_scheduler.py >> scheduler.log 2>&1"
ssh "$PI_HOST" "(crontab -l 2>/dev/null | grep -v 'light_scheduler.py'; echo '$CRON_CMD') | crontab -"

echo "Deployed to $PI_HOST"
echo "  - Server running on port 5000 (managed by systemd)"
echo "  - Light scheduler running via cron (every 5 min)"
echo ""
echo "Useful commands:"
echo "  ssh $PI_HOST 'sudo systemctl status squirt'   # Check status"
echo "  ssh $PI_HOST 'sudo journalctl -u squirt -f'   # View logs"
