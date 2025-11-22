# Setup Instructions - Enviropi Monitoring System

This guide covers the complete setup of the Enviropi environmental monitoring system on new Raspberry Pis.

## Prerequisites

### Hardware Required
- Raspberry Pi Zero W (for sensor/display)
- Raspberry Pi 4 or later (for data storage/Grafana)
- Enviropi Board with BME280 and ST7735 display
- Micro USB power supply for Pi Zero
- SD cards for both Pis
- Network connectivity (WiFi or Ethernet)
- SSH key access configured

### Software Requirements
- Raspberry Pi OS (Bullseye or later)
- Python 3.7+
- Docker and Docker Compose (for storage Pi)
- Internet connection for package installation

## Part 1: Initial Raspberry Pi Setup

### Both Pis
1. **Flash OS to SD cards**
   ```bash
   # Download and use Raspberry Pi Imager to flash Raspberry Pi OS (Lite recommended)
   # Enable SSH during configuration
   ```

2. **Initial Configuration**
   ```bash
   sudo raspi-config
   # Enable I2C (Interface Options > I2C)
   # Enable SPI (Interface Options > SPI) - only needed for sensor Pi
   # Set hostname (System Options > Hostname)
   # Expand filesystem (Advanced Options > Expand Filesystem)
   ```

3. **Update System**
   ```bash
   sudo apt update
   sudo apt upgrade -y
   sudo apt install -y git curl wget
   ```

4. **Configure SSH Keys** (if not done during imaging)
   ```bash
   ssh-keygen -t ed25519
   # Copy public key to Pi ~/.ssh/authorized_keys
   ```

## Part 2: Enviropi Pi Setup (Sensor/Display)

### 1. Clone Repository
```bash
cd ~
git clone <repository-url> enviropi-repo
cd enviropi-repo
```

### 2. Install Display Dependencies
```bash
sudo apt install -y \
    python3-pip \
    python3-venv \
    libopenjp2-7 \
    libtiff5 \
    libjasper1 \
    libharfbuzz0b \
    libwebp6 \
    libtk0 \
    libxcb1 \
    libharfbuzz0b \
    libwebpdemux0
```

### 3. Create Python Virtual Environment
```bash
mkdir -p ~/enviroplus-python
cd ~/enviroplus-python
python3 -m venv enviroplus_venv
source enviroplus_venv/bin/activate
```

### 4. Install Python Dependencies
```bash
pip install --upgrade pip
pip install \
    bme280==0.0.3 \
    st7735==0.0.1 \
    smbus2==0.4.1 \
    Pillow==8.3.2 \
    prometheus-client==0.11.0
```

### 5. Set Up Display Fonts
```bash
cd ~
mkdir -p fonts
# Copy or download DejaVuSans.ttf
# Verify location: /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
```

### 6. Configure Systemd Services

**Create basement-monitor.service:**
```bash
sudo nano /etc/systemd/system/basement-monitor.service
```
Copy content from `enviropi/basement-monitor.service`

**Create enviro-prometheus-exporter.service:**
```bash
sudo nano /etc/systemd/system/enviro-prometheus-exporter.service
```
Copy content from `enviropi/enviro-prometheus-exporter.service`

### 7. Copy Scripts to Home Directory
```bash
cp enviropi/basement_monitor.py ~
cp enviropi/enviro_prometheus_exporter.py ~
chmod +x ~/basement_monitor.py
chmod +x ~/enviro_prometheus_exporter.py
```

### 8. Enable and Start Services
```bash
sudo systemctl daemon-reload
sudo systemctl enable basement-monitor.service
sudo systemctl enable enviro-prometheus-exporter.service
sudo systemctl start basement-monitor.service
sudo systemctl start enviro-prometheus-exporter.service
```

### 9. Verify Installation
```bash
# Check service status
systemctl status basement-monitor.service
systemctl status enviro-prometheus-exporter.service

# Check logs
journalctl -u basement-monitor.service -n 50
journalctl -u enviro-prometheus-exporter.service -n 50

# Test Prometheus endpoint
curl http://localhost:8080/metrics
```

## Part 3: Data Storage Pi Setup (Prometheus/Grafana)

### 1. Clone Repository
```bash
cd ~
git clone <repository-url> enviropi-repo
cd enviropi-repo
```

### 2. Install Docker
```bash
curl -sSL https://get.docker.com | sh
sudo usermod -aG docker pi
# Log out and back in to apply group changes
```

### 3. Install Docker Compose
```bash
sudo apt install -y docker-compose-plugin
# Or for older systems:
sudo apt install -y docker-compose
```

### 4. Create Monitoring Directory
```bash
mkdir -p ~/pistats/prometheus
mkdir -p ~/pistats/grafana/provisioning/datasources
mkdir -p ~/pistats/grafana/provisioning/dashboards
```

### 5. Copy Configuration Files
```bash
cp pitop-server/docker-compose.yml ~/pistats/
cp pitop-server/prometheus/prometheus.yml ~/pistats/prometheus/
cp -r pitop-server/grafana/provisioning/* ~/pistats/grafana/provisioning/
```

### 6. Update Prometheus Configuration

Edit `~/pistats/prometheus/prometheus.yml` and verify:
```yaml
- job_name: 'enviro-plus'
  scrape_interval: 30s
  metrics_path: /metrics
  static_configs:
    - targets: ['<ENVIROPI_IP>:8080']
```

