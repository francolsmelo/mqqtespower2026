import json
import threading
import time
import queue
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MQTTSimulator:
    """
    Simulates MQTT broker and client functionality
    Mimics the ESP32 MQTT transmission behavior
    """
    
    def __init__(self, broker_uri="mqtt://localhost:1883"):
        self.broker_uri = broker_uri
        self.connected = False
        self.message_queue = queue.Queue()
        self.subscribers = {}
        self.publish_thread = None
        self.running = False
        
    def connect(self):
        """Simulate MQTT connection"""
        try:
            logger.info(f"Connecting to MQTT broker at {self.broker_uri}")
            time.sleep(0.5)  # Simulate connection delay
            self.connected = True
            logger.info("Connected to MQTT broker")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            return False
    
    def disconnect(self):
        """Simulate MQTT disconnection"""
        self.connected = False
        self.running = False
        logger.info("Disconnected from MQTT broker")
    
    def publish(self, topic, payload, qos=0, retain=False):
        """
        Simulate MQTT publish
        Similar to esp_mqtt_client_publish in ESP32
        """
        if not self.connected:
            logger.warning("Cannot publish: not connected to broker")
            return False
        
        message = {
            'topic': topic,
            'payload': payload,
            'qos': qos,
            'retain': retain,
            'timestamp': datetime.now().isoformat()
        }
        
        self.message_queue.put(message)
        logger.info(f"Published message to topic: {topic}")
        return True
    
    def subscribe(self, topic, callback):
        """Simulate MQTT subscription"""
        self.subscribers[topic] = callback
        logger.info(f"Subscribed to topic: {topic}")
    
    def start_publisher(self):
        """Start the message publishing thread"""
        self.running = True
        self.publish_thread = threading.Thread(target=self._publish_loop)
        self.publish_thread.daemon = True
        self.publish_thread.start()
    
    def _publish_loop(self):
        """Internal publishing loop"""
        while self.running:
            try:
                if not self.message_queue.empty():
                    message = self.message_queue.get(timeout=1)
                    self._deliver_message(message)
                time.sleep(0.01)  # Small delay to prevent CPU overload
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error in publish loop: {e}")
    
    def _deliver_message(self, message):
        """Deliver message to subscribers"""
        topic = message['topic']
        for subscribed_topic, callback in self.subscribers.items():
            if self._topic_matches(topic, subscribed_topic):
                try:
                    callback(message)
                except Exception as e:
                    logger.error(f"Error in subscriber callback: {e}")
    
    def _topic_matches(self, topic, pattern):
        """Simple topic matching (supports wildcards)"""
        if pattern == topic:
            return True
        if pattern.endswith('#'):
            return topic.startswith(pattern[:-1])
        if '+' in pattern:
            # Simple single-level wildcard support
            pattern_parts = pattern.split('/')
            topic_parts = topic.split('/')
            if len(pattern_parts) == len(topic_parts):
                for p_part, t_part in zip(pattern_parts, topic_parts):
                    if p_part != '+' and p_part != t_part:
                        return False
                return True
        return False
    
    def get_recent_messages(self, topic=None, limit=10):
        """Get recent messages for display"""
        # This is a simple implementation for demo purposes
        # In a real scenario, you'd store messages in a database
        messages = []
        temp_queue = queue.Queue()
        
        # Extract messages from queue temporarily
        while not self.message_queue.empty():
            try:
                msg = self.message_queue.get_nowait()
                if topic is None or msg['topic'] == topic:
                    messages.append(msg)
                temp_queue.put(msg)
            except queue.Empty:
                break
        
        # Put messages back
        while not temp_queue.empty():
            self.message_queue.put(temp_queue.get())
        
        return messages[-limit:] if messages else []

class ESP32MQTTClient:
    """
    Simulates ESP32 MQTT client behavior
    Mimics the C++ ESP32 code functionality
    """
    
    def __init__(self, mqtt_simulator, device_id="ESP32_PowerQuality_001"):
        self.mqtt = mqtt_simulator
        self.device_id = device_id
        self.base_topic = f"/esp32/{device_id}"
        self.connected = False
        
    def initialize(self):
        """Initialize MQTT client similar to init_mqtt() in C++"""
        if self.mqtt.connect():
            self.connected = True
            self.mqtt.start_publisher()
            logger.info(f"ESP32 MQTT client initialized for device: {self.device_id}")
            return True
        return False
    
    def send_fft_data(self, fft_frequencies, fft_magnitudes, fft_phases):
        """
        Send FFT data via MQTT
        Similar to send_fft_data() function in C++
        """
        if not self.connected:
            return False
        
        # Prepare FFT data packet (limit size for transmission)
        fft_data = {
            "device_id": self.device_id,
            "timestamp": datetime.now().isoformat(),
            "fft": {
                "frequencies": fft_frequencies[:20].tolist(),  # First 20 bins
                "magnitudes": fft_magnitudes[:20].tolist(),
                "phases": fft_phases[:20].tolist()
            }
        }
        
        topic = f"{self.base_topic}/fft"
        payload = json.dumps(fft_data)
        
        return self.mqtt.publish(topic, payload, qos=1, retain=False)
    
    def send_power_quality_data(self, data_packet):
        """Send complete power quality data packet"""
        if not self.connected:
            return False
        
        # Add device identification
        data_packet["device_id"] = self.device_id
        
        topic = f"{self.base_topic}/power_quality"
        payload = json.dumps(data_packet)
        
        return self.mqtt.publish(topic, payload, qos=1, retain=False)
    
    def send_waveform_data(self, waveform_samples, sampling_rate):
        """Send raw waveform data"""
        if not self.connected:
            return False
        
        waveform_data = {
            "device_id": self.device_id,
            "timestamp": datetime.now().isoformat(),
            "waveform": {
                "samples": waveform_samples[::50].tolist(),  # Decimated for transmission
                "sampling_rate": sampling_rate,
                "sample_count": len(waveform_samples)
            }
        }
        
        topic = f"{self.base_topic}/waveform"
        payload = json.dumps(waveform_data)
        
        return self.mqtt.publish(topic, payload, qos=0, retain=False)
    
    def send_status_update(self, status="online"):
        """Send device status update"""
        if not self.connected:
            return False
        
        status_data = {
            "device_id": self.device_id,
            "timestamp": datetime.now().isoformat(),
            "status": status,
            "uptime": time.time()  # Simple uptime simulation
        }
        
        topic = f"{self.base_topic}/status"
        payload = json.dumps(status_data)
        
        return self.mqtt.publish(topic, payload, qos=1, retain=True)
