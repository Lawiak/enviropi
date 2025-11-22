# Enviropi - Basement Environmental Monitoring System

A Raspberry Pi-based environmental monitoring system that measures temperature and humidity in your basement and displays the data on an LCD screen, while simultaneously exporting metrics to Prometheus for visualization in Grafana.

## System Architecture

The system consists of two main components:

### 1. Enviropi (Sensor Pi - Raspberry Pi Zero)
- **Hostname**: `<ENVIROPI_HOSTNAME>` (e.g., `enviropi.local`)
- **User**: `<USERNAME>` (the non-root user running the services)
- **Hardware**: Raspberry Pi Zero with Enviropi Board (BME280 sensor + ST7735 LCD)
- **Functions**:
  - Reads temperature and humidity from BME280 sensor
  - Applies CPU temperature compensation to improve accuracy
  - Displays readings on ST7735 LCD screen in real-time
  - Exports metrics to Prometheus on port 8080
  - Runs two systemd services for continuous monitoring

### 2. Data Storage Pi (Raspberry Pi)
- **Hostname**: `<STORAGE_HOSTNAME>` (e.g., `storage.local`)
- **User**: `pi` (default Raspberry Pi user)
- **Services** (Docker-based):
  - Prometheus: Time-series database for storing metrics
  - Grafana: Visualization and dashboard platform
  - Node Exporter: System metrics for the storage Pi itself
  - Pi Exporter: Additional Pi-specific metrics
  - Other monitoring services (TeslaMate, PiHole, etc.)

## Hardware Components

### Enviropi Pi
- Raspberry Pi Zero
- Enviropi Board containing:
  - BME280: Temperature and humidity sensor
  - ST7735: 160x80 LCD display
  - I2C interface for sensor communication
  - SPI interface for display communication

## Software Architecture

### Temperature Compensation

The system uses a multi-stage temperature reading process:

1. **Raw Temperature**: Direct reading from BME280 sensor
2. **CPU Compensation**: The BME280 sensor is affected by heat from the Pi's CPU. The system maintains a rolling average of CPU temperature and subtracts its influence using the formula:
   ```
   compensated_temp = raw_temp - ((avg_cpu_temp - raw_temp) / COMPENSATION_FACTOR)
   ```
   Where `COMPENSATION_FACTOR = 2.25` (empirically determined)

3. **Calibration Offset**: An additional offset is applied to correct for systematic sensor bias:
   ```
   calibrated_temp = compensated_temp + TEMPERATURE_OFFSET
   ```
   Where `TEMPERATURE_OFFSET = -2.0°C` (sensor reads 2°C higher than actual)

### Key Scripts

#### `basement_monitor.py`
- **Location**: `/home/<USERNAME>/basement_monitor.py`
- **Service**: `basement-monitor.service`
- **Port**: None (local display only)
- **Functionality**:
  - Reads sensor data every 2.5 seconds
  - Displays temperature and humidity on LCD
  - Shows current time on display
  - Handles hardware initialization and error messages
  - Applies temperature compensation and calibration

#### `enviro_prometheus_exporter.py`
- **Location**: `/home/<USERNAME>/enviro_prometheus_exporter.py`
- **Service**: `enviro-prometheus-exporter.service`
- **Port**: 8080
- **Functionality**:
  - Collects sensor readings every 10 seconds
  - Exposes metrics in Prometheus format
  - Exports the following metrics:
    - `basement_temperature_celsius`: Calibrated temperature
    - `basement_temperature_raw_celsius`: Raw sensor reading
    - `basement_humidity_percent`: Humidity percentage
    - `basement_cpu_temperature_celsius`: CPU temperature
  - Provides HTTP endpoints:
    - `/`: Health check
    - `/metrics`: Prometheus metrics

### Prometheus Configuration

**Location on pitop**: `./pistats/prometheus/prometheus.yml`

Scrape configuration:
- **Job**: `enviro-plus`
- **Target**: `<ENVIROPI_IP>:8080` (Enviropi Pi)
- **Scrape Interval**: 30 seconds
- **Metrics Path**: `/metrics`

### Grafana Dashboards

**Location on pitop**: `./pistats/grafana/provisioning/`

Includes:
- Datasource configuration pointing to Prometheus
- Pre-configured dashboard for Raspberry Pi monitoring
- Support for the basement environmental metrics

## Installation & Setup

See [SETUP.md](docs/SETUP.md) for detailed installation instructions.

### Quick Start

