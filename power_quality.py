import numpy as np
from scipy import signal
from scipy.fft import fft, fftfreq
import pandas as pd
from datetime import datetime
import threading
import time

class PowerQualityAnalyzer:
    def __init__(self, frequency=60, voltage=13800, sampling_rate=10000):
        """
        Initialize Power Quality Analyzer for medium voltage systems
        
        Args:
            frequency: Base frequency in Hz (default 60)
            voltage: Nominal voltage in V (default 13800V for medium voltage)
            sampling_rate: Sampling rate in Hz (default 10000)
        """
        self.frequency = frequency
        self.voltage = voltage
        self.sampling_rate = sampling_rate
        self.duration = 0.1  # 100ms duration for analysis
        self.time = np.linspace(0, self.duration, int(sampling_rate * self.duration))
        self.data_history = []
        self.fft_history = []
        
    def generate_base_wave(self):
        """Generate the base 60 Hz sinusoidal wave"""
        return self.voltage * np.sin(2 * np.pi * self.frequency * self.time)
    
    def add_flicker(self, wave, modulation_frequency=10, modulation_depth=0.1):
        """Add voltage flicker to the wave"""
        flicker_envelope = 1 + modulation_depth * np.sin(2 * np.pi * modulation_frequency * self.time)
        return wave * flicker_envelope
    
    def add_harmonics(self, wave, harmonic_numbers=[3, 5, 7], amplitudes=[0.2, 0.1, 0.05]):
        """Add harmonics to the wave"""
        harmonic_wave = np.zeros_like(wave)
        for harmonic, amplitude in zip(harmonic_numbers, amplitudes):
            harmonic_wave += self.voltage * amplitude * np.sin(2 * np.pi * self.frequency * harmonic * self.time)
        return wave + harmonic_wave
    
    def add_notching(self, wave, notch_depth=0.3, notch_width=0.001):
        """Add notching to the wave"""
        notched_wave = wave.copy()
        period = 1/self.frequency
        samples_per_period = int(period * self.sampling_rate)
        
        for i in range(int(len(self.time)/samples_per_period)):
            notch_center = i * samples_per_period + samples_per_period // 2
            notch_samples = int(notch_width * self.sampling_rate)
            start_idx = notch_center - notch_samples//2
            end_idx = notch_center + notch_samples//2
            
            if start_idx >= 0 and end_idx < len(notched_wave):
                notched_wave[start_idx:end_idx] *= (1 - notch_depth)
        
        return notched_wave
    
    def add_voltage_sag(self, wave, sag_depth=0.3, sag_duration=0.02, sag_start=0.03):
        """Add voltage sag to the wave"""
        sag_wave = wave.copy()
        start_idx = int(sag_start * self.sampling_rate)
        end_idx = int((sag_start + sag_duration) * self.sampling_rate)
        
        if start_idx < len(sag_wave) and end_idx <= len(sag_wave):
            sag_wave[start_idx:end_idx] *= (1 - sag_depth)
        
        return sag_wave
    
    def add_voltage_swell(self, wave, swell_magnitude=0.3, swell_duration=0.02, swell_start=0.06):
        """Add voltage swell to the wave"""
        swell_wave = wave.copy()
        start_idx = int(swell_start * self.sampling_rate)
        end_idx = int((swell_start + swell_duration) * self.sampling_rate)
        
        if start_idx < len(swell_wave) and end_idx <= len(swell_wave):
            swell_wave[start_idx:end_idx] *= (1 + swell_magnitude)
        
        return swell_wave
    
    def perform_fft_analysis(self, wave):
        """
        Perform FFT analysis on the waveform
        Similar to ESP-DSP dsps_fft_real function
        
        Returns:
            frequencies: Frequency array
            magnitudes: FFT magnitude spectrum
            phases: FFT phase spectrum
        """
        # Perform FFT
        fft_result = fft(wave)
        frequencies = fftfreq(len(wave), 1/self.sampling_rate)
        
        # Calculate magnitude and phase
        magnitudes = np.abs(fft_result)
        phases = np.angle(fft_result)
        
        # Only return positive frequencies
        positive_freq_idx = frequencies >= 0
        frequencies = frequencies[positive_freq_idx]
        magnitudes = magnitudes[positive_freq_idx]
        phases = phases[positive_freq_idx]
        
        return frequencies, magnitudes, phases
    
    def calculate_thd(self, wave):
        """Calculate Total Harmonic Distortion"""
        frequencies, magnitudes, _ = self.perform_fft_analysis(wave)
        
        # Find fundamental frequency index
        fundamental_idx = np.argmin(np.abs(frequencies - self.frequency))
        fundamental_magnitude = magnitudes[fundamental_idx]
        
        # Calculate harmonic magnitudes
        harmonic_sum = 0
        for harmonic in range(2, 11):  # Up to 10th harmonic
            harmonic_freq = self.frequency * harmonic
            if harmonic_freq < frequencies[-1]:
                harmonic_idx = np.argmin(np.abs(frequencies - harmonic_freq))
                harmonic_sum += magnitudes[harmonic_idx]**2
        
        thd = np.sqrt(harmonic_sum) / fundamental_magnitude * 100
        return thd
    
    def generate_esp32_data_packet(self, wave):
        """
        Generate data packet similar to ESP32 transmission
        Simulates the C++ code functionality
        """
        frequencies, magnitudes, phases = self.perform_fft_analysis(wave)
        
        # Calculate power quality metrics
        rms_voltage = np.sqrt(np.mean(wave**2))
        thd = self.calculate_thd(wave)
        peak_voltage = np.max(np.abs(wave))
        
        # Create data packet similar to ESP32 format
        data_packet = {
            "timestamp": datetime.now().isoformat(),
            "voltage_rms": float(rms_voltage),
            "voltage_peak": float(peak_voltage),
            "thd_percent": float(thd),
            "frequency": float(self.frequency),
            "fft_data": {
                "frequencies": frequencies[:50].tolist(),  # First 50 frequency bins
                "magnitudes": magnitudes[:50].tolist(),
                "phases": phases[:50].tolist()
            },
            "waveform_samples": wave[::10].tolist(),  # Decimated waveform
            "sampling_rate": self.sampling_rate,
            "voltage_nominal": self.voltage
        }
        
        return data_packet
    
    def add_to_history(self, data_packet):
        """Add data packet to history for analysis"""
        self.data_history.append(data_packet)
        if len(self.data_history) > 100:  # Keep last 100 samples
            self.data_history.pop(0)
    
    def get_historical_data(self):
        """Get historical data as DataFrame"""
        if not self.data_history:
            return pd.DataFrame()
        
        df_data = []
        for packet in self.data_history:
            df_data.append({
                'timestamp': packet['timestamp'],
                'voltage_rms': packet['voltage_rms'],
                'voltage_peak': packet['voltage_peak'],
                'thd_percent': packet['thd_percent'],
                'frequency': packet['frequency']
            })
        
        return pd.DataFrame(df_data)
