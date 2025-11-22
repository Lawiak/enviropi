#\!/usr/bin/env python3

"""
Basement Environment Monitor
Displays BME280 temperature and humidity readings on ST7735 LCD
with CPU temperature compensation
"""

import logging
import os
import sys
import time
import traceback
from datetime import datetime

import st7735
from bme280 import BME280
from PIL import Image, ImageDraw, ImageFont
from smbus2 import SMBus

# Configure logging
logging.basicConfig(
    format="%(asctime)s.%(msecs)03d %(levelname)-8s %(message)s",
    level=logging.INFO,
    datefmt="%Y-%m-%d %H:%M:%S"
)

# Font path
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# Initialize hardware components
bus = None
bme280 = None
disp = None

def get_font(size):
    """Get font object, fallback to default if file not found"""
    try:
        if os.path.exists(FONT_PATH):
            return ImageFont.truetype(FONT_PATH, size)
        else:
            logging.warning(f"Font file not found at {FONT_PATH}, using default font")
            return ImageFont.load_default()
    except Exception as e:
        logging.warning(f"Failed to load custom font: {e}, using default font")
        return ImageFont.load_default()

def initialize_hardware():
    """Initialize BME280 sensor and ST7735 display"""
    global bus, bme280, disp
    
    try:
        # Initialize I2C bus and BME280 sensor
        bus = SMBus(1)
        bme280 = BME280(i2c_dev=bus)
        logging.info("BME280 sensor initialized successfully")
        
        # Initialize ST7735 LCD display
        disp = st7735.ST7735(
            port=0,
            cs=1,
            dc="GPIO9",
            backlight="GPIO12",
            rotation=270,
            spi_speed_hz=10000000
        )
        disp.begin()
        logging.info("ST7735 LCD display initialized successfully")
        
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

def read_sensor_data(cpu_temps, factor=2.25, offset=0.0):
    """Read temperature and humidity with CPU compensation and calibration offset"""
    try:
        # Get current CPU temperature and update rolling average
        cpu_temp = get_cpu_temperature()
        cpu_temps = cpu_temps[1:] + [cpu_temp]
        avg_cpu_temp = sum(cpu_temps) / float(len(cpu_temps))

        # Read raw temperature and humidity
        raw_temp = bme280.get_temperature()
        humidity = bme280.get_humidity()

        # Apply CPU temperature compensation
        compensated_temp = raw_temp - ((avg_cpu_temp - raw_temp) / factor)

        # Apply calibration offset
        calibrated_temp = compensated_temp + offset

        return {
            'temperature': calibrated_temp,
            'humidity': humidity,
            'raw_temp': raw_temp,
            'cpu_temp': cpu_temp,
            'avg_cpu_temp': avg_cpu_temp
        }, cpu_temps
        
    except Exception as e:
        logging.error(f"Sensor reading failed: {e}")
        return None, cpu_temps