On Enviropi Pi:
```bash
# The services should already be running
systemctl status basement-monitor.service
systemctl status enviro-prometheus-exporter.service

# View logs
journalctl -u basement-monitor.service -f
journalctl -u enviro-prometheus-exporter.service -f
```

On pitop:
```bash
cd ~/pistats
docker-compose ps
docker-compose logs -f
```

## Accessing the Dashboard

- **Grafana UI**: http://<STORAGE_HOSTNAME>:3001
- **Prometheus UI**: http://<STORAGE_HOSTNAME>:9090
- **Prometheus Metrics**: http://<ENVIROPI_HOSTNAME>:8080/metrics

## Calibration Notes

The temperature sensor on the Enviropi board reads approximately 2°C higher than the actual room temperature. This is due to:
1. Heat from the Raspberry Pi CPU affecting the sensor
2. Sensor mounting proximity to the processor

The system compensates for this using:
- **CPU Temperature Compensation**: Dynamically adjusts based on CPU temperature
- **Calibration Offset**: Fixed -2.0°C offset to correct systematic bias

To adjust the calibration, modify `TEMPERATURE_OFFSET` in both:
- `basement_monitor.py` (line 293)
- `enviro_prometheus_exporter.py` (line 60)

## Files Structure

```
enviropi/
├── basement_monitor.py              # Main display/monitoring script
├── basement-monitor.service         # Systemd service for display script
├── enviro_prometheus_exporter.py    # Prometheus metrics exporter
├── enviro-prometheus-exporter.service # Systemd service for exporter
└── fonts/                           # Font files for LCD display

pitop-server/
├── docker-compose.yml               # Docker Compose configuration
├── prometheus/
│   ├── prometheus.yml               # Prometheus configuration
│   └── prometheus.yml.backup.*      # Backup configurations
└── grafana/
    └── provisioning/
        ├── datasources/             # Datasource configurations
        └── dashboards/              # Dashboard definitions
            ├── dashboard.yml
            └── raspberry-pi-dashboard.json

docs/
├── SETUP.md                         # Detailed setup instructions
├── ARCHITECTURE.md                  # Architecture documentation
└── TROUBLESHOOTING.md              # Troubleshooting guide
```

## Dependencies

### Enviropi Pi
- Python 3
- Libraries (managed in virtual environment):
  - `bme280`: BME280 sensor library
  - `st7735`: ST7735 LCD display driver
  - `smbus2`: I2C communication
  - `PIL/Pillow`: Image manipulation for display
  - `prometheus_client`: Prometheus metrics client

### Pitop Pi
- Docker
- Docker Compose
- Official images for:
  - Prometheus
  - Grafana
  - Node Exporter

## Monitoring & Maintenance

### Logs
- **Display monitor logs**: `journalctl -u basement-monitor.service`
- **Prometheus exporter logs**: `journalctl -u enviro-prometheus-exporter.service`
- **Prometheus logs**: `docker-compose logs pistats-prometheus`
- **Grafana logs**: `docker-compose logs pistats-grafana`

### Troubleshooting

If temperatures seem off:
1. Check raw temperature vs compensated in Prometheus metrics
2. Verify CPU temperature compensation is working
3. Ensure calibration offset is correctly set to -2.0°C
4. Check for sensor malfunction via: `i2cdetect -y 1`

If display is not updating:
1. SSH into enviropi and check LCD initialization
2. Verify SPI is enabled: `raspi-config`
3. Check service status: `systemctl status basement-monitor.service`

If Prometheus is not receiving data:
1. Verify network connectivity: `ping enviropi.speedport.ip`
2. Check exporter is running: `curl http://enviropi.speedport.ip:8080/metrics`
3. Check Prometheus configuration for correct target IP

## Performance Characteristics

- **Display Update Interval**: 2.5 seconds (basement_monitor.py)
- **Metrics Collection**: 10 seconds (exporter thread)
- **Prometheus Scrape Interval**: 30 seconds
- **Data Retention**: 30 days in Prometheus

## Future Improvements

- Add humidity offset calibration
- Store calibration parameters in config file
- Add web interface to display readings
- Implement alert thresholds for temperature/humidity
- Add additional sensor support
- Implement data backup strategy

## Backup & Recovery

To replicate this setup on a new Pi:
1. Follow instructions in [SETUP.md](docs/SETUP.md)
2. Use install scripts in [scripts/](scripts/)
3. Copy configuration files from this repository
4. Adjust IP addresses and network settings as needed

## Author

Created for monitoring basement conditions in a residential environment.

## License

Personal use project.
