#!/usr/bin/env bash
set -euo pipefail

echo "=== Book-Flow Ubuntu Server Setup ==="

# 1. Install Docker Engine & Docker Compose plugin (official Docker repository)
if ! command -v docker &> /dev/null; then
    echo "[1/5] Installing Docker Engine..."
    sudo apt-get update
    sudo apt-get install -y ca-certificates curl gnupg ufw
    sudo install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://docker.com | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    sudo chmod a+r /etc/apt/keyrings/docker.gpg

    echo \
      "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://docker.com \
      $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
      sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

    sudo apt-get update
    sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    sudo usermod -aG docker "$USER"
    echo "Docker installed. (Note: Log out and back in if running docker without sudo later.)"
else
    echo "[1/5] Docker is already installed."
fi

# 2. Prevent Ubuntu notebook from suspending when lid is closed
echo "[2/5] Configuring notebook lid switch to ignore suspend..."
if [ -f /etc/systemd/logind.conf ]; then
    sudo sed -i 's/^#*HandleLidSwitch=.*/HandleLidSwitch=ignore/' /etc/systemd/logind.conf
    sudo sed -i 's/^#*HandleLidSwitchExternalPower=.*/HandleLidSwitchExternalPower=ignore/' /etc/systemd/logind.conf
    sudo systemctl restart systemd-logind || true
fi

# 3. Configure UFW Firewall (SSH + Web)
echo "[3/5] Configuring UFW firewall (22/tcp, 80/tcp, 443/tcp)..."
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

# 4. Initialize .env with a fresh cryptographic secret key if not present
echo "[4/5] Checking .env configuration..."
if [ ! -f .env ]; then
    SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
    cat > .env <<EOF
BOOKFLOW_DOMAIN=localhost
BOOKFLOW_PUBLIC_URL=https://localhost
BOOKFLOW_SECRET_KEY=${SECRET_KEY}
BOOKFLOW_COOKIE_SECURE=true
BOOKFLOW_DEV_CHECKOUT=true
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
EOF

    echo "Created .env with generated BOOKFLOW_SECRET_KEY."
else
    echo ".env already exists, keeping existing configuration."
fi

# 5. Build and start Book-Flow + Caddy
echo "[5/5] Building and starting Book-Flow containers..."
sudo docker compose up -d --build

LOCAL_IP=$(hostname -I | awk '{print $1}')
echo ""
echo "=== Setup Complete! ==="
echo "Local URL (from notebook): https://localhost"
echo "LAN URL (from your PC):    http://${LOCAL_IP}:8000 (if port 8000 exposed) or via Caddy"
echo ""
echo "Next step — create your publisher account:"
echo "  sudo docker compose exec bookflow python -m source.scripts.create_user marc@bookflow.local Test1234 publisher"
