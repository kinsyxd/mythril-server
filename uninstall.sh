#!/usr/bin/env bash
# Remove Mythril agent from this server.
set -e

echo "[1/3] Stopping service..."
sudo systemctl disable --now mythril-agent 2>/dev/null || true

echo "[2/3] Removing files..."
sudo rm -f /etc/systemd/system/mythril-agent.service
sudo rm -rf /opt/mythril-agent

echo "[3/3] Reloading systemd..."
sudo systemctl daemon-reload

echo "Done! Agent removed."
