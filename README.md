# NADRA Queue Simulator

A Streamlit-based discrete-event simulation tool designed to analyze and optimize customer flow at NADRA Mega Centers. This application uses `simpy` to simulate queue dynamics and compares the results against theoretical M/M/c queuing models.

## Features

- **Excel Data Integration**: Upload operational data (arrival and service times) directly from Excel files.
- **Automated Parameter Extraction**: Automatically detects relevant columns and computes arrival rates ($\lambda$) and service rates ($\mu$).
- **M/M/c Simulation**: Simulates an M/M/c queue (Markovian Arrival, Markovian Service, $c$ Servers) using the extracted parameters.
- **Interactive Configuration**: Adjust the number of servers and the number of customers to simulate via the sidebar.
- **Visual Analytics**:
  - Wait time distribution histograms (Plotly).
  - Queue length over time line charts (Plotly).
- **Theoretical Comparison**: Compares simulation results (Lq, Wq, etc.) with theoretical M/M/c formulas to validate the simulation and system stability.

## Installation

1.  **Clone the repository** (if applicable) or ensure you have the project files.
2.  **Install dependencies**:
    ```bash
    pip install streamlit pandas simpy plotly openpyxl
    ```

## Usage

1.  **Run the application**:
    ```bash
    streamlit run nadra_app.py
    ```
2.  **Upload Data**:
    - Use the sidebar file uploader to select your Excel file (e.g., `_Customer Service Operations...xlsx`).
    - The app attempts to auto-detect "Arrival Integer" and "Service Time" columns.
3.  **Configure Parameters**:
    - Set the **Number of Servers** (default: 3).
    - Set the **Simulation Size** (default: 5000 customers).
4.  **Run Simulation**:
    - Click "Run Simulation Now" to execute the discrete-event simulation.
5.  **Analyze Results**:
    - Review the "Data Analysis" metrics.
    - Examine the simulation charts.
    - Compare "Simulated" vs "Theoretical" values in the comparison table.

## Project Structure

- `nadra_app.py`: The main Streamlit web application containing the UI and simulation logic.
- `nadra_simulator.py`: A standalone CLI version of the simulator (useful for testing logic without the UI).
- `analyze_data.py`: Utility script for data analysis (if applicable).
- `_Customer Service Operations...xlsx`: Sample data file.

## Methodologies

- **M/M/c Queuing Model**: The system is modeled as a multi-server queue where arrivals follow a Poisson process (Exponential inter-arrival times) and service times are exponentially distributed.
- **SimPy**: Used for the discrete-event simulation engine.
- **Little's Law**: Used in theoretical calculations ($L = \lambda W$).
