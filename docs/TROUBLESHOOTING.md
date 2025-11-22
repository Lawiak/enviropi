# Troubleshooting Guide

## Common Issues and Solutions

### Display Issues

#### Display Not Showing Temperature/Humidity

**Symptoms:**
- LCD screen is black or showing error message
- Display not updating

**Solutions:**

1. **Check if service is running:**
   ```bash
   systemctl status basement-monitor.service
   ```

2. **View error logs:**
   ```bash
   journalctl -u basement-monitor.service -n 50 -p err
   ```

3. **Test SPI connectivity:**
   ```bash
   ls -la /dev/spidev*
   ```
   Should show `/dev/spidev0.0` and `/dev/spidev0.1`

4. **Verify I2C devices:**
   ```bash
   i2cdetect -y 1
   ```
   Should show `77` (BME280 at address 0x77)

5. **Test display manually:**
   ```bash
   cd ~/enviropi-repo/enviropi
   source ../enviroplus-python/enviroplus_venv/bin/activate
   python3 -c "import st7735; print('ST7735 module loaded')"
   ```

6. **Check system logs:**
   ```bash
   dmesg | grep -i "spi\|i2c"
   ```

#### Display Showing "Starting..." for Too Long

**Solutions:**
1. Check if both services are running (might conflict if both try to use display)
2. Restart the display service:
   ```bash
   sudo systemctl restart basement-monitor.service
   ```

#### Garbled Text on Display

**Solutions:**
1. Check font file exists: `ls /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`
2. Verify display rotation is 270 degrees in code
3. Check display is properly seated on Pi Zero

### Sensor Reading Issues

#### Temperature Reads Way Too High or Low

**Symptoms:**
- Temperature shows 30°C when actual is 20°C
- Temperature fluctuates wildly
- Raw temperature is very different from compensated

**Solutions:**

1. **Verify sensor detection:**
   ```bash
   i2cdetect -y 1
   # Look for 77 (hexadecimal for 119 decimal = BME280 address)
   ```

2. **Check CPU compensation is working:**
   - Look at logs: `journalctl -u enviro-prometheus-exporter.service -n 20`
   - Should show raw_temp and CPU temperature values

3. **Recalibrate offset:**
   ```bash
   # Measure actual room temperature with thermometer
   # Compare with displayed value
   # Calculate difference

   # Example: If actual is 20°C and displayed is 22°C
   # Offset should be -2.0 (already set)
   # If displayed is 23°C, change to -3.0
   ```

4. **Update calibration:**
   ```bash
   # Edit both files and change TEMPERATURE_OFFSET
   nano ~/basement_monitor.py       # Around line 293
   nano ~/enviro_prometheus_exporter.py  # Around line 60

   # Restart services
   sudo systemctl restart basement-monitor.service
   sudo systemctl restart enviro-prometheus-exporter.service
   ```

5. **Check if sensor is too close to CPU:**
   - Physical separation may improve readings
   - Consider adding thermal insulation

#### Prometheus Metrics Not Updating

**Symptoms:**
- Metrics endpoint returns empty
- Prometheus shows no data points

**Solutions:**

1. **Check if exporter service is running:**
   ```bash
   systemctl status enviro-prometheus-exporter.service
   ```

2. **Test metrics endpoint:**
   ```bash
   curl http://localhost:8080/metrics
   curl http://localhost:8080/
   ```

3. **Check if port is accessible:**
   ```bash
   netstat -tlnp | grep 8080
   sudo lsof -i :8080
   ```

4. **View exporter logs:**
   ```bash
   journalctl -u enviro-prometheus-exporter.service -f
   ```

5. **Verify BME280 sensor:**
   ```python
   # Quick test script
   from bme280 import BME280
   from smbus2 import SMBus
   bus = SMBus(1)
   bme = BME280(i2c_dev=bus)
   print(f"Temp: {bme.get_temperature()}°C")
   print(f"Humidity: {bme.get_humidity()}%")
   print(f"Pressure: {bme.get_pressure()} hPa")
   ```

### Network & Prometheus Issues

#### Prometheus Can't Connect to Enviropi Metrics

**Symptoms:**
- Prometheus shows "DOWN" for enviro-plus job
- No data in Grafana

**Solutions:**

1. **Verify network connectivity:**
   ```bash
   # From storage Pi
   ping <enviropi-ip>
   curl http://<enviropi-ip>:8080/metrics
   ```

2. **Check Prometheus configuration:**
   ```bash
   # Verify IP address in prometheus.yml
   cat ~/pistats/prometheus/prometheus.yml
   ```

3. **Check Prometheus logs:**
   ```bash
   docker-compose logs -f pistats-prometheus
   ```

