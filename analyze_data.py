import pandas as pd

file_path = '/home/shaffan/Downloads/Nadra Data/_Customer Service Operations at NADRA Mega Center – Nazimabad.xlsx'
try:
    df = pd.read_excel(file_path)
    print("Columns:", df.columns.tolist())
    print("\nFirst 5 rows:")
    print(df.head())
    print("\nInfo:")
    print(df.info())
    
    # Try to identify Arrival and Service columns
    # Assuming typical names, but we will see
except Exception as e:
    print(f"Error reading file: {e}")
