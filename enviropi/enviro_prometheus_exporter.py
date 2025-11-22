#!/usr/bin/env python3

"""
Enviro+ Prometheus Metrics Exporter
Exposes BME280 sensor data as Prometheus metrics on port 8080
"""

import logging
import sys
import time
import threading
from wsgiref.simple_server import make_server, WSGIServer
from socketserver import ThreadingMixIn

from bme280 import BME280
from prometheus_client import start_http_server, Gauge, generate_latest, CONTENT_TYPE_LATEST
from smbus2 import SMBus

# Configure logging
logging.basicConfig(
    format="%(asctime)s.%(msecs)03d %(levelname)-8s %(message)s",
    level=logging.INFO,
    datefmt="%Y-%m-%d %H:%M:%S"
)

# Prometheus metrics
basement_temperature_gauge = Gauge(
    'basement_temperature_celsius',
    'Basement temperature in Celsius (compensated)',
    ['location', 'sensor']
)

basement_temperature_raw_gauge = Gauge(
    'basement_temperature_raw_celsius',
    'Basement raw temperature in Celsius (uncompensated)',
    ['location', 'sensor']
)

basement_humidity_gauge = Gauge(
    'basement_humidity_percent',
    'Basement humidity percentage',
    ['location', 'sensor']
)

basement_cpu_temperature_gauge = Gauge(
    'basement_cpu_temperature_celsius',
    'Basement Pi CPU temperature in Celsius',
    ['location']
)

# Hardware components
bus = None
bme280 = None

# CPU temperature history for averaging
cpu_temps = []
COMPENSATION_FACTOR = 2.25

# Temperature offset calibration (sensor reads 2°C higher than actual)
TEMPERATURE_OFFSET = -2.0

class ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    """Threading WSGI server"""
    daemon_threads = True

def initialize_hardware():
    """Initialize BME280 sensor"""
    global bus, bme280, cpu_temps
    
    try:
        # Initialize I2C bus and BME280 sensor
        bus = SMBus(1)
        bme280 = BME280(i2c_dev=bus)
        logging.info("BME280 sensor initialized successfully")
        
        # Initialize CPU temperature history (start empty, build up over time)
        cpu_temps = []
        
        return True
        
    except Exception as e:
        logging.error(f"Hardware initialization failed: {e}")
        return False

def get_cpu_temperature():
    """Get CPU temperature for compensation"""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            temp = f.read()
            temp = int(temp) / 1000.0
        return temp
    except Exception as e:
        logging.error(f"Failed to read CPU temperature: {e}")
        return 0.0

def read_sensor_data():
    """Read temperature and humidity with CPU compensation and calibration offset"""
    global cpu_temps

    try:
        # Get current CPU temperature
        cpu_temp = get_cpu_temperature()

        # Update rolling average - ensure we always have valid data
        if len(cpu_temps) >= 5:
            cpu_temps = cpu_temps[1:] + [cpu_temp]
        else:
            cpu_temps.append(cpu_temp)

        # Calculate average CPU temperature - ensure we have data
        if len(cpu_temps) == 0:
            avg_cpu_temp = cpu_temp
        else:
            avg_cpu_temp = sum(cpu_temps) / float(len(cpu_temps))

        # Read raw temperature and humidity
        raw_temp = bme280.get_temperature()
        humidity = bme280.get_humidity()

        # Apply CPU temperature compensation
        compensated_temp = raw_temp - ((avg_cpu_temp - raw_temp) / COMPENSATION_FACTOR)

        # Apply calibration offset
        calibrated_temp = compensated_temp + TEMPERATURE_OFFSET

        return {
            'temperature': calibrated_temp,
            'humidity': humidity,
            'raw_temp': raw_temp,
            'cpu_temp': cpu_temp,
            'avg_cpu_temp': avg_cpu_temp
        }
        
    except Exception as e:
        logging.error(f"Sensor reading failed: {e}")
        return None

def update_metrics():
    """Update Prometheus metrics with current sensor readings"""
    sensor_data = read_sensor_data()
    
    if sensor_data:
        # Update Prometheus gauges
        basement_temperature_gauge.labels(location='basement', sensor='bme280').set(sensor_data['temperature'])
        basement_temperature_raw_gauge.labels(location='basement', sensor='bme280').set(sensor_data['raw_temp'])
        basement_humidity_gauge.labels(location='basement', sensor='bme280').set(sensor_data['humidity'])
        basement_cpu_temperature_gauge.labels(location='basement').set(sensor_data['cpu_temp'])
        
        # Log readings
        logging.info(
            f"Metrics updated - Temp: {sensor_data['temperature']:.1f}°C "
            f"(raw: {sensor_data['raw_temp']:.1f}°C), "
            f"Humidity: {sensor_data['humidity']:.1f}%, "
            f"CPU: {sensor_data['cpu_temp']:.1f}°C"
        )
        return True
    else:
        logging.warning("Failed to read sensor data")
        return False

def metrics_collector():
    """Background thread to collect metrics"""
    logging.info("Metrics collection thread started")
    
    while True:
        try:
            update_metrics()
        except Exception as e:
            logging.error(f"Error updating metrics: {e}")
        
        time.sleep(10)  # Update every 10 seconds

def metrics_app(environ, start_response):
    """WSGI application for /metrics endpoint"""
    if environ['PATH_INFO'] == '/metrics':
        output = generate_latest()
        status = '200 OK'
        headers = [('Content-Type', CONTENT_TYPE_LATEST)]
        start_response(status, headers)
        return [output]
    elif environ['PATH_INFO'] == '/':
        # Simple health check endpoint
        status = '200 OK'
        headers = [('Content-Type', 'text/plain')]
        start_response(status, headers)
        return [b'Enviro+ Prometheus Exporter is running. Visit /metrics for metrics.']
    else:
        status = '404 Not Found'
        headers = [('Content-Type', 'text/plain')]
        start_response(status, headers)
        return [b'Not Found']

def main():
    """Main application"""
    logging.info("Starting Enviro+ Prometheus Metrics Exporter")
    
    # Initialize hardware
    if not initialize_hardware():
        logging.error("Hardware initialization failed. Exiting.")
        sys.exit(1)
    
    # Start metrics collection thread
    collector_thread = threading.Thread(target=metrics_collector, daemon=True)
    collector_thread.start()
    
    # Start HTTP server
    port = 8080
    try:
        # Create WSGI server
        httpd = make_server('', port, metrics_app, server_class=ThreadingWSGIServer)
        logging.info(f"Metrics server started on port {port}")
        logging.info("Endpoints:")
        logging.info("  / - Health check")
        logging.info("  /metrics - Prometheus metrics")
        
        # Initial metrics update
        update_metrics()
        
        # Serve forever
        httpd.serve_forever()
        
    except KeyboardInterrupt:
        logging.info("Exporter stopped by user")
    except Exception as e:
        logging.error(f"Server error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()