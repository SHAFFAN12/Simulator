import pandas as pd
import simpy
import random
import statistics
import os

# Configuration
FILE_PATH = '_Customer Service Operations at NADRA Mega Center – Nazimabad.xlsx'
SIMULATION_TIME = 1000  # Total simulation time steps (minutes, assuming data is in minutes)
NUM_SERVERS = 3
# If we match the number of customers in the file, we can compare directly 
# but usually M/M/3 implies a continuous time simulation. 
# We'll simulate for a fixed time or fixed number of customers.
# Let's verify standard metrics so we simulate until steady state or similar duration.

def load_data(file_path):
    """Loads data and extracts arrival and service rates."""
    print(f"Loading data from {file_path}...")
    try:
        # Load the Excel file. 
        # We'll try to find the sheet with 'Arrival Integer' and 'Service time' or similar.
        xl = pd.ExcelFile(file_path)
        print(f"Sheets found: {xl.sheet_names}")
        
        # Try to find columns in ANY sheet
        arrival_col = None
        service_col = None
        target_sheet = None
        
        for sheet in xl.sheet_names:
            print(f"Checking sheet: {sheet}")
            
            # Read first few rows as header candidates
            # We'll read raw data first
            df_raw = pd.read_excel(file_path, sheet_name=sheet, header=None, nrows=10)
            
            header_row_idx = None
            found_cols = False
            
            for i, row in df_raw.iterrows():
                row_str = row.astype(str).str.lower().tolist()
                # Check for keywords
                has_arrival = any('arrival' in str(x) and 'integer' in str(x) for x in row_str)
                has_service = any('service' in str(x) and 'time' in str(x) for x in row_str)
                
                if has_arrival and has_service:
                    header_row_idx = i
                    break
                    
            if header_row_idx is not None:
                print(f"  Found header at row {header_row_idx}")
                df_temp = pd.read_excel(file_path, sheet_name=sheet, header=header_row_idx)
                df_temp.columns = [str(c).strip() for c in df_temp.columns]
                
                # Reset for each sheet
                sheet_arrival = None
                sheet_service = None
                
                for col in df_temp.columns:
                    lower_col = col.lower()
                    if not sheet_arrival and 'arrival integer' in lower_col:
                        sheet_arrival = col
                    # Pick first matching service time column to avoid summary tables at the end
                    if not sheet_service and 'service time' in lower_col and 'server' not in lower_col and 'observed' not in lower_col and '(x' not in lower_col:
                        sheet_service = col
                
                if sheet_arrival and sheet_service:
                    target_sheet = sheet
                    arrival_col = sheet_arrival
                    service_col = sheet_service
                    df = df_temp # Use this df
                    
                    # Force numeric
                    df[arrival_col] = pd.to_numeric(df[arrival_col], errors='coerce')
                    df[service_col] = pd.to_numeric(df[service_col], errors='coerce')
                    break
            else:
                 print(f"  No header found in first 10 rows.")
        
        if not target_sheet:
            print("Could not find columns in any sheet. Dumping columns of first sheet for debug:")
            df_debug = pd.read_excel(file_path, sheet_name=0)
            print(df_debug.columns.tolist())
            raise ValueError("Could not auto-detect Arrival or Service time columns in any sheet.")

        print(f"Found suitable data in sheet: '{target_sheet}'")
        print(f"Identified columns - Arrival: '{arrival_col}', Service: '{service_col}'")
        
        if not arrival_col or not service_col:
            raise ValueError("Could not auto-detect Arrival or Service time columns.")

        # Calculate Rates
        # Arrival Integer implies cumulative time. 
        # Calculate Inter-Arrival Times (IAT)
        # Drop NaNs
        df = df.dropna(subset=[arrival_col, service_col])
        
        arrivals = df[arrival_col].sort_values()
        iat = arrivals.diff().dropna() 
        # If first arrival is not 0, should we include it? 
        # Usually IAT is diff. Pondering if the first guy arrives at t=4, is IAT 4? Yes.
        if len(iat) < len(arrivals) and len(arrivals) > 0:
            # Append first element if strictly positive
            if arrivals.iloc[0] > 0:
                iat = pd.concat([pd.Series([arrivals.iloc[0]]), iat])

        mean_iat = iat.mean()
        mean_st = df[service_col].mean()
        
        # Rates per unit time
        lam = 1.0 / mean_iat if mean_iat > 0 else 0
        mu = 1.0 / mean_st if mean_st > 0 else 0
        
        print(f"Mean Inter-Arrival Time: {mean_iat:.4f}")
        print(f"Mean Service Time: {mean_st:.4f}")
        print(f"Calculated Lambda (Arrival Rate): {lam:.4f} customers/unit_time")
        print(f"Calculated Mu (Service Rate): {mu:.4f} customers/unit_time")
        
        return lam, mu, mean_iat, mean_st, len(df)
        
    except Exception as e:
        print(f"Error loading data: {e}")
        return None, None, None, None, None

