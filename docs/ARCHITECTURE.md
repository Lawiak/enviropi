# System Architecture Documentation

## Overview

The Enviropi system is a distributed environmental monitoring solution consisting of two main components: a sensor/display node and a data aggregation/visualization node.

```
┌─────────────────────────────────────────────────────────────────┐
│                    Network (Local LAN)                          │
├─────────────────────┬───────────────────────────────────────────┤
│                     │                                           │
┌─────────────────────▼────────┐        ┌──────────────────────┐ │
│     Enviropi Pi              │        │   Storage Pi         │ │
│   (Raspberry Pi Zero W)       │        │ (Raspberry Pi 4+)    │ │
│                              │        │                      │ │
│ ┌────────────────────────┐   │        │ ┌──────────────────┐ │ │
│ │   Hardware Layer       │   │        │ │  Docker Services │ │ │
│ │ ┌────────────────────┐ │   │        │ │ ┌──────────────┐ │ │ │
│ │ │   Enviropi Board   │ │   │        │ │ │ Prometheus   │ │ │ │
│ │ │ ┌────┐ ┌────────┐ │ │   │        │ │ │ (TSDB)       │ │ │ │
│ │ │ │BME │ │ST7735  │ │ │   │        │ │ │ :9090        │ │ │ │
│ │ │ │280 │ │Display │ │ │   │        │ │ └──────────────┘ │ │ │
│ │ │ └────┘ └────────┘ │ │   │        │ │                  │ │ │
│ │ └────────────────────┘ │   │        │ │ ┌──────────────┐ │ │ │
│ │ I2C:1 | SPI:0,1       │   │        │ │ │  Grafana     │ │ │ │
│ └────────────────────────┘   │        │ │ │  (Dashboard) │ │ │ │
│                              │        │ │ │  :3001       │ │ │ │
│ ┌────────────────────────┐   │        │ │ └──────────────┘ │ │ │
│ │  Python Layer          │   │        │ │                  │ │ │
│ │ ┌────────────────────┐ │   │        │ │ ┌──────────────┐ │ │ │
│ │ │basement_monitor.py │ │   │        │ │ │Node Exporter │ │ │ │
│ │ │(Display + Local)   │ │   │        │ │ │ :9100        │ │ │ │
│ │ └────────────────────┘ │   │        │ │ └──────────────┘ │ │ │
│ │ ┌────────────────────┐ │   │        │ │                  │ │ │
│ │ │env_prometheus_     │ │   │        │ │ ┌──────────────┐ │ │ │
│ │ │exporter.py         │ │   │        │ │ │Pi Exporter   │ │ │ │
│ │ │(Metrics Export)    │ │   │        │ │ │ :9110        │ │ │ │
│ │ │ :8080/metrics      │ │   │        │ │ └──────────────┘ │ │ │
│ │ └────────────────────┘ │   │        │ └──────────────────┘ │ │ │
│ └────────────────────────┘   │        │                      │ │
│                              │        │ ┌──────────────────┐ │ │
│ ┌────────────────────────┐   │        │ │ Docker Network   │ │ │
│ │  Systemd Services      │   │        │ │ (monitoring)     │ │ │
│ │ • basement-monitor     │   │        │ └──────────────────┘ │ │
│ │ • enviro-prometheus-   │   │        └──────────────────────┘ │
│ │   exporter             │   │                                │
│ └────────────────────────┘   │                                │
└──────────────────────────────┘                                │
        │                                       │              │
        │      HTTP GET /metrics                │              │
        │      (Every 30 seconds)               │              │
        └──────────────────────────────────────►│              │
                                                │              │
                                    Prometheus scrapes metrics  │
                                                │              │
                                     Grafana queries data ───► │
                                                                │
└──────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Enviropi Pi (Sensor Node)

#### Hardware Stack

**I2C Bus (Address 0x77)**
- BME280 Environmental Sensor
  - Temperature sensor (internal + CPU compensation)
  - Humidity sensor
  - Pressure sensor
  - Update frequency: Configurable in bme280 library

**SPI Bus (Port 0, CS 1)**
- ST7735 LCD Display
  - 160x80 pixels
  - RGB 16-bit color
  - GPIO-based backlight control
  - Rotation: 270 degrees (portrait mode)

**System Hardware**
- I2C Bus: `/dev/i2c-1`
- SPI Device: `/dev/spidev0.1`
- GPIO: GPIO9 (DC), GPIO12 (Backlight)

#### Software Stack

**Python Virtual Environment**
- Location: `/home/<USERNAME>/enviroplus-python/enviroplus_venv/`
- Python Version: 3.7+
- Isolated dependencies prevent system conflicts

**Key Libraries**
```python
bme280           # BME280 sensor communication
st7735           # LCD display driver
smbus2           # I2C communication
PIL/Pillow       # Image manipulation
prometheus_client # Metrics export
```

**Systemd Services**

Both services run as user `<USERNAME>` for GPIO/I2C access:

1. **basement-monitor.service**
   - Runs: `basement_monitor.py`
   - Dependencies: `network.target`
   - Restart Policy: Always (with 5-second delay)
   - Logs: journalctl
   - Purpose: Local LCD display updates

2. **enviro-prometheus-exporter.service**
   - Runs: `enviro_prometheus_exporter.py`
   - Dependencies: `network.target`
   - Restart Policy: Always (with 5-second delay)
   - Logs: journalctl
   - Purpose: Metrics export for Prometheus

#### Data Flow

```
┌──────────────────┐
│  BME280 Sensor   │
│  (I2C Bus 0x77)  │
└────────┬─────────┘
         │ Read every cycle
         ▼
