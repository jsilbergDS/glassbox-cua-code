#!/usr/bin/env bash
# One-time setup for a fresh Ubuntu x86 server that runs the episodes (the Docker host).
# Tested on Ubuntu 24.04 and 26.04. Run as root:  bash setup_server.sh <username>
# Creates a sudo user with your root SSH keys, locks SSH down to keys only,
# and installs Docker + Compose, git, uv (Python 3.11), and Node 24 LTS.
# GB_DATA (default /srv/glassbox) is the data directory for snapshots and episodes.
set -euo pipefail

USER_NAME="${1:?usage: setup_server.sh <username>}"
DATA_DIR="${GB_DATA:-/srv/glassbox}"

if [ "$(id -u)" -ne 0 ]; then echo "run as root" >&2; exit 1; fi
. /etc/os-release
if [ "$ID" != ubuntu ] || [ "$(uname -m)" != x86_64 ]; then
  echo "expected Ubuntu on x86_64, got $ID on $(uname -m)" >&2; exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y upgrade
apt-get install -y ca-certificates curl gnupg git build-essential jq htop tmux \
  ufw fail2ban unattended-upgrades

# User with the same SSH keys root has
if ! id "$USER_NAME" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$USER_NAME"
fi
usermod -aG sudo "$USER_NAME"
echo "$USER_NAME ALL=(ALL) NOPASSWD:ALL" > "/etc/sudoers.d/90-$USER_NAME"
chmod 440 "/etc/sudoers.d/90-$USER_NAME"
install -d -m 700 -o "$USER_NAME" -g "$USER_NAME" "/home/$USER_NAME/.ssh"
install -m 600 -o "$USER_NAME" -g "$USER_NAME" /root/.ssh/authorized_keys \
  "/home/$USER_NAME/.ssh/authorized_keys"

# SSH: keys only, no root login
cat > /etc/ssh/sshd_config.d/90-glassbox.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
systemctl restart ssh

# Firewall: only SSH in. App and DB ports stay on Docker-internal networks.
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw --force enable

# Docker Engine + Compose plugin from Docker's apt repo
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
usermod -aG docker "$USER_NAME"
# Many parallel episodes means many bridge networks; widen the default pool.
cat > /etc/docker/daemon.json <<'EOF'
{
  "default-address-pools": [{"base": "10.200.0.0/14", "size": 24}],
  "log-driver": "local",
  "log-opts": {"max-size": "50m"}
}
EOF
systemctl restart docker

# Node 24 LTS from NodeSource (Node 20 is end-of-life)
curl -fsSL https://deb.nodesource.com/setup_24.x | bash -
apt-get install -y nodejs

# uv and Python 3.11 for the user
sudo -u "$USER_NAME" -H bash -lc 'curl -LsSf https://astral.sh/uv/install.sh | sh'
sudo -u "$USER_NAME" -H bash -lc 'cd ~ && ~/.local/bin/uv python install 3.11'

# Data directory for app snapshots and episode workspaces
install -d -o "$USER_NAME" -g "$USER_NAME" "$DATA_DIR"

echo
echo "Done. Log in as $USER_NAME, then check:"
echo "  docker run --rm hello-world && docker compose version && node -v && ~/.local/bin/uv --version"
