import streamlit as st
import pandas as pd
import simpy
import random
import math
import statistics
import plotly.express as px
import plotly.graph_objects as go
import time


# --- Page Configuration ---
st.set_page_config(
    page_title="NADRA Queue Simulator",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Logic from nadra_simulator.py (Refactored) ---

@st.cache_data
def load_data(uploaded_file):
    """Loads data from the uploaded file object."""
    try:
        xl = pd.ExcelFile(uploaded_file)
        
        # Try to find columns in ANY sheet
        arrival_col = None
        service_col = None
        target_sheet = None
        df_final = None
        
        for sheet in xl.sheet_names:
            # Read first few rows as header candidates
            df_raw = pd.read_excel(uploaded_file, sheet_name=sheet, header=None, nrows=10)
            
            header_row_idx = None
            
            for i, row in df_raw.iterrows():
                row_str = row.astype(str).str.lower().tolist()
                # Check for keywords
                has_arrival = any('arrival' in str(x) and 'integer' in str(x) for x in row_str)
                has_service = any('service' in str(x) and 'time' in str(x) for x in row_str)
                
                if has_arrival and has_service:
                    header_row_idx = i
                    break
            
            if header_row_idx is not None:
                df_temp = pd.read_excel(uploaded_file, sheet_name=sheet, header=header_row_idx)
                # Keep original column names for stripping, but force lower for check
                df_temp.columns = [str(c).strip() for c in df_temp.columns]
                
                sheet_arrival = None
                sheet_service = None
                
                for col in df_temp.columns:
                    lower_col = col.lower()
                    if not sheet_arrival and 'arrival integer' in lower_col:
                        sheet_arrival = col
                    if not sheet_service and 'service time' in lower_col and 'server' not in lower_col and 'observed' not in lower_col and '(x' not in lower_col:
                        sheet_service = col
                
                if sheet_arrival and sheet_service:
                    target_sheet = sheet
                    arrival_col = sheet_arrival
                    service_col = sheet_service
                    df_final = df_temp
                    
                    # Force numeric
                    df_final[arrival_col] = pd.to_numeric(df_final[arrival_col], errors='coerce')
                    df_final[service_col] = pd.to_numeric(df_final[service_col], errors='coerce')
                    break
        
        if not df_final is not None:
            return None, None, None, None, None, "Could not auto-detect 'Arrival Integer' and 'Service Time' columns in any sheet."

        # Calculate Rates
        df_final = df_final.dropna(subset=[arrival_col, service_col])
        
        arrivals = df_final[arrival_col].sort_values()
        iat = arrivals.diff().dropna()
        # Handle first arrival
        if len(iat) < len(arrivals) and len(arrivals) > 0:
             if arrivals.iloc[0] > 0:
                iat = pd.concat([pd.Series([arrivals.iloc[0]]), iat])

        mean_iat = iat.mean()
        mean_st = df_final[service_col].mean()
        
        lam = 1.0 / mean_iat if mean_iat > 0 else 0
        mu = 1.0 / mean_st if mean_st > 0 else 0
        
        return lam, mu, mean_iat, mean_st, (iat, df_final[service_col]), None
        
    except Exception as e:
        return None, None, None, None, None, str(e)



def theoretical_mmc(lam, mu, c):
    """Calculates theoretical M/M/c metrics using math.factorial."""
    rho = lam / (c * mu)
    
    if rho >= 1:
        return {'rho': rho, 'unstable': True}

    # Calculate P0
    sum_term = sum([(c * rho)**n / math.factorial(n) for n in range(c)])
    last_term = ((c * rho)**c / math.factorial(c)) * (1 / (1 - rho))
    p0 = 1 / (sum_term + last_term)
    
    # Calculate Lq
    lq = (p0 * (c * rho)**c * rho) / (math.factorial(c) * (1 - rho)**2)
    
    # Calculate L
    l = lq + (lam / mu)
    
    # Calculate Wq (Little's Law)
    wq = lq / lam
    
    # Calculate W
    w = wq + (1 / mu)
    
    return {
        'rho': rho,
        'P0': p0,
        'Lq': lq,
        'L': l,
        'Wq': wq,
        'W': w,
        'unstable': False
    }

# --- SimPy Simulation ---
class NadraMegaCenter:
    def __init__(self, env, num_servers, mu):
        self.env = env
        self.server = simpy.Resource(env, capacity=num_servers)
        self.mu = mu
        self.wait_times = []
        self.total_times = []
        self.queue_lengths = [] # For plotting
        self.time_points = []   # For plotting

def customer_process(env, name, system):
    arrival_time = env.now
    
    # Monitor queue before request
    system.queue_lengths.append(len(system.server.queue))
    system.time_points.append(env.now)
    
    with system.server.request() as request:
        yield request
        
        # Monitor queue after entering service
        system.queue_lengths.append(len(system.server.queue))
        system.time_points.append(env.now)
        
        wait = env.now - arrival_time
        system.wait_times.append(wait)
        
        # Service Duration based on distribution

        # Service Duration based on distribution (Exponential)
        service_duration = random.expovariate(system.mu)

        yield env.timeout(service_duration)
        
        total_time = env.now - arrival_time
        system.total_times.append(total_time)

def run_simulation(lam, mu, num_servers, num_customers):
    env = simpy.Environment()
    
    # Setup System with Service Config
    system = NadraMegaCenter(env, num_servers, mu)
    
    def generator():
        for i in range(num_customers):
            # Arrival Process (Exponential)
            iat = random.expovariate(lam)

            yield env.timeout(iat)
            env.process(customer_process(env, f'Cust-{i}', system))
            
    gen_proc = env.process(generator())
    env.run(until=gen_proc)
    
    return system

# --- Streamlit App ---

st.title("🏛️ NADRA Queue Simulator")
st.markdown("### Optimizing Customer Flow with Multi-Server Models")

# Sidebar
with st.sidebar:
    st.header("Configuration")
    
    uploaded_file = st.file_uploader("📂 Upload Data (Excel)", type=["xlsx", "xls"])
    

    
    st.markdown("---")
    st.subheader("Simulation Parameters")
    num_servers = st.number_input("Number of Servers (c)", min_value=1, value=3, step=1)
    num_customers_sim = st.number_input("Customers to Simulate", min_value=100, value=5000, step=100)
    
    st.button("Reset Simulation", on_click=lambda: st.session_state.clear())


if uploaded_file:
    lam, mu, mean_iat, mean_st, raw_data, error_msg = load_data(uploaded_file)
    
    if error_msg:
        st.error(error_msg)
    elif lam is not None:
        
        # Determine Dist Params
        iat_data = raw_data[0]
        st_data = raw_data[1]
        
        # --- Section 1: Data Health ---
        st.subheader("1. Data Analysis")
        row1_1, row1_2, row1_3, row1_4 = st.columns(4)
        row1_1.metric("Avg Arrival Interval", f"{mean_iat:.2f} min")
        row1_2.metric("Avg Service Time", f"{mean_st:.2f} min")
        row1_3.metric("Arrival Rate (λ)", f"{lam:.4f} /min")
        row1_4.metric("Service Rate (μ)", f"{mu:.4f} /min")
        
        # --- Section 2: Run Simulation ---
        st.markdown("---")
        st.subheader("2. Run Simulation")
        
        if st.button("▶️ Run Simulation Now", type="primary"):
            with st.spinner("Simulating..."):
                # Run (M/M/c)
                system = run_simulation(lam, mu, num_servers, num_customers_sim)
                    
                avg_wq = statistics.mean(system.wait_times) if system.wait_times else 0
                avg_lq = statistics.mean(system.queue_lengths) if system.queue_lengths else 0 
                
                st.session_state['system'] = system
                st.session_state['avg_wq'] = avg_wq
                st.session_state['avg_lq'] = avg_lq
        
        # Results
        if 'system' in st.session_state:
            avg_wq = st.session_state['avg_wq']
            avg_lq = st.session_state['avg_lq']
            
            # Key Results
            k1, k2, k3 = st.columns(3)
            k1.metric("Simulated Wait Time", f"{avg_wq:.2f} min")
            k2.metric("Simulated Queue Length", f"{avg_lq:.2f} people")
            k3.metric("Total Customers Served", f"{len(st.session_state['system'].total_times)}")
            
            # --- Visuals ---
            st.subheader("3. Visualization")
            v1, v2 = st.columns(2)
            
            with v1:
                # Plotly Histogram (Clean)
                fig_hist = px.histogram(
                    st.session_state['system'].wait_times, 
                    nbins=40, 
                    title="<b>Wait Time Distribution</b>",
                    labels={'value': 'Minutes'},
                    template="plotly_white",
                    color_discrete_sequence=['#4c78a8']
                )
                fig_hist.update_layout(xaxis_title="Minutes", yaxis_title="Customers", hovermode="x")
                st.plotly_chart(fig_hist, use_container_width=True)
            
            with v2:
                # Plotly Line Chart (Clean)
                # Downsample
                q_len = st.session_state['system'].queue_lengths
                t_points = st.session_state['system'].time_points
                df_q = pd.DataFrame({'Time': t_points, 'Queue': q_len})
                if len(df_q) > 1000: df_q = df_q.iloc[::len(df_q)//1000]
                
                fig_line = px.line(
                    df_q, x='Time', y='Queue', 
                    title="<b>Queue Length Over Time</b>",
                    template="plotly_white",
                    color_discrete_sequence=['#e45756']
                )
                fig_line.update_layout(xaxis_title="Time (min)", yaxis_title="Queue Size", hovermode="x")
                st.plotly_chart(fig_line, use_container_width=True)

            # --- Comparison ---
            st.markdown("---")
            st.subheader("4. Theoretical Comparison (Baseline)")
            theo = theoretical_mmc(lam, mu, num_servers)
            
            comp_df = pd.DataFrame({
                "Metric": ["Utilization (ρ)", "Avg Queue (Lq)", "Avg Wait (Wq)"],
                "Theoretical (M/M/c)": [
                    f"{theo['rho']:.2%}" if not theo['unstable'] else "Unstable",
                    f"{theo['Lq']:.2f}" if not theo['unstable'] else "Inf",
                    f"{theo['Wq']:.2f}" if not theo['unstable'] else "Inf"
                ],
                "Simulated": [
                    "N/A", 
                    f"{avg_lq:.2f}", 
                    f"{avg_wq:.2f}"
                ]
            })
            st.table(comp_df)

else:
    st.info("👈 Please start by uploading your Excel file from the left sidebar.")