┌──────────────────────────────┐
│  basement_monitor.py         │
│  (Main monitoring loop)       │
├──────────────────────────────┤
│ 1. Read raw temperature      │
│ 2. Read humidity             │
│ 3. Get CPU temperature       │
│ 4. Apply compensation        │
│ 5. Apply calibration offset  │
│ 6. Format for display        │
│ 7. Update LCD screen         │
│ Update: 2.5 seconds          │
└──────────┬───────────────────┘
           │
           ├──────────┐
           │          │
           ▼          ▼
    ┌──────────┐  ┌─────────────────────┐
    │ST7735    │  │enviro_prometheus_   │
    │Display   │  │exporter.py          │
    │(Local)   │  │(Network Export)     │
    └──────────┘  │                     │
                  │ Metrics collection  │
                  │ Background thread   │
                  │ Update: 10 seconds  │
                  └──────────┬──────────┘
                             │
                             ▼
                  ┌──────────────────────┐
                  │ Prometheus Metrics   │
                  │ (Port 8080)          │
                  │ Endpoints:           │
                  │ / - Health check     │
                  │ /metrics - Data      │
                  └──────────────────────┘
```

### 2. Storage Pi (Data Aggregation Node)

#### Hardware Stack

Standard Raspberry Pi 4/5 with:
- Ethernet or WiFi for network connectivity
- Sufficient storage for Docker volumes (Prometheus data, Grafana dashboards)
- More powerful CPU than Pi Zero for running multiple containers

#### Docker Stack

**Services** (via docker-compose.yml)

1. **Prometheus (prom/prometheus:latest)**
   - Container: `pistats-prometheus`
   - Port: 9090
   - Volume: `prometheus-data:/prometheus` (30-day retention)
   - Configuration: `./prometheus/prometheus.yml`
   - Network: `monitoring` (bridge)

2. **Grafana (grafana/grafana:latest)**
   - Container: `pistats-grafana`
   - Port: 3001 (mapped from 3000)
   - Volume: `grafana-data:/var/lib/grafana`
   - Network: `monitoring` (bridge)
   - Environment:
     - GF_SECURITY_ADMIN_PASSWORD: admin
     - GF_USERS_ALLOW_SIGN_UP: false

3. **Node Exporter (prom/node-exporter:latest)**
   - Container: `pistats-node-exporter`
   - Port: 9100
   - Purpose: System metrics for storage Pi
   - Network: `monitoring` (bridge)

4. **Pi Exporter (custom build)**
   - Container: `pistats-pi-exporter`
   - Port: 9110
   - Purpose: Pi-specific metrics (temperature, throttling, etc.)
   - Requires: `/sys`, `/opt/vc` volumes
   - Network: `monitoring` (bridge)

#### Networking

**Docker Compose Network**
- Name: `monitoring`
- Type: Bridge network
- Allows container-to-container communication via container names

**External Connectivity**
- Prometheus target for Enviropi: `<ENVIROPI_IP>:8080`
  - Uses host IP, not container name (cross-host communication)
- Grafana datasource for Prometheus: `http://prometheus:9090`
  - Uses container name (same network)

#### Prometheus Configuration