4. **Verify target is correct:**
   ```bash
   # In Prometheus UI
   http://<storage-pi>:9090/targets
   # Should show enviro-plus with status "UP"
   ```

5. **Firewall issues:**
   ```bash
   # Check if port 8080 is open on Enviropi
   sudo ufw status
   # May need: sudo ufw allow 8080
   ```

6. **Update Prometheus configuration:**
   ```bash
   # If IP changed, update:
   nano ~/pistats/prometheus/prometheus.yml
   # Change target in 'enviro-plus' job

   # Restart Prometheus
   docker-compose restart pistats-prometheus
   ```

#### Grafana Dashboard Shows No Data

**Symptoms:**
- Dashboard is empty
- "No data" message in panels

**Solutions:**

1. **Verify Prometheus datasource:**
   - Open Grafana: http://storage-pi:3001
   - Settings > Datasources
   - Click Prometheus datasource
   - Click "Test"
   - Should see green checkmark

2. **Check Prometheus has data:**
   ```bash
   # Visit: http://storage-pi:9090/graph
   # Try querying: basement_temperature_celsius
   ```

3. **Verify dashboard is using correct datasource:**
   - Edit dashboard panel
   - Check "Data source" is set to Prometheus
   - Check query is correct: `basement_temperature_celsius`

4. **Check time range:**
   - Ensure time range is broad enough (last 30 days is default)
   - If just installed, select "Last 1 hour"

5. **Restart Grafana:**
   ```bash
   docker-compose restart pistats-grafana
   ```

### Hardware Issues

#### I2C Not Detected

**Symptoms:**
- `i2cdetect` shows no devices
- `Permission denied` when running i2cdetect

**Solutions:**

1. **Check if I2C is enabled:**
   ```bash
   grep "dtparam=i2c_arm=on" /boot/firmware/config.txt
   # If not found, I2C is not enabled
   ```

2. **Enable I2C:**
   ```bash
   sudo raspi-config
   # Interface Options > I2C > Yes
   # Reboot required
   ```

3. **Check user permissions:**
   ```bash
   groups $USER
   # Should include 'i2c'

   # If not, add user to group:
   sudo usermod -a -G i2c $USER
   # Log out and back in
   ```

4. **Install i2c-tools:**
   ```bash
   sudo apt install -y i2c-tools
   ```

#### SPI Not Working

**Symptoms:**
- Display doesn't show anything
- SPI device files don't exist

**Solutions:**

1. **Check if SPI is enabled:**
   ```bash
   grep "dtparam=spi=on" /boot/firmware/config.txt
   ```

2. **Enable SPI:**
   ```bash
   sudo raspi-config
   # Interface Options > SPI > Yes
   # Reboot required
   ```

3. **Check device files:**
   ```bash
   ls -la /dev/spidev*
   # Should show /dev/spidev0.0 and /dev/spidev0.1
   ```

4. **Check user permissions:**
   ```bash
   groups $USER
   # Should include 'spi'
   ```

### Service Issues

#### Service Fails to Start

**Symptoms:**
- `systemctl status` shows failed
- Service auto-restarts repeatedly

**Solutions:**

1. **Check error logs:**
   ```bash
   journalctl -u basement-monitor.service -n 20
   ```

2. **Common errors:**

   **ImportError: No module named 'bme280'**
   - Virtual environment not activated in service file
   - Verify path in service file matches actual location:
     ```bash
     which python3
     # Example: /home/<USERNAME>/enviroplus-python/enviroplus_venv/bin/python3
     ```

   **Permission denied**
   - User doesn't have GPIO/I2C permissions
   - Add to groups: `sudo usermod -aG gpio,i2c,spi $USER`

   **Address already in use**
   - Another process using the port
   - Find and kill: `sudo lsof -i :8080`

3. **Test service manually:**
   ```bash
   # Activate venv and run script directly
   source ~/enviroplus-python/enviroplus_venv/bin/activate
   python3 ~/basement_monitor.py
   ```

### Docker Issues (Storage Pi)

#### Docker Compose Can't Start Containers

**Symptoms:**
- `docker-compose up` fails
- Containers don't start

**Solutions:**

1. **Check Docker is running:**
   ```bash
   docker ps
   docker info
   ```

2. **Check disk space:**
   ```bash
   df -h
   # Need at least 1GB free for Prometheus data
   ```

3. **Check user permissions:**
   ```bash
   groups $USER
   # Should include 'docker'

   # If not:
   sudo usermod -aG docker $USER
   # Log out and back in
   ```

4. **View detailed error:**
   ```bash
   docker-compose up
   # Don't use -d to see errors
   ```

#### Prometheus Can't Scrape Metrics (Docker Issue)

**Symptoms:**
- Targets show "DOWN"
- Connection refused

**Solutions:**

