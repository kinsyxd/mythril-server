#!/usr/bin/env bash
# Install Mythril agent on a remote server.
# Usage: ssh user@remote "curl -s http://YOUR_SERVER:8880/install.sh | MONITOR_URL=http://YOUR_SERVER:8880 bash"
set -e

MONITOR_URL="${MONITOR_URL:?Set MONITOR_URL, e.g. http://192.168.1.10:8880}"
PUSH_INTERVAL="${PUSH_INTERVAL:-60}"
INSTALL_DIR="/opt/mythril-agent"

echo "[1/4] Installing dependencies..."
pip3 install --quiet psutil requests 2>/dev/null || pip install --quiet psutil requests

echo "[2/4] Downloading agent..."
sudo mkdir -p "$INSTALL_DIR"
sudo curl -sfo "$INSTALL_DIR/agent.py" "$MONITOR_URL/static/agent.py"

echo "[3/4] Creating systemd service..."
sudo tee /etc/systemd/system/mythril-agent.service > /dev/null <<EOF
[Unit]
Description=Mythril Monitoring Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
Environment=MONITOR_URL=$MONITOR_URL
Environment=PUSH_INTERVAL=$PUSH_INTERVAL
ExecStart=/usr/bin/python3 $INSTALL_DIR/agent.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

echo "[4/4] Starting agent..."
sudo systemctl daemon-reload
sudo systemctl enable --now mythril-agent

echo "Done! Agent is running. Check: sudo systemctl status mythril-agent"