**prometheus.yml Structure**

```yaml
global:
  scrape_interval: 15s      # Default scrape interval
  evaluation_interval: 15s  # Default evaluation interval

scrape_configs:
  - job_name: 'prometheus'  # Self-monitoring
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'node_exporter'  # Storage Pi system metrics
    static_configs:
      - targets: ['node_exporter:9100']

  - job_name: 'raspberry_pi'  # Storage Pi-specific metrics
    static_configs:
      - targets: ['pi_exporter:9110']

  - job_name: 'enviro-plus'  # Basement environmental metrics
    scrape_interval: 30s      # Overridden interval
    metrics_path: /metrics
    static_configs:
      - targets: ['<ENVIROPI_IP>:8080']
```

**Metrics Collected**

From Enviropi:
- `basement_temperature_celsius`
- `basement_temperature_raw_celsius`
- `basement_humidity_percent`
- `basement_cpu_temperature_celsius`

From Storage Pi:
- `node_*` (system metrics like CPU, memory, disk)
- `pi_*` (Pi-specific like temperature, throttling status)

#### Grafana Provisioning

**Automatic Configuration**
- Datasources: `./grafana/provisioning/datasources/`
- Dashboards: `./grafana/provisioning/dashboards/`

**Pre-configured Datasource**
- Name: Prometheus
- URL: `http://prometheus:9090`
- Type: Prometheus
- Default: Yes

**Available Dashboards**
- Raspberry Pi Dashboard: Predefined dashboard for system metrics
- Custom basement dashboard: Can be imported/created

### 3. Temperature Compensation Algorithm

The temperature readings go through a multi-stage processing pipeline:

#### Stage 1: Raw Sensor Reading
```python
raw_temp = bme280.get_temperature()  # Direct from sensor
```
Issues: Affected by CPU heat

#### Stage 2: CPU Compensation
```python
# Maintain rolling average of CPU temperature
if len(cpu_temps) >= 5:
    cpu_temps = cpu_temps[1:] + [cpu_temp]
else:
    cpu_temps.append(cpu_temp)

avg_cpu_temp = sum(cpu_temps) / len(cpu_temps)

# Apply compensation formula
compensated_temp = raw_temp - ((avg_cpu_temp - raw_temp) / COMPENSATION_FACTOR)
```

**COMPENSATION_FACTOR = 2.25**
- Derived empirically
- Represents the relationship between CPU temperature delta and sensor error
- Higher values = more aggressive compensation

#### Stage 3: Calibration Offset
```python
TEMPERATURE_OFFSET = -2.0  # Adjust based on calibration

calibrated_temp = compensated_temp + TEMPERATURE_OFFSET
```

**Why -2.0°C?**
- Sensor reads approximately 2°C higher than actual room temperature
- Even with CPU compensation, systematic bias remains
- Fixed offset corrects for this bias

#### Example Calculation

```
Actual room temperature: 20°C
Raw sensor reading: 24°C (due to CPU heat and sensor bias)
CPU temperature: 55°C
Average CPU temp (rolling): 54°C

Compensation:
delta = 54 - 24 = 30°C
compensated = 24 - (30 / 2.25) = 24 - 13.33 = 10.67°C (WRONG)

Actually uses:
compensated = 24 - ((54 - 24) / 2.25) = 10.67°C (still wrong)

With calibration:
calibrated = 10.67 + (-2.0) = 8.67°C (still not right!)

The compensation factor and offset need adjustment for your specific setup.
```

### 4. Data Storage and Retention

**Prometheus Time-Series Database**

Storage parameters in docker-compose:
```
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=30d
```

**Retention Policy**
- Duration: 30 days
- Automatic deletion of data older than 30 days
- Can be modified in docker-compose.yml

**Data Directory**
- Location: Docker volume `prometheus-data`
- Maps to: `/var/lib/docker/volumes/pistats_prometheus-data/_data/`
- Size: Grows with metric volume

**Grafana Persistent Storage**
- Location: Docker volume `grafana-data`
- Contains: Dashboards, alerts, user data
- Persists across container restarts

### 5. Monitoring and Observability

**Logging**

Enviropi:
```bash
# Display logs
journalctl -u basement-monitor.service -f
journalctl -u basement-monitor.service -n 100 -p err

# Exporter logs
journalctl -u enviro-prometheus-exporter.service -f
```