def theoretical_mmc(lam, mu, c):
    """Calculates theoretical M/M/c metrics."""
    rho = lam / (c * mu)
    print(f"\n--- Theoretical M/M/{c} Analysis ---")
    print(f"Utilization (rho): {rho:.4f}")
    
    if rho >= 1:
        print("WARNING: System is unstable (rho >= 1). Queue will grow infinitely.")
        return None

    # Calculate P0
    sum_term = sum([(c * rho)**n / statistics.factorial(n) for n in range(c)])
    last_term = ((c * rho)**c / statistics.factorial(c)) * (1 / (1 - rho))
    p0 = 1 / (sum_term + last_term)
    
    # Calculate Lq (Avg length of queue)
    lq = (p0 * (c * rho)**c * rho) / (statistics.factorial(c) * (1 - rho)**2)
    
    # Calculate L (Avg number in system)
    l = lq + (lam / mu)
    
    # Calculate Wq (Avg wait in queue) using Little's Law: Lq = lambda * Wq
    wq = lq / lam
    
    # Calculate W (Avg time in system)
    w = wq + (1 / mu)
    
    results = {
        'rho': rho,
        'P0': p0,
        'Lq': lq,
        'L': l,
        'Wq': wq,
        'W': w
    }
    
    print(f"P0 (Prob empty): {p0:.4f}")
    print(f"Lq (Avg Queue Len): {lq:.4f}")
    print(f"Wq (Avg Wait in Queue): {wq:.4f}")
    print(f"L  (Avg in System): {l:.4f}")
    print(f"W  (Avg Time in System): {w:.4f}")
    
    return results

class NadraMegaCenter:
    def __init__(self, env, num_servers, mu):
        self.env = env
        self.server = simpy.Resource(env, capacity=num_servers)
        self.mu = mu
        # Metrics
        self.wait_times = []
        self.total_times = []
        self.queue_lengths = []
        self.system_lengths = [] # Need to sample this periodically

    def service(self, customer_id):
        # Service time is exponential
        yield self.env.timeout(random.expovariate(self.mu))

def customer_process(env, name, system):
    arrival_time = env.now
    
    # Request server
    with system.server.request() as request:
        yield request
        
        # Entered service
        wait = env.now - arrival_time
        system.wait_times.append(wait)
        
        # Determine service duration (stochastic)
        service_duration = random.expovariate(system.mu)
        yield env.timeout(service_duration)
        
        # Left system
        total_time = env.now - arrival_time
        system.total_times.append(total_time)

def setup(env, num_servers, lam, mu, max_customers):
    nadra = NadraMegaCenter(env, num_servers, mu)
    
    # Generate customers
    for i in range(max_customers):
        yield env.timeout(random.expovariate(lam))
        env.process(customer_process(env, f'Customer-{i}', nadra))

def monitor_system(env, system, sample_interval=1.0):
    """Monitors L and Lq periodically."""
    while True:
        # Lq = len(queue)
        # L = len(queue) + len(users in service)
        # simpy.Resource has .queue and .count (users in service)
        lq = len(system.server.queue)
        l = lq + system.server.count
        system.queue_lengths.append(lq)
        system.system_lengths.append(l)
        yield env.timeout(sample_interval)

def main():
    if not os.path.exists(FILE_PATH):
        print(f"File not found: {FILE_PATH}")
        return

    lam, mu, mean_iat, mean_st, data_count = load_data(FILE_PATH)
    
    if lam is None:
        return

    # Theoretical Check
    theo = theoretical_mmc(lam, mu, NUM_SERVERS)
    
    # Simulation
    # We simulate roughly the same number of customers to check fit, 
    # or a larger number for steady state. 
    # Let's do 5000 customers for better statistical convergence.
    SIM_CUSTOMERS = 5000
    
    print(f"\n--- Running Simulation (n={SIM_CUSTOMERS}) ---")
    
    env = simpy.Environment()
    nadra_system = NadraMegaCenter(env, NUM_SERVERS, mu)
    
    # Process generator
    # We create a custom generator logic instead of 'setup' to handle the object properly
    def generator():
        for i in range(SIM_CUSTOMERS):
            yield env.timeout(random.expovariate(lam))
            env.process(customer_process(env, f'Cust-{i}', nadra_system))
            
    gen_proc = env.process(generator())
    env.process(monitor_system(env, nadra_system))
    
    # Run until the generator finishes generating customers
    # Note: This might cut off density of the last customer, but for stationary stats it's fine.
    # Alternatively, we could wait for queue to empty, but that might take long if rho ~ 1.
    env.run(until=gen_proc)
    
    # Results
    avg_wq = statistics.mean(nadra_system.wait_times) if nadra_system.wait_times else 0
    avg_w = statistics.mean(nadra_system.total_times) if nadra_system.total_times else 0
    avg_lq = statistics.mean(nadra_system.queue_lengths) if nadra_system.queue_lengths else 0
    avg_l = statistics.mean(nadra_system.system_lengths) if nadra_system.system_lengths else 0
    
    print(f"\n--- Simulation Results ---")
    print(f"Lq (Avg Queue Len): {avg_lq:.4f}")
    print(f"Wq (Avg Wait in Queue): {avg_wq:.4f}")
    print(f"L  (Avg in System): {avg_l:.4f}")
    print(f"W  (Avg Time in System): {avg_w:.4f}")
    
    if theo:
        print("\n--- Comparison (Simulated vs Theoretical) ---")
        print(f"{'Metric':<10} | {'Theoretical':<12} | {'Simulated':<12} | {'Diff %':<10}")
        print("-" * 52)
        print(f"{'Lq':<10} | {theo['Lq']:<12.4f} | {avg_lq:<12.4f} | {abs(theo['Lq']-avg_lq)/theo['Lq']*100:.2f}%")
        print(f"{'Wq':<10} | {theo['Wq']:<12.4f} | {avg_wq:<12.4f} | {abs(theo['Wq']-avg_wq)/theo['Wq']*100:.2f}%")
        print(f"{'L':<10} | {theo['L']:<12.4f} | {avg_l:<12.4f} | {abs(theo['L']-avg_l)/theo['L']*100:.2f}%")
        print(f"{'W':<10} | {theo['W']:<12.4f} | {avg_w:<12.4f} | {abs(theo['W']-avg_w)/theo['W']*100:.2f}%")

if __name__ == "__main__":
    main()