1. **Check if using host network:**
   ```bash
   # Prometheus in bridge network can't reach host IP
   # Solution 1: Use actual IP address (not localhost)
   # Solution 2: Add to docker-compose:
   # network_mode: "host"
   ```

2. **Test network from Prometheus container:**
   ```bash
   docker-compose exec pistats-prometheus \
     curl http://<enviropi-ip>:8080/metrics
   ```

3. **Check Prometheus DNS:**
   ```bash
   docker-compose exec pistats-prometheus nslookup prometheus
   ```

### Performance Issues

#### High CPU Usage on Enviropi

**Symptoms:**
- Pi Zero gets hot
- Display updates are slow

**Solutions:**

1. **Check running processes:**
   ```bash
   top
   ```

2. **Reduce update frequency:**
   ```bash
   # In basement_monitor.py, increase sleep time:
   time.sleep(5)  # was 2.5

   # In enviro_prometheus_exporter.py, increase sleep time:
   time.sleep(20)  # was 10
   ```

3. **Reduce logging:**
   Change `logging.INFO` to `logging.WARNING` in scripts

#### High Memory Usage

**Symptoms:**
- Free memory very low
- Services get killed

**Solutions:**

1. **Check memory:**
   ```bash
   free -m
   ```

2. **Reduce Prometheus data retention:**
   Edit `docker-compose.yml`:
   ```yaml
   - '--storage.tsdb.retention.time=7d'  # was 30d
   ```

3. **Reduce CPU temperature history buffer:**
   In Python scripts, reduce CPU temps list size:
   ```python
   cpu_temps = [get_cpu_temperature()] * 3  # was 5
   ```

### Logs and Debugging

#### General Debugging Steps

```bash
# 1. Check service status
systemctl status basement-monitor.service
systemctl status enviro-prometheus-exporter.service

# 2. View recent logs
journalctl -u basement-monitor.service -n 100
journalctl -u enviro-prometheus-exporter.service -n 100

# 3. Follow logs in real-time
journalctl -u basement-monitor.service -f

# 4. Filter logs by priority
journalctl -u basement-monitor.service -p err  # Only errors

# 5. Check hardware
i2cdetect -y 1
gpio readall  # If gpio package installed
```

#### Enable Debug Logging

Modify Python scripts to add more logging:
```python
# Change log level from INFO to DEBUG
logging.basicConfig(
    level=logging.DEBUG,  # was INFO
    ...
)
```

## Getting Help

If you've tried the above solutions:

1. **Collect information:**
   ```bash
   # Hardware info
   cat /proc/cpuinfo

   # System info
   uname -a

   # Service logs
   journalctl -u basement-monitor.service -n 200 > logs.txt

   # Hardware test
   i2cdetect -y 1 > i2c-test.txt
   ```

2. **Check configuration:**
   ```bash
   # Verify your setup matches SETUP.md
   # Check all IP addresses are correct
   # Verify all files are in correct locations
   ```

3. **Try fresh installation:**
   - If all else fails, reflash SD card
   - Follow SETUP.md step by step
   - Note any deviations from the guide

## Known Limitations

1. **Enviropi Pi Zero:**
   - Limited CPU - high update frequency may cause slowdown
   - Limited RAM - can't run heavy processes simultaneously
   - WiFi can be unstable if router is far away

2. **Temperature Sensor:**
   - Affected by CPU heat (compensated)
   - Systematic bias (~2°C high)
   - Not intended for precise scientific measurements

3. **Display:**
   - No touch capability
   - Read-only display of local metrics
   - Limited to 160x80 pixels

## Performance Optimization

### For Enviropi Pi Zero

```bash
# Reduce UI refresh (trade responsiveness for CPU)
# In basement_monitor.py:
time.sleep(5)  # Instead of 2.5

# Reduce metrics collection frequency
# In enviro_prometheus_exporter.py:
time.sleep(30)  # Instead of 10

# Disable unnecessary logging
# Change logging.INFO to logging.WARNING
```

### For Storage Pi

```bash
# Reduce Prometheus retention if disk space is limited
docker-compose down
# Edit prometheus.yml, reduce retention.time
docker-compose up -d

# Limit Grafana memory usage
# Add memory limits in docker-compose.yml
services:
  grafana:
    mem_limit: 256m
```

## Additional Resources

- [Raspberry Pi GPIO Documentation](https://www.raspberrypi.org/documentation/hardware/raspberrypi/gpio/)
- [BME280 Datasheet](https://www.bosch-sensortec.com/products/environmental-sensors/humidity-sensors-bme280/)
- [ST7735 Display Datasheet](https://www.displayfuture.com/Display/active/16/1)
- [Prometheus Troubleshooting](https://prometheus.io/docs/introduction/faq/)
- [Grafana Support](https://grafana.com/docs/)