Storage Pi:
```bash
# Docker logs
docker-compose logs -f pistats-prometheus
docker-compose logs -f pistats-grafana
docker-compose logs -f pistats-node-exporter
docker-compose logs -f pistats-pi-exporter
```

**Metrics Exploration**
- Prometheus UI: http://storage-pi:9090
- Graph queries: http://storage-pi:9090/graph
- Targets status: http://storage-pi:9090/targets

**Health Checks**

From Storage Pi:
```bash
# Prometheus health
curl http://localhost:9090/-/healthy

# Grafana health
curl http://localhost:3001/api/health

# Check if Enviropi metrics are being scraped
curl http://localhost:9090/api/v1/targets | jq
```

### 6. Network Communication Pattern

```
Time-series flow:

Enviropi Pi                    Storage Pi
┌─────────────────┐           ┌──────────────────┐
│ Read Sensors    │           │ Prometheus Query │
│ (every 2.5s)    │           │ (triggered by    │
└────────┬────────┘           │  scrape config)  │
         │                    │                  │
         ├─ Update LCD        │                  │
         │  (local display)   │                  │
         │                    │                  │
         ├─ Export Metrics    │                  │
         │  (port 8080)       │                  │
         │                    │                  │
         │                    └──────┬───────────┘
         │                           │
         │                           │ HTTP GET
         │                           │ :8080/metrics
         │<──────────────────────────┤
         │    Metrics Response        │
         │    (current values)        │
         │──────────────────────────►│
         │                           │
         │                           └──────┬─────────┐
         │                                  │         │
         │                                  ▼         ▼
         │                            Store in   Update
         │                            Prometheus Dashboard
         │                                       in Grafana
         │
         ├─ Export Metrics (port 8080) - continuous
         │  every 10 seconds new values
         │
         └─ LCD updates - every 2.5 seconds
```

## Scalability Considerations

### Current Limitations
1. **Enviropi Pi Zero limitations**
   - Limited CPU for heavy processing
   - Limited RAM (512MB for original Zero)
   - WiFi connectivity can be unstable
   - Single sensor only

### Potential Expansions
1. **Multiple Sensors**
   - Use different I2C addresses
   - Add additional BME280s on I2C bus
   - Use multiplexer for more I2C devices
   - Add different sensor types (pressure, gas, light)

2. **Additional Data Collection**
   - Power consumption monitoring
   - Water usage
   - Air quality (CO2, PM2.5)
   - Noise levels

3. **Horizontal Scaling**
   - Deploy multiple Enviropi Pis in different locations
   - Add "job_name" entries to Prometheus for each Pi
   - Create location-specific Grafana dashboards

## Security Considerations

**Current Implementation**
- SSH key-based authentication (no passwords)
- Local network only (no public internet exposure)
- Docker containers with network isolation
- Grafana with local authentication

**Recommendations**
- Keep Prometheus/Grafana behind firewall
- Use network segmentation for IoT devices
- Implement authentication reverse proxy for remote access
- Regularly update base OS and Docker images
- Monitor system resource usage to detect anomalies

## Troubleshooting Architecture

### Data Not Appearing in Grafana

```
Enviropi Pi           Storage Pi          Your Browser
    │                    │                     │
    │─ Exporter Running? │                     │
    │  Check service     │                     │
    │  Logs              │                     │
    │                    │                     │
    ├─ Metrics Endpoint? │                     │
    │  curl localhost:8080/metrics             │
    │                    │                     │
    │                    ├─ Prometheus Scraping?
    │                    │  Check /targets     │
    │                    │  Check prometheus.yml
    │                    │  Check network      │
    │                    │                     │
    │                    ├─ Data In Prometheus?
    │                    │  Check /graph       │
    │                    │  Query metrics      │
    │                    │                     │
    │                    ├─ Grafana Dashboard?
    │                    │  Check datasource   │
    │                    │  Check panel query  │
    │                    │                     │
    │                    ├───────────────────►│
    │                    │   Display Metrics   │
```

## Future Enhancements

1. **Data Persistence**
   - Backup Prometheus data regularly
   - Archive old data to external storage

2. **Alerting**
   - Configure Prometheus alert rules
   - Send notifications on temperature extremes
   - Integrate with existing monitoring systems

3. **API Access**
   - Build REST API for accessing historical data
   - Mobile app integration

4. **Machine Learning**
   - Anomaly detection for sensor readings
   - Predictive maintenance based on trends
