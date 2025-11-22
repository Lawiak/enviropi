#!/bin/bash

###############################################################################
# Storage Pi Setup Script
# This script automates the setup of the data storage/Grafana node
# Run as: ./setup-storage-pi.sh [ENVIROPI_IP] [REPO_PATH]
# Example: ./setup-storage-pi.sh 192.168.2.187 ~/enviropi-repo
###############################################################################

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
ENVIROPI_IP="${1:-192.168.2.187}"
REPO_PATH="${2:-.}"
WORK_DIR="$HOME/pistats"

echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}Storage Pi Setup Script${NC}"
echo -e "${GREEN}================================${NC}"
echo ""
echo "Configuration:"
echo "  Enviropi Pi IP: $ENVIROPI_IP"
echo "  Working Directory: $WORK_DIR"
echo ""

# Check if running on Raspberry Pi
if ! grep -q "Raspberry Pi" /proc/cpuinfo 2>/dev/null; then
    echo -e "${YELLOW}Warning: This doesn't appear to be a Raspberry Pi${NC}"
    echo "Continuing anyway..."
    echo ""
fi

# Step 1: Update system
echo -e "${GREEN}[1/6] Updating system packages...${NC}"
sudo apt update
sudo apt upgrade -y
sudo apt install -y \
    git \
    curl \
    wget

echo -e "${GREEN}✓ System updated${NC}"
echo ""

# Step 2: Install Docker
echo -e "${GREEN}[2/6] Installing Docker and Docker Compose...${NC}"

if ! command -v docker &> /dev/null; then
    echo "Installing Docker..."
    curl -sSL https://get.docker.com | sh
    sudo usermod -aG docker "$USER"
    echo -e "${YELLOW}Note: Docker group added. You may need to log out and back in.${NC}"
else
    echo "Docker already installed"
fi

if ! command -v docker-compose &> /dev/null; then
    echo "Installing Docker Compose..."
    sudo apt install -y docker-compose-plugin
    # Alternative for older systems:
    # sudo apt install -y docker-compose
fi

echo -e "${GREEN}✓ Docker installed${NC}"
echo ""

# Step 3: Create working directory structure
echo -e "${GREEN}[3/6] Creating working directory structure...${NC}"
mkdir -p "$WORK_DIR"/{prometheus,grafana/provisioning/{datasources,dashboards}}
echo -e "${GREEN}✓ Directories created${NC}"
echo ""

# Step 4: Copy configuration files
echo -e "${GREEN}[4/6] Copying configuration files...${NC}"

# Copy docker-compose
if [ -f "$REPO_PATH/pitop-server/docker-compose.yml" ]; then
    cp "$REPO_PATH/pitop-server/docker-compose.yml" "$WORK_DIR/"
    echo "✓ docker-compose.yml copied"
fi

# Copy Prometheus configuration
if [ -f "$REPO_PATH/pitop-server/prometheus/prometheus.yml" ]; then
    cp "$REPO_PATH/pitop-server/prometheus/prometheus.yml" "$WORK_DIR/prometheus/"
    echo "✓ prometheus.yml copied"
fi

# Copy Grafana provisioning
if [ -f "$REPO_PATH/pitop-server/grafana/provisioning/datasources/datasource.yml" ]; then
    cp "$REPO_PATH/pitop-server/grafana/provisioning/datasources/datasource.yml" \
        "$WORK_DIR/grafana/provisioning/datasources/"
    echo "✓ datasource.yml copied"
fi

if [ -f "$REPO_PATH/pitop-server/grafana/provisioning/dashboards/dashboard.yml" ]; then
    cp "$REPO_PATH/pitop-server/grafana/provisioning/dashboards/dashboard.yml" \
        "$WORK_DIR/grafana/provisioning/dashboards/"
    echo "✓ dashboard.yml copied"
fi

if [ -f "$REPO_PATH/pitop-server/grafana/provisioning/dashboards/raspberry-pi-dashboard.json" ]; then
    cp "$REPO_PATH/pitop-server/grafana/provisioning/dashboards/raspberry-pi-dashboard.json" \
        "$WORK_DIR/grafana/provisioning/dashboards/"
    echo "✓ raspberry-pi-dashboard.json copied"
fi

echo -e "${GREEN}✓ Configuration files copied${NC}"
echo ""

# Step 5: Update Prometheus configuration with Enviropi IP
echo -e "${GREEN}[5/6] Updating Prometheus configuration...${NC}"

PROM_CONFIG="$WORK_DIR/prometheus/prometheus.yml"
if [ -f "$PROM_CONFIG" ]; then
    # Update the target IP for enviro-plus job
    sed -i "s/192\.168\.2\.187/$ENVIROPI_IP/g" "$PROM_CONFIG"
    echo "✓ Updated Prometheus target IP to: $ENVIROPI_IP"

    # Show the updated configuration
    echo ""
    echo "Updated enviro-plus job configuration:"
    grep -A 5 "job_name: 'enviro-plus'" "$PROM_CONFIG" || true
else
    echo -e "${YELLOW}Warning: Prometheus configuration not found${NC}"
fi

echo -e "${GREEN}✓ Prometheus configured${NC}"
echo ""

# Step 6: Start Docker services
echo -e "${GREEN}[6/6] Starting Docker services...${NC}"

cd "$WORK_DIR"

# Check if user can run docker without sudo
if id -nG "$USER" | grep -qw docker; then
    echo "Starting services..."
    docker-compose up -d
else
    echo "Note: You'll need to add your user to the docker group or use sudo"
    echo "To fix this, run: sudo usermod -aG docker $USER"
    echo "Then log out and back in."
    echo ""
    echo "For now, trying with sudo..."
    sudo docker-compose up -d
fi

# Wait for services to start
echo "Waiting for services to start..."
sleep 5

# Check status
if command -v docker-compose &> /dev/null; then
    docker-compose ps
else
    docker compose ps
fi

echo ""
echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}Setup Complete!${NC}"
echo -e "${GREEN}================================${NC}"
echo ""
echo "Services started:"
echo "  - Prometheus: http://localhost:9090"
echo "  - Grafana: http://localhost:3001 (admin/admin)"
echo "  - Node Exporter: http://localhost:9100"
echo "  - Pi Exporter: http://localhost:9110"
echo ""
echo "Next steps:"
echo "1. Access Grafana at http://$(hostname -I | awk '{print $1}'):3001"
echo "2. Login with admin/admin"
echo "3. Go to Settings > Datasources to verify Prometheus connection"
echo "4. Check Grafana dashboards for data"
echo ""
echo "Verify Enviropi metrics are being scraped:"
echo "  curl http://$ENVIROPI_IP:8080/metrics"
echo ""
echo "Check Prometheus targets:"
echo "  http://localhost:9090/targets"
echo ""
echo "View service logs:"
echo "  cd $WORK_DIR"
echo "  docker-compose logs -f prometheus"
echo "  docker-compose logs -f grafana"
echo ""

# Ask user to verify connectivity
echo -e "${YELLOW}Note: If Prometheus shows 'DOWN' for the enviro-plus job,${NC}"
echo -e "${YELLOW}make sure the Enviropi Pi IP address is correct.${NC}"
echo ""
echo "Configured Enviropi IP: $ENVIROPI_IP"
echo "If this is incorrect, edit: $PROM_CONFIG"
echo "And restart services: docker-compose restart prometheus"
