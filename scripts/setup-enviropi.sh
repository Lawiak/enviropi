#!/bin/bash

###############################################################################
# Enviropi Pi Setup Script
# This script automates the setup of the Enviropi sensor/display node
# Run as: ./setup-enviropi.sh
###############################################################################

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
VENV_PATH="$HOME/enviroplus-python/enviroplus_venv"
REPO_PATH="${1:-.}"

echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}Enviropi Setup Script${NC}"
echo -e "${GREEN}================================${NC}"
echo ""

# Check if running on Raspberry Pi
if ! grep -q "Raspberry Pi" /proc/cpuinfo 2>/dev/null; then
    echo -e "${YELLOW}Warning: This doesn't appear to be a Raspberry Pi${NC}"
    echo "Continuing anyway..."
    echo ""
fi

# Step 1: Update system
echo -e "${GREEN}[1/8] Updating system packages...${NC}"
sudo apt update
sudo apt upgrade -y
sudo apt install -y \
    python3-pip \
    python3-venv \
    git \
    curl \
    libopenjp2-7 \
    libtiff5 \
    libjasper1 \
    libharfbuzz0b \
    libwebp6 \
    libtk0 \
    libxcb1 \
    libharfbuzz0b \
    libwebpdemux0

echo -e "${GREEN}✓ System updated${NC}"
echo ""

# Step 2: Enable I2C and SPI
echo -e "${GREEN}[2/8] Enabling I2C and SPI...${NC}"

# Check if I2C and SPI are enabled
I2C_ENABLED=$(grep -c "^dtparam=i2c_arm=on" /boot/firmware/config.txt 2>/dev/null || echo 0)
SPI_ENABLED=$(grep -c "^dtparam=spi=on" /boot/firmware/config.txt 2>/dev/null || echo 0)

if [ "$I2C_ENABLED" -eq 0 ]; then
    echo "Enabling I2C..."
    echo "dtparam=i2c_arm=on" | sudo tee -a /boot/firmware/config.txt > /dev/null
else
    echo "I2C already enabled"
fi

if [ "$SPI_ENABLED" -eq 0 ]; then
    echo "Enabling SPI..."
    echo "dtparam=spi=on" | sudo tee -a /boot/firmware/config.txt > /dev/null
else
    echo "SPI already enabled"
fi

echo -e "${GREEN}✓ I2C and SPI configured${NC}"
echo ""

# Step 3: Create Python virtual environment
echo -e "${GREEN}[3/8] Creating Python virtual environment...${NC}"
mkdir -p "$(dirname "$VENV_PATH")"
if [ ! -d "$VENV_PATH" ]; then
    python3 -m venv "$VENV_PATH"
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${YELLOW}Virtual environment already exists${NC}"
fi
echo ""

# Step 4: Install Python dependencies
echo -e "${GREEN}[4/8] Installing Python dependencies...${NC}"
source "$VENV_PATH/bin/activate"
pip install --upgrade pip
pip install \
    bme280==0.0.3 \
    st7735==0.0.1 \
    smbus2==0.4.1 \
    Pillow==8.3.2 \
    prometheus-client==0.11.0
deactivate
echo -e "${GREEN}✓ Python dependencies installed${NC}"
echo ""

# Step 5: Copy Python scripts
echo -e "${GREEN}[5/8] Copying Python scripts...${NC}"
if [ -f "$REPO_PATH/enviropi/basement_monitor.py" ]; then
    cp "$REPO_PATH/enviropi/basement_monitor.py" "$HOME/"
    chmod +x "$HOME/basement_monitor.py"
    echo "✓ basement_monitor.py copied"
fi

if [ -f "$REPO_PATH/enviropi/enviro_prometheus_exporter.py" ]; then
    cp "$REPO_PATH/enviropi/enviro_prometheus_exporter.py" "$HOME/"
    chmod +x "$HOME/enviro_prometheus_exporter.py"
    echo "✓ enviro_prometheus_exporter.py copied"
fi
echo -e "${GREEN}✓ Scripts copied${NC}"
echo ""

# Step 6: Install systemd services
echo -e "${GREEN}[6/8] Installing systemd services...${NC}"

if [ -f "$REPO_PATH/enviropi/basement-monitor.service" ]; then
    echo "Installing basement-monitor.service..."
    sudo cp "$REPO_PATH/enviropi/basement-monitor.service" /etc/systemd/system/
    sudo sed -i "s|\$USER|$USER|g" /etc/systemd/system/basement-monitor.service
fi

if [ -f "$REPO_PATH/enviropi/enviro-prometheus-exporter.service" ]; then
    echo "Installing enviro-prometheus-exporter.service..."
    sudo cp "$REPO_PATH/enviropi/enviro-prometheus-exporter.service" /etc/systemd/system/
    sudo sed -i "s|\$USER|$USER|g" /etc/systemd/system/enviro-prometheus-exporter.service
fi

sudo systemctl daemon-reload
echo -e "${GREEN}✓ Systemd services installed${NC}"
echo ""

# Step 7: Test hardware connectivity
echo -e "${GREEN}[7/8] Testing hardware connectivity...${NC}"

# Test I2C
if command -v i2cdetect &> /dev/null; then
    echo "I2C devices detected:"
    i2cdetect -y 1 || echo "Warning: Could not detect I2C devices"
else
    echo -e "${YELLOW}i2cdetect not found. Install i2c-tools: sudo apt install i2c-tools${NC}"
fi

echo -e "${GREEN}✓ Hardware test complete${NC}"
echo ""

# Step 8: Start services
echo -e "${GREEN}[8/8] Starting services...${NC}"
sudo systemctl enable basement-monitor.service
sudo systemctl enable enviro-prometheus-exporter.service
sudo systemctl start basement-monitor.service
sudo systemctl start enviro-prometheus-exporter.service

echo "Checking service status..."
systemctl status basement-monitor.service --no-pager -l
echo ""
systemctl status enviro-prometheus-exporter.service --no-pager -l

echo ""
echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}Setup Complete!${NC}"
echo -e "${GREEN}================================${NC}"
echo ""
echo "Next steps:"
echo "1. Check if the LCD display is showing readings"
echo "2. Verify Prometheus exporter is running: curl http://localhost:8080/metrics"
echo "3. View logs: journalctl -u basement-monitor.service -f"
echo "4. Configure Storage Pi to scrape metrics from: http://$(hostname -I | awk '{print $1}'):8080/metrics"
echo ""
echo "To recalibrate temperature:"
echo "  Edit ~/basement_monitor.py (line ~293)"
echo "  Edit ~/enviro_prometheus_exporter.py (line ~60)"
echo "  Change TEMPERATURE_OFFSET value"
echo "  Run: sudo systemctl restart basement-monitor.service"
echo "       sudo systemctl restart enviro-prometheus-exporter.service"
echo ""

# Prompt for reboot
read -p "Do you want to reboot now? (recommended for I2C/SPI changes) [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Rebooting in 10 seconds... (Ctrl+C to cancel)"
    sleep 10
    sudo reboot
fi
