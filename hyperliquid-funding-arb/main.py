import requests
import pandas as pd
from tabulate import tabulate
from colorama import Fore, Style, init
import time
from datetime import datetime

# Initialize colorama
init(autoreset=True)

# Hyperliquid API Endpoint
API_URL = "https://api.hyperliquid.xyz/info"

def fetch_market_data():
    """Fetch all asset contexts (prices, funding, etc.) from Hyperliquid."""
    try:
        payload = {"type": "metaAndAssetCtxs"}
        response = requests.post(API_URL, json=payload, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"{Fore.RED}Error fetching data: {e}")
        return None

def process_data(data):
    """Process raw API data into a clean DataFrame with calculated metrics."""
    if not data:
        return pd.DataFrame()

    universe = data[0]['universe']  # Token metadata (name, decimals)
    asset_ctxs = data[1]            # Live market data (funding, price)

    rows = []
    
    for i, asset in enumerate(universe):
        ctx = asset_ctxs[i]
        
        token_name = asset['name']
        mark_price = float(ctx['markPx'])
        funding_rate_raw = float(ctx['funding']) # Raw funding rate per hour
        
        # Funding Rate calculations
        # Funding is usually quoted per 1h or 8h depending on exchange.
        # Hyperliquid funding is hourly.
        funding_rate_pct = funding_rate_raw * 100
        apr = funding_rate_pct * 24 * 365
        
        rows.append({
            "Token": token_name,
            "Price": mark_price,
            "Funding (1h %)": funding_rate_pct,
            "APR (%)": apr
        })

    df = pd.DataFrame(rows)
    
    # Calculate Statistical Z-Score for identifying outliers
    # (How extreme is this funding rate compared to the average?)
    mean_apr = df['APR (%)'].mean()
    std_apr = df['APR (%)'].std()
    
    if std_apr != 0:
        df['Z-Score'] = (df['APR (%)'] - mean_apr) / std_apr
    else:
        df['Z-Score'] = 0.0

    return df

def analyze_opportunities(df):
    """Filter and sort the DataFrame for the best opportunities."""
    if df.empty:
        return df

    # Sort by absolute APR (high positive OR high negative are both opportunities)
    # High Positive = Longs pay Shorts (Short opportunity)
    # High Negative = Shorts pay Longs (Long opportunity)
    df['Abs_APR'] = df['APR (%)'].abs()
    sorted_df = df.sort_values(by='Abs_APR', ascending=False)
    
    # Select top 10 opportunities
    top_opps = sorted_df.head(10).copy()
    
    return top_opps

def main():
    print(f"{Fore.CYAN}=== Hyperliquid Funding Rate AI Scanner ===")
    print(f"{Fore.CYAN}Scanning market data at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}...\n")

    raw_data = fetch_market_data()
    if not raw_data:
        return

    df = process_data(raw_data)
    
    if df.empty:
        print(f"{Fore.YELLOW}No data processed.")
        return

    top_opps = analyze_opportunities(df)

    # Format for display
    display_df = top_opps[['Token', 'Price', 'Funding (1h %)', 'APR (%)', 'Z-Score']].copy()
    
    # Add sentiment/recommendation based on Z-Score
    def get_signal(row):
        z = row['Z-Score']
        apr = row['APR (%)']
        
        if z > 2.0: return f"{Fore.RED}EXTREME SHORT (High Funding)"
        if z < -2.0: return f"{Fore.GREEN}EXTREME LONG (Neg Funding)"
        if apr > 50: return f"{Fore.YELLOW}Short Opportunity"
        if apr < -50: return f"{Fore.YELLOW}Long Opportunity"
        return "Neutral"

    display_df['Signal'] = display_df.apply(get_signal, axis=1)

    # Format numbers
    display_df['Price'] = display_df['Price'].apply(lambda x: f"${x:,.4f}")
    display_df['Funding (1h %)'] = display_df['Funding (1h %)'].apply(lambda x: f"{x:.4f}%")
    display_df['APR (%)'] = display_df['APR (%)'].apply(lambda x: f"{x:,.2f}%")
    display_df['Z-Score'] = display_df['Z-Score'].apply(lambda x: f"{x:.2f}")

    print(tabulate(display_df, headers='keys', tablefmt='grid', showindex=False))
    print(f"\n{Fore.GREEN}Scan Complete. {len(df)} assets analyzed.")
    print(f"{Fore.WHITE}Z-Score > 2.0 indicates a statistically significant outlier (2 standard deviations from mean).")

if __name__ == "__main__":
    main()