def create_display_image(temp, humidity, width=160, height=80):
    """Create image for LCD display"""
    try:
        # Create new image
        img = Image.new("RGB", (width, height), color=(0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # Define colors
        bg_color = (0, 50, 100)  # Dark blue background
        text_color = (255, 255, 255)  # White text
        accent_color = (0, 200, 255)  # Light blue accent
        
        # Fill background
        draw.rectangle((0, 0, width, height), bg_color)
        
        # Get fonts
        title_font = get_font(12)
        value_font = get_font(20)
        unit_font = get_font(14)
        time_font = get_font(10)
        
        # Current time
        current_time = datetime.now().strftime("%H:%M:%S")
        try:
            time_bbox = time_font.getbbox(current_time)
            time_width = time_bbox[2] - time_bbox[0]
        except:
            time_width = len(current_time) * 6  # Fallback width estimation
        draw.text((width - time_width - 2, 2), current_time, font=time_font, fill=accent_color)
        
        # Title
        title = "Basement Monitor"
        try:
            title_bbox = title_font.getbbox(title)
            title_width = title_bbox[2] - title_bbox[0]
        except:
            title_width = len(title) * 7  # Fallback width estimation
        draw.text((2, 2), title, font=title_font, fill=accent_color)
        
        # Temperature section
        temp_y = 25
        temp_label = "TEMP:"
        temp_value = f"{temp:.1f}"
        temp_unit = "°C"
        
        draw.text((5, temp_y), temp_label, font=title_font, fill=text_color)
        
        # Temperature value
        try:
            temp_bbox = value_font.getbbox(temp_value)
            temp_value_width = temp_bbox[2] - temp_bbox[0]
        except:
            temp_value_width = len(temp_value) * 12  # Fallback width estimation
        draw.text((45, temp_y - 3), temp_value, font=value_font, fill=accent_color)
        
        # Temperature unit
        draw.text((45 + temp_value_width + 2, temp_y), temp_unit, font=unit_font, fill=text_color)
        
        # Humidity section
        humidity_y = 50
        humidity_label = "HUMIDITY:"
        humidity_value = f"{humidity:.1f}"
        humidity_unit = "%"
        
        draw.text((5, humidity_y), humidity_label, font=title_font, fill=text_color)
        
        # Humidity value
        try:
            humidity_bbox = value_font.getbbox(humidity_value)
            humidity_value_width = humidity_bbox[2] - humidity_bbox[0]
        except:
            humidity_value_width = len(humidity_value) * 12  # Fallback width estimation
        draw.text((70, humidity_y - 3), humidity_value, font=value_font, fill=accent_color)
        
        # Humidity unit
        draw.text((70 + humidity_value_width + 2, humidity_y), humidity_unit, font=unit_font, fill=text_color)
        
        return img
        
    except Exception as e:
        logging.error(f"Failed to create display image: {e}")
        return None

def update_display(img):
    """Update the LCD display with new image"""
    try:
        if disp and img:
            disp.display(img)
            return True
    except Exception as e:
        logging.error(f"Display update failed: {e}")
    return False

def show_error_message(error_msg):
    """Display error message on LCD"""
    try:
        if not disp:
            return
            
        img = Image.new("RGB", (160, 80), color=(100, 0, 0))  # Red background
        draw = ImageDraw.Draw(img)
        
        font = get_font(12)
        
        # Split error message into lines
        lines = []
        words = error_msg.split()
        current_line = ""
        
        for word in words:
            test_line = current_line + (" " if current_line else "") + word
            try:
                bbox = font.getbbox(test_line)
                line_width = bbox[2] - bbox[0]
            except:
                line_width = len(test_line) * 7  # Fallback width estimation
                
            if line_width <= 150:  # Leave some margin
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        
        if current_line:
            lines.append(current_line)
        
        # Draw lines
        y_start = 10
        line_height = 15
        for i, line in enumerate(lines[:4]):  # Max 4 lines
            draw.text((5, y_start + i * line_height), line, font=font, fill=(255, 255, 255))
        
        disp.display(img)
        
    except Exception as e:
        logging.error(f"Failed to show error message: {e}")

def main():
    """Main monitoring loop"""
    logging.info("Starting Basement Environment Monitor")
    
    # Initialize hardware
    if not initialize_hardware():
        logging.error("Hardware initialization failed. Exiting.")
        sys.exit(1)
    
    # Show startup message
    try:
        startup_img = Image.new("RGB", (160, 80), color=(0, 100, 0))  # Green background
        draw = ImageDraw.Draw(startup_img)
        font = get_font(14)
        
        message = "Starting..."
        try:
            bbox = font.getbbox(message)
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
        except:
            width = len(message) * 8
            height = 14
            
        x = (160 - width) // 2
        y = (80 - height) // 2
        
        draw.text((x, y), message, font=font, fill=(255, 255, 255))
        disp.display(startup_img)
        time.sleep(2)
        
    except Exception as e:
        logging.error(f"Startup display failed: {e}")
    
    # Initialize CPU temperature history for averaging
    cpu_temps = [get_cpu_temperature()] * 5
    
    # Temperature compensation factor (adjustable for calibration)
    compensation_factor = 2.25

    # Temperature offset calibration (sensor reads 2°C higher than actual)
    temperature_offset = -2.0

    logging.info("Monitoring loop started. Press Ctrl+C to exit.")
    
    try:
        while True:
            # Read sensor data
            sensor_data, cpu_temps = read_sensor_data(cpu_temps, compensation_factor, temperature_offset)
            
            if sensor_data:
                # Log readings
                logging.info(
                    f"Temp: {sensor_data['temperature']:.1f}°C "
                    f"(raw: {sensor_data['raw_temp']:.1f}°C), "
                    f"Humidity: {sensor_data['humidity']:.1f}%, "
                    f"CPU: {sensor_data['cpu_temp']:.1f}°C"
                )
                
                # Create and display image
                img = create_display_image(
                    sensor_data['temperature'], 
                    sensor_data['humidity']
                )
                
                if img:
                    update_display(img)
                else:
                    show_error_message("Display Error")
            else:
                show_error_message("Sensor Error")
                logging.warning("Sensor reading failed, retrying...")
            
            # Wait before next reading
            time.sleep(2.5)  # Update every 2.5 seconds
            
    except KeyboardInterrupt:
        logging.info("Monitoring stopped by user")
        
    except Exception as e:
        error_msg = f"Unexpected error: {e}"
        logging.error(error_msg)
        logging.error(traceback.format_exc())
        show_error_message("System Error")
        
    finally:
        # Clean shutdown
        try:
            if disp:
                # Show shutdown message
                shutdown_img = Image.new("RGB", (160, 80), color=(50, 50, 50))
                draw = ImageDraw.Draw(shutdown_img)
                font = get_font(14)
                
                message = "Shutting down..."
                try:
                    bbox = font.getbbox(message)
                    width = bbox[2] - bbox[0]
                    height = bbox[3] - bbox[1]
                except:
                    width = len(message) * 8
                    height = 14
                    
                x = (160 - width) // 2
                y = (80 - height) // 2
                
                draw.text((x, y), message, font=font, fill=(255, 255, 255))
                disp.display(shutdown_img)
                time.sleep(1)
                
                # Turn off backlight
                disp.set_backlight(0)
                logging.info("Display backlight turned off")
                
        except Exception as e:
            logging.error(f"Cleanup error: {e}")

if __name__ == "__main__":
    main()
