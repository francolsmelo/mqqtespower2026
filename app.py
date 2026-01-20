import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
import pandas as pd
import json
import time
from datetime import datetime, timedelta

from power_quality import PowerQualityAnalyzer
from esp32_simulator import get_simulator_instance

# Configure Streamlit page
st.set_page_config(
    page_title="ESP32 Power Quality Monitor",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .status-online {
        color: #28a745;
        font-weight: bold;
    }
    .status-offline {
        color: #dc3545;
        font-weight: bold;
    }
    </style>
""", unsafe_allow_html=True)

# Initialize the ESP32 simulator
@st.cache_resource
def initialize_simulator():
    """Initialize and return the ESP32 simulator"""
    simulator = get_simulator_instance()
    return simulator

# Main application
def main():
    st.title("⚡ ESP32 Power Quality Monitoring System")
    st.markdown("**Medium Voltage (13.8 kV) Power Quality Analysis with MQTT Data Transmission**")
    
    # Initialize simulator
    simulator = initialize_simulator()
    
    # Sidebar controls
    st.sidebar.header("🔧 ESP32 Simulation Controls")
    
    # Connection status
    connection_status = simulator.get_connection_status()
    if connection_status['mqtt_connected']:
        st.sidebar.markdown('<p class="status-online">🟢 MQTT Connected</p>', unsafe_allow_html=True)
    else:
        st.sidebar.markdown('<p class="status-offline">🔴 MQTT Disconnected</p>', unsafe_allow_html=True)
    
    # Simulation controls
    col1, col2 = st.sidebar.columns(2)
    with col1:
        if st.button("▶️ Start Simulation"):
            simulator.start_simulation()
            st.rerun()
    
    with col2:
        if st.button("⏹️ Stop Simulation"):
            simulator.stop_simulation()
            st.rerun()
    
    # Device information
    st.sidebar.subheader("📟 Device Information")
    st.sidebar.text(f"Device ID: {simulator.device_id}")
    st.sidebar.text(f"Voltage Level: 13.8 kV")
    st.sidebar.text(f"Frequency: 60 Hz")
    st.sidebar.text(f"Running: {'Yes' if connection_status['simulation_running'] else 'No'}")
    
    # Disturbance controls
    st.sidebar.header("⚡ Power Disturbance Settings")
    
    # Get current settings
    current_settings = simulator.disturbance_settings.copy()
    
    # Flicker controls
    st.sidebar.subheader("🔄 Voltage Flicker")
    flicker_enabled = st.sidebar.checkbox("Enable Flicker", value=current_settings['flicker_enabled'])
    if flicker_enabled:
        flicker_freq = st.sidebar.slider("Flicker Frequency (Hz)", 1, 20, current_settings['flicker_freq'])
        flicker_depth = st.sidebar.slider("Flicker Depth", 0.0, 0.5, current_settings['flicker_depth'], 0.01)
    else:
        flicker_freq = current_settings['flicker_freq']
        flicker_depth = current_settings['flicker_depth']
    
    # Harmonics controls
    st.sidebar.subheader("🌊 Harmonics")
    harmonics_enabled = st.sidebar.checkbox("Enable Harmonics", value=current_settings['harmonics_enabled'])
    if harmonics_enabled:
        h3_amplitude = st.sidebar.slider("3rd Harmonic (%)", 0, 50, int(current_settings['harmonic_amplitudes'][0]*100)) / 100
        h5_amplitude = st.sidebar.slider("5th Harmonic (%)", 0, 30, int(current_settings['harmonic_amplitudes'][1]*100)) / 100
        h7_amplitude = st.sidebar.slider("7th Harmonic (%)", 0, 20, int(current_settings['harmonic_amplitudes'][2]*100)) / 100
        harmonic_amplitudes = [h3_amplitude, h5_amplitude, h7_amplitude]
    else:
        harmonic_amplitudes = current_settings['harmonic_amplitudes']
    
    # Notching controls
    st.sidebar.subheader("🔪 Voltage Notching")
    notching_enabled = st.sidebar.checkbox("Enable Notching", value=current_settings['notching_enabled'])
    if notching_enabled:
        notch_depth = st.sidebar.slider("Notch Depth", 0.0, 0.8, current_settings['notch_depth'], 0.01)
        notch_width = st.sidebar.slider("Notch Width (ms)", 0.1, 5.0, current_settings['notch_width']*1000, 0.1) / 1000
    else:
        notch_depth = current_settings['notch_depth']
        notch_width = current_settings['notch_width']
    
    # Voltage sag/swell controls
    st.sidebar.subheader("📉 Voltage Sag/Swell")
    sag_enabled = st.sidebar.checkbox("Enable Voltage Sag", value=current_settings['sag_enabled'])
    sag_depth = st.sidebar.slider("Sag Depth", 0.0, 0.8, current_settings['sag_depth'], 0.01) if sag_enabled else current_settings['sag_depth']
    
    swell_enabled = st.sidebar.checkbox("Enable Voltage Swell", value=current_settings['swell_enabled'])
    swell_magnitude = st.sidebar.slider("Swell Magnitude", 0.0, 0.8, current_settings['swell_magnitude'], 0.01) if swell_enabled else current_settings['swell_magnitude']
    
    # Update simulator settings
    new_settings = {
        'flicker_enabled': flicker_enabled,
        'flicker_freq': flicker_freq,
        'flicker_depth': flicker_depth,
        'harmonics_enabled': harmonics_enabled,
        'harmonic_amplitudes': harmonic_amplitudes,
        'notching_enabled': notching_enabled,
        'notch_depth': notch_depth,
        'notch_width': notch_width,
        'sag_enabled': sag_enabled,
        'sag_depth': sag_depth,
        'swell_enabled': swell_enabled,
        'swell_magnitude': swell_magnitude
    }
    
    # Update settings if changed
    if new_settings != current_settings:
        simulator.update_disturbance_settings(new_settings)
    
    # Main dashboard
    if connection_status['simulation_running']:
        display_dashboard(simulator)
    else:
        st.info("👆 Click 'Start Simulation' to begin power quality monitoring")
        
        # Show static information when not running
        st.subheader("📊 System Overview")
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Nominal Voltage", "13.8 kV")
        with col2:
            st.metric("Frequency", "60 Hz")
        with col3:
            st.metric("Sampling Rate", "10 kHz")
        with col4:
            st.metric("Analysis Window", "100 ms")

def display_dashboard(simulator):
    """Display the main dashboard with real-time data"""
    
    # Get latest data
    latest_data = simulator.get_latest_data()
    
    if latest_data is None:
        st.warning("No data available yet. Waiting for ESP32 transmission...")
        return
    
    # Key metrics row
    st.subheader("📊 Real-time Power Quality Metrics")
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            "RMS Voltage", 
            f"{latest_data['voltage_rms']:.0f} V",
            f"{((latest_data['voltage_rms'] - 13800) / 13800 * 100):+.1f}%"
        )
    
    with col2:
        st.metric(
            "Peak Voltage", 
            f"{latest_data['voltage_peak']:.0f} V"
        )
    
    with col3:
        st.metric(
            "THD", 
            f"{latest_data['thd_percent']:.2f}%",
            "⚠️" if latest_data['thd_percent'] > 5 else "✅"
        )
    
    with col4:
        st.metric(
            "Frequency", 
            f"{latest_data['frequency']:.1f} Hz",
            f"{(latest_data['frequency'] - 60):+.1f} Hz"
        )
    
    with col5:
        st.metric(
            "Last Update", 
            datetime.fromisoformat(latest_data['timestamp']).strftime("%H:%M:%S")
        )
    
    # Create visualization tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📈 Waveform Analysis", "🔍 FFT Spectrum", "📊 Historical Trends", "📡 MQTT Messages"])
    
    with tab1:
        display_waveform_analysis(latest_data, simulator)
    
    with tab2:
        display_fft_analysis(latest_data)
    
    with tab3:
        display_historical_trends(simulator)
    
    with tab4:
        display_mqtt_messages(simulator)

def display_waveform_analysis(latest_data, simulator):
    """Display waveform analysis"""
    st.subheader("Voltage Waveform - Time Domain Analysis")
    
    # Get current waveform
    analyzer = simulator.power_analyzer
    base_wave = analyzer.generate_base_wave()
    
    # Apply current disturbances to get processed wave
    current_wave = base_wave.copy()
    settings = simulator.disturbance_settings
    
    if settings['flicker_enabled']:
        current_wave = analyzer.add_flicker(current_wave, settings['flicker_freq'], settings['flicker_depth'])
    if settings['harmonics_enabled']:
        current_wave = analyzer.add_harmonics(current_wave, [3, 5, 7], settings['harmonic_amplitudes'])
    if settings['notching_enabled']:
        current_wave = analyzer.add_notching(current_wave, settings['notch_depth'], settings['notch_width'])
    if settings['sag_enabled']:
        current_wave = analyzer.add_voltage_sag(current_wave, settings['sag_depth'])
    if settings['swell_enabled']:
        current_wave = analyzer.add_voltage_swell(current_wave, settings['swell_magnitude'])
    
    # Create waveform plot
    fig = go.Figure()
    
    # Add base waveform
    fig.add_trace(go.Scatter(
        x=analyzer.time * 1000,  # Convert to milliseconds
        y=base_wave,
        mode='lines',
        name='Base Waveform',
        line=dict(color='lightblue', width=1),
        opacity=0.7
    ))
    
    # Add processed waveform
    fig.add_trace(go.Scatter(
        x=analyzer.time * 1000,
        y=current_wave,
        mode='lines',
        name='Measured Waveform',
        line=dict(color='red', width=2)
    ))
    
    fig.update_layout(
        title='Voltage Waveform Comparison (13.8 kV System)',
        xaxis_title='Time (ms)',
        yaxis_title='Voltage (V)',
        height=500,
        showlegend=True,
        xaxis=dict(rangeslider=dict(visible=True))
    )
    
    st.plotly_chart(fig, use_container_width=True)
    
    # Additional waveform statistics
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Waveform Statistics")
        stats_df = pd.DataFrame({
            'Metric': ['RMS Value', 'Peak Value', 'Crest Factor', 'Form Factor'],
            'Base Wave': [
                f"{np.sqrt(np.mean(base_wave**2)):.0f} V",
                f"{np.max(np.abs(base_wave)):.0f} V",
                f"{np.max(np.abs(base_wave)) / np.sqrt(np.mean(base_wave**2)):.2f}",
                f"{np.sqrt(np.mean(base_wave**2)) / np.mean(np.abs(base_wave)):.2f}"
            ],
            'Measured Wave': [
                f"{np.sqrt(np.mean(current_wave**2)):.0f} V",
                f"{np.max(np.abs(current_wave)):.0f} V",
                f"{np.max(np.abs(current_wave)) / np.sqrt(np.mean(current_wave**2)):.2f}",
                f"{np.sqrt(np.mean(current_wave**2)) / np.mean(np.abs(current_wave)):.2f}"
            ]
        })
        st.dataframe(stats_df, use_container_width=True)
    
    with col2:
        st.subheader("Active Disturbances")
        disturbances = []
        if settings['flicker_enabled']:
            disturbances.append(f"Flicker: {settings['flicker_freq']} Hz, {settings['flicker_depth']:.1%}")
        if settings['harmonics_enabled']:
            disturbances.append(f"Harmonics: 3rd={settings['harmonic_amplitudes'][0]:.1%}, 5th={settings['harmonic_amplitudes'][1]:.1%}, 7th={settings['harmonic_amplitudes'][2]:.1%}")
        if settings['notching_enabled']:
            disturbances.append(f"Notching: {settings['notch_depth']:.1%} depth")
        if settings['sag_enabled']:
            disturbances.append(f"Voltage Sag: {settings['sag_depth']:.1%}")
        if settings['swell_enabled']:
            disturbances.append(f"Voltage Swell: {settings['swell_magnitude']:.1%}")
        
        if disturbances:
            for dist in disturbances:
                st.text(f"• {dist}")
        else:
            st.text("No active disturbances")

def display_fft_analysis(latest_data):
    """Display FFT spectrum analysis"""
    st.subheader("Frequency Domain Analysis (FFT)")
    
    fft_data = latest_data['fft_data']
    frequencies = np.array(fft_data['frequencies'])
    magnitudes = np.array(fft_data['magnitudes'])
    
    # Create FFT plot
    fig = make_subplots(
        rows=2, cols=1,
        subplot_titles=['Magnitude Spectrum', 'Harmonic Analysis'],
        vertical_spacing=0.1
    )
    
    # Magnitude spectrum
    fig.add_trace(
        go.Scatter(
            x=frequencies,
            y=magnitudes,
            mode='lines+markers',
            name='FFT Magnitude',
            line=dict(color='blue')
        ),
        row=1, col=1
    )
    
    # Harmonic analysis (up to 10th harmonic)
    harmonic_freqs = [60 * i for i in range(1, 11)]  # Fundamental + 9 harmonics
    harmonic_mags = []
    
    for h_freq in harmonic_freqs:
        # Find closest frequency bin
        idx = np.argmin(np.abs(frequencies - h_freq))
        if idx < len(magnitudes):
            harmonic_mags.append(magnitudes[idx])
        else:
            harmonic_mags.append(0)
    
    fig.add_trace(
        go.Bar(
            x=[f"H{i}" for i in range(1, 11)],
            y=harmonic_mags,
            name='Harmonics',
            marker_color='red'
        ),
        row=2, col=1
    )
    
    fig.update_layout(
        height=700,
        showlegend=True
    )
    
    fig.update_xaxes(title_text="Frequency (Hz)", row=1, col=1)
    fig.update_xaxes(title_text="Harmonic Order", row=2, col=1)
    fig.update_yaxes(title_text="Magnitude (V)", row=1, col=1)
    fig.update_yaxes(title_text="Magnitude (V)", row=2, col=1)
    
    st.plotly_chart(fig, use_container_width=True)
    
    # THD calculation and display
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Harmonic Distortion Analysis")
        fundamental_mag = harmonic_mags[0] if harmonic_mags else 0
        if fundamental_mag > 0:
            harmonic_sum = sum([mag**2 for mag in harmonic_mags[1:]])
            thd = np.sqrt(harmonic_sum) / fundamental_mag * 100
            
            st.metric("Total Harmonic Distortion (THD)", f"{thd:.2f}%")
            
            # Individual harmonic percentages
            harmonic_df = pd.DataFrame({
                'Harmonic': [f"H{i}" for i in range(1, 6)],
                'Frequency (Hz)': [60 * i for i in range(1, 6)],
                'Magnitude (V)': harmonic_mags[:5],
                'Percentage (%)': [mag/fundamental_mag*100 if fundamental_mag > 0 else 0 for mag in harmonic_mags[:5]]
            })
            st.dataframe(harmonic_df, use_container_width=True)
    
    with col2:
        st.subheader("Power Quality Standards")
        st.markdown("""
        **IEEE 519 Harmonic Limits:**
        - THD < 5% (Medium Voltage)
        - Individual Harmonic < 3%
        
        **Current Status:**
        """)
        
        thd_current = latest_data['thd_percent']
        if thd_current < 5:
            st.success(f"✅ THD: {thd_current:.2f}% - Within limits")
        else:
            st.error(f"❌ THD: {thd_current:.2f}% - Exceeds limits")

def display_historical_trends(simulator):
    """Display historical trends"""
    st.subheader("Historical Power Quality Trends")
    
    # Get historical data
    historical_df = simulator.power_analyzer.get_historical_data()
    
    if historical_df.empty:
        st.info("No historical data available yet. Data will appear as the simulation runs.")
        return
    
    # Convert timestamp to datetime
    historical_df['timestamp'] = pd.to_datetime(historical_df['timestamp'])
    
    # Create trend plots
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=['RMS Voltage Trend', 'THD Trend', 'Frequency Variation', 'Peak Voltage'],
        vertical_spacing=0.1
    )
    
    # RMS Voltage trend
    fig.add_trace(
        go.Scatter(
            x=historical_df['timestamp'],
            y=historical_df['voltage_rms'],
            mode='lines+markers',
            name='RMS Voltage',
            line=dict(color='blue')
        ),
        row=1, col=1
    )
    
    # THD trend
    fig.add_trace(
        go.Scatter(
            x=historical_df['timestamp'],
            y=historical_df['thd_percent'],
            mode='lines+markers',
            name='THD %',
            line=dict(color='red')
        ),
        row=1, col=2
    )
    
    # Frequency variation
    fig.add_trace(
        go.Scatter(
            x=historical_df['timestamp'],
            y=historical_df['frequency'],
            mode='lines+markers',
            name='Frequency',
            line=dict(color='green')
        ),
        row=2, col=1
    )
    
    # Peak voltage
    fig.add_trace(
        go.Scatter(
            x=historical_df['timestamp'],
            y=historical_df['voltage_peak'],
            mode='lines+markers',
            name='Peak Voltage',
            line=dict(color='orange')
        ),
        row=2, col=2
    )
    
    fig.update_layout(height=600, showlegend=False)
    
    # Add reference lines
    fig.add_hline(y=13800, line_dash="dash", line_color="gray", row=1, col=1)  # Nominal voltage
    fig.add_hline(y=5, line_dash="dash", line_color="red", row=1, col=2)      # THD limit
    fig.add_hline(y=60, line_dash="dash", line_color="gray", row=2, col=1)    # Nominal frequency
    
    fig.update_yaxes(title_text="Voltage (V)", row=1, col=1)
    fig.update_yaxes(title_text="THD (%)", row=1, col=2)
    fig.update_yaxes(title_text="Frequency (Hz)", row=2, col=1)
    fig.update_yaxes(title_text="Peak Voltage (V)", row=2, col=2)
    
    st.plotly_chart(fig, use_container_width=True)
    
    # Statistical summary
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Statistical Summary")
        summary_stats = historical_df[['voltage_rms', 'thd_percent', 'frequency']].describe()
        st.dataframe(summary_stats, use_container_width=True)
    
    with col2:
        st.subheader("Data Export")
        if st.button("📥 Download Historical Data"):
            csv = historical_df.to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name=f"power_quality_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )

def display_mqtt_messages(simulator):
    """Display MQTT message logs"""
    st.subheader("MQTT Message Monitor")
    
    # Get recent MQTT messages
    messages = simulator.get_mqtt_messages()
    
    if not messages:
        st.info("No MQTT messages received yet.")
        return
    
    # Display message statistics
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Total Messages", len(messages))
    
    with col2:
        topics = set([msg['topic'] for msg in messages])
        st.metric("Active Topics", len(topics))
    
    with col3:
        if messages:
            last_msg_time = datetime.fromisoformat(messages[-1]['timestamp'])
            st.metric("Last Message", last_msg_time.strftime("%H:%M:%S"))
    
    # Topic filter
    all_topics = list(set([msg['topic'] for msg in messages]))
    selected_topic = st.selectbox("Filter by Topic:", ["All"] + all_topics)
    
    # Filter messages
    if selected_topic != "All":
        filtered_messages = [msg for msg in messages if msg['topic'] == selected_topic]
    else:
        filtered_messages = messages
    
    # Display messages
    st.subheader("Recent Messages")
    
    for msg in reversed(filtered_messages[-10:]):  # Show last 10 messages
        with st.expander(f"📡 {msg['topic']} - {datetime.fromisoformat(msg['timestamp']).strftime('%H:%M:%S')}"):
            col1, col2 = st.columns([1, 3])
            
            with col1:
                st.text(f"Topic: {msg['topic']}")
                st.text(f"QoS: {msg['qos']}")
                st.text(f"Retain: {msg['retain']}")
                st.text(f"Time: {msg['timestamp']}")
            
            with col2:
                try:
                    # Try to parse as JSON for better formatting
                    payload_json = json.loads(msg['payload'])
                    st.json(payload_json)
                except:
                    # If not JSON, display as text
                    st.text(msg['payload'])
    
    # Auto-refresh option
    if st.checkbox("🔄 Auto-refresh (every 2 seconds)"):
        time.sleep(2)
        st.rerun()

if __name__ == "__main__":
    main()
