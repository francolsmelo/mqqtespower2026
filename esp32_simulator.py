import numpy as np
import threading
import time
from datetime import datetime
import logging
from power_quality import PowerQualityAnalyzer
from mqtt_simulator import MQTTSimulator, ESP32MQTTClient

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ESP32PowerQualitySimulator:
    """
    Simulates the complete ESP32 power quality monitoring system
    Replicates the C++ functionality using Python equivalents
    """
    
    def __init__(self, device_id="ESP32_PowerQuality_001"):
        self.device_id = device_id
        self.running = False
        self.simulation_thread = None
        
        # Initialize components
        self.power_analyzer = PowerQualityAnalyzer(voltage=13800)  # 13.8 kV medium voltage
        self.mqtt_simulator = MQTTSimulator()
        self.esp32_client = ESP32MQTTClient(self.mqtt_simulator, device_id)
        
        # Simulation parameters
        self.update_interval = 1.0  # Update every second
        self.data_packets = []
        
        # Disturbance settings (can be modified externally)
        self.disturbance_settings = {
            'flicker_enabled': False,
            'flicker_freq': 10,
            'flicker_depth': 0.1,
            'harmonics_enabled': False,
            'harmonic_amplitudes': [0.2, 0.1, 0.05],
            'notching_enabled': False,
            'notch_depth': 0.3,
            'notch_width': 0.001,
            'sag_enabled': False,
            'sag_depth': 0.3,
            'swell_enabled': False,
            'swell_magnitude': 0.3
        }
    
    def initialize(self):
        """Initialize the ESP32 simulator"""
        logger.info(f"Initializing ESP32 Power Quality Simulator: {self.device_id}")
        
        if self.esp32_client.initialize():
            # Send initial status
            self.esp32_client.send_status_update("initialized")
            logger.info("ESP32 simulator initialized successfully")
            return True
        else:
            logger.error("Failed to initialize ESP32 simulator")
            return False
    
    def start_simulation(self):
        """Start the power quality simulation"""
        if self.running:
            logger.warning("Simulation already running")
            return
        
        logger.info("Starting power quality simulation")
        self.running = True
        self.simulation_thread = threading.Thread(target=self._simulation_loop)
        self.simulation_thread.daemon = True
        self.simulation_thread.start()
        
        # Send status update
        self.esp32_client.send_status_update("running")
    
    def stop_simulation(self):
        """Stop the power quality simulation"""
        logger.info("Stopping power quality simulation")
        self.running = False
        
        if self.simulation_thread:
            self.simulation_thread.join(timeout=2)
        
        # Send status update
        self.esp32_client.send_status_update("stopped")
    
    def _simulation_loop(self):
        """Main simulation loop - equivalent to app_main() in C++"""
        logger.info("Starting ESP32 signal processing simulation...")
        
        while self.running:
            try:
                # Generate base waveform (equivalent to input_signal in C++)
                base_wave = self.power_analyzer.generate_base_wave()
                
                # Apply disturbances based on current settings
                processed_wave = self._apply_disturbances(base_wave)
                
                # Perform FFT analysis (equivalent to dsps_fft_real in C++)
                frequencies, magnitudes, phases = self.power_analyzer.perform_fft_analysis(processed_wave)
                
                # Generate comprehensive data packet
                data_packet = self.power_analyzer.generate_esp32_data_packet(processed_wave)
                
                # Store data locally
                self.power_analyzer.add_to_history(data_packet)
                self.data_packets.append(data_packet)
                if len(self.data_packets) > 1000:  # Limit memory usage
                    self.data_packets.pop(0)
                
                # Send data via MQTT (equivalent to MQTT transmission in C++)
                self._transmit_data(frequencies, magnitudes, phases, processed_wave, data_packet)
                
                # Wait for next update
                time.sleep(self.update_interval)
                
            except Exception as e:
                logger.error(f"Error in simulation loop: {e}")
                time.sleep(1)  # Wait before retry
    
    def _apply_disturbances(self, base_wave):
        """Apply power quality disturbances based on current settings"""
        wave = base_wave.copy()
        
        # Apply flicker
        if self.disturbance_settings['flicker_enabled']:
            wave = self.power_analyzer.add_flicker(
                wave, 
                self.disturbance_settings['flicker_freq'],
                self.disturbance_settings['flicker_depth']
            )
        
        # Apply harmonics
        if self.disturbance_settings['harmonics_enabled']:
            wave = self.power_analyzer.add_harmonics(
                wave,
                harmonic_numbers=[3, 5, 7],
                amplitudes=self.disturbance_settings['harmonic_amplitudes']
            )
        
        # Apply notching
        if self.disturbance_settings['notching_enabled']:
            wave = self.power_analyzer.add_notching(
                wave,
                self.disturbance_settings['notch_depth'],
                self.disturbance_settings['notch_width']
            )
        
        # Apply voltage sag
        if self.disturbance_settings['sag_enabled']:
            wave = self.power_analyzer.add_voltage_sag(
                wave,
                self.disturbance_settings['sag_depth']
            )
        
        # Apply voltage swell
        if self.disturbance_settings['swell_enabled']:
            wave = self.power_analyzer.add_voltage_swell(
                wave,
                self.disturbance_settings['swell_magnitude']
            )
        
        return wave
    
    def _transmit_data(self, frequencies, magnitudes, phases, waveform, data_packet):
        """Transmit all data via MQTT"""
        try:
            # Send FFT data (equivalent to send_fft_data in C++)
            self.esp32_client.send_fft_data(frequencies, magnitudes, phases)
            
            # Send complete power quality data
            self.esp32_client.send_power_quality_data(data_packet)
            
            # Send waveform data
            self.esp32_client.send_waveform_data(waveform, self.power_analyzer.sampling_rate)
            
        except Exception as e:
            logger.error(f"Error transmitting data: {e}")
    
    def update_disturbance_settings(self, new_settings):
        """Update disturbance settings in real-time"""
        self.disturbance_settings.update(new_settings)
        logger.info("Disturbance settings updated")
    
    def get_latest_data(self):
        """Get the most recent data packet"""
        if self.data_packets:
            return self.data_packets[-1]
        return None
    
    def get_mqtt_messages(self, topic_filter=None):
        """Get recent MQTT messages"""
        return self.mqtt_simulator.get_recent_messages(topic_filter)
    
    def get_connection_status(self):
        """Get connection and simulation status"""
        return {
            'mqtt_connected': self.esp32_client.connected,
            'simulation_running': self.running,
            'device_id': self.device_id,
            'uptime': time.time() if self.running else 0
        }

# Global simulator instance for Streamlit
_simulator_instance = None

def get_simulator_instance():
    """Get or create the global simulator instance"""
    global _simulator_instance
    if _simulator_instance is None:
        _simulator_instance = ESP32PowerQualitySimulator()
        _simulator_instance.initialize()
    return _simulator_instance