Replace `<ENVIROPI_IP>` with the actual IP of your Enviropi Pi (e.g., `192.168.2.187`).

### 7. Fix Network Issues in Docker Compose

If using Prometheus and Grafana to monitor a device on the network:
```bash
# Option 1: Use host network (for container-to-host communication)
# In docker-compose.yml, add to services that need network access:
# network_mode: "host"

# Option 2: Use bridge network with correct target IP
# Ensure targets use the actual network IP, not container names
```

### 8. Start Services
```bash
cd ~/pistats
docker-compose up -d
```

### 9. Verify Installation
```bash
# Check containers
docker-compose ps

# Check logs
docker-compose logs -f pistats-prometheus
docker-compose logs -f pistats-grafana

# Access Prometheus
curl http://localhost:9090

# Access Grafana
curl http://localhost:3001
```

### 10. Configure Grafana

1. Open http://pitop.speedport.ip:3001 in browser
2. Default login: `admin` / `admin`
3. Verify datasource is configured:
   - Settings > Datasources
   - Should show Prometheus pointing to `http://prometheus:9090`
4. Import/verify dashboard:
   - Dashboards > Import
   - Or check Raspberry Pi dashboard in list

## Part 4: Network Configuration

### 1. Set Fixed IPs (Optional but Recommended)

For Enviropi:
```bash
sudo nano /etc/dhcpcd.conf
# Add:
interface wlan0
static ip_address=192.168.2.187/24
static routers=192.168.2.1
static domain_name_servers=192.168.2.1
```

For Data Storage Pi:
```bash
sudo nano /etc/dhcpcd.conf
# Add:
interface eth0
static ip_address=192.168.2.50/24
static routers=192.168.2.1
static domain_name_servers=192.168.2.1
```

### 2. Add Hostname DNS Resolution

On your local machine's `/etc/hosts`:
```
<ENVIROPI_IP>    enviropi.speedport.ip
<STORAGE_IP>     pitop.speedport.ip
```

Or configure in your router's DHCP/DNS settings.

## Part 5: Verification Checklist

- [ ] Enviropi Pi powers on and connects to network
- [ ] LCD display shows temperature and humidity readings
- [ ] Display updates every 2.5 seconds
- [ ] SSH access works to both Pis
- [ ] Prometheus exporter responds on port 8080
- [ ] Prometheus metrics are properly formatted
- [ ] Prometheus is scraping metrics from Enviropi
- [ ] Grafana dashboard shows data points
- [ ] Historical data is visible in Grafana

## Part 6: Post-Installation

### Temperature Calibration

If the temperature readings are not accurate:

1. **Compare with known thermometer**
   - Measure actual room temperature
   - Note the difference with displayed temperature

2. **Update offset value**
   - Edit `TEMPERATURE_OFFSET` in both scripts:
     - `~/basement_monitor.py` (around line 293)
     - `~/enviro_prometheus_exporter.py` (around line 60)
   - Change from `-2.0` to the measured difference
   - Example: if sensor reads 3°C high, set to `-3.0`

3. **Restart services**
   ```bash
   sudo systemctl restart basement-monitor.service
   sudo systemctl restart enviro-prometheus-exporter.service
   ```

### Backup Configuration

```bash
# Backup Prometheus data
docker-compose exec pistats-prometheus tar czf /tmp/prometheus-backup.tar.gz /prometheus
docker cp pistats-prometheus:/tmp/prometheus-backup.tar.gz ~/prometheus-backup.tar.gz

# Backup Grafana data
docker-compose exec pistats-grafana tar czf /tmp/grafana-backup.tar.gz /var/lib/grafana
docker cp pistats-grafana:/tmp/grafana-backup.tar.gz ~/grafana-backup.tar.gz
```

## Troubleshooting

### Enviropi Display Not Showing

```bash
# Test SPI connectivity
ls /dev/spi*

# Check I2C devices
i2cdetect -y 1

# Monitor service logs
journalctl -u basement-monitor.service -f
```

### Prometheus Not Scraping Metrics

```bash
# Verify network connectivity
ping <ENVIROPI_IP>
curl http://<ENVIROPI_IP>:8080/metrics

# Check Prometheus targets
curl http://localhost:9090/api/v1/targets
```

### Grafana Dashboard Empty

1. Verify datasource connection
2. Check Prometheus has data points
3. Try adjusting time range in Grafana

### High Temperature Readings

- Verify CPU temperature compensation is working
- Check sensor isn't mounted too close to CPU
- Consider adding a heatsink
- Verify calibration offset is correct

## Advanced Configuration

### Change Scrape Intervals

Edit `prometheus.yml`:
```yaml
global:
  scrape_interval: 15s  # Change this value
```

### Adjust Display Update Frequency

In `basement_monitor.py`:
```python
time.sleep(2.5)  # Change to desired seconds
```

In `enviro_prometheus_exporter.py`:
```python
time.sleep(10)  # Change to desired seconds
```

### Add Additional Sensors

Modify the scripts to read from additional I2C or SPI devices:
1. Identify device I2C/SPI address
2. Add initialization code
3. Update metrics collection
4. Add Prometheus gauges for new metrics

## Additional Resources

- [Raspberry Pi Documentation](https://www.raspberrypi.org/documentation/)
- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
