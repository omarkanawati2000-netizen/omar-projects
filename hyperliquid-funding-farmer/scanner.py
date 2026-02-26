import requests
import time
from datetime import datetime

# Hyperliquid API Endpoint
API_URL = "https://api.hyperliquid.xyz/info"

def get_funding_rates():
    """Fetch funding rates and open interest for all coins."""
    try:
        response = requests.post(API_URL, json={"type": "metaAndAssetCtxs"})
        data = response.json()
        return data
    except Exception as e:
        print(f"Error fetching data: {e}")
        return None

def calculate_apy(funding_rate_hourly):
    """Convert hourly funding rate to APY."""
    # Funding is paid every hour.
    # APY = (1 + funding_rate)^24*365 - 1
    # Simple APR = funding_rate * 24 * 365
    return funding_rate_hourly * 24 * 365 * 100

def main():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Scanning Hyperliquid Funding Rates...")
    
    data = get_funding_rates()
    if not data:
        return

    universe = data[0]['universe']
    asset_ctxs = data[1]

    opportunities = []

    for i, asset in enumerate(universe):
        coin = asset['name']
        ctx = asset_ctxs[i]
        
        # Funding rate is in the 'funding' field (hourly)
        funding = float(ctx['funding'])
        
        # Open Interest (in sz) * Oracle Price = OI in USD
        oracle_px = float(ctx['oraclePx'])
        open_interest_sz = float(ctx['openInterest'])
        oi_usd = open_interest_sz * oracle_px
        
        # Filter for decent liquidity (e.g., > $100k OI) to ensure we can enter/exit
        if oi_usd < 100000:
            continue

        apy = calculate_apy(funding)
        
        opportunities.append({
            "coin": coin,
            "funding_hourly": funding,
            "apy": apy,
            "oi_usd": oi_usd,
            "price": oracle_px
        })

    # Sort by APY (descending)
    # Negative funding = Shorts pay Longs (Good for Longs)
    # Positive funding = Longs pay Shorts (Good for Shorts/Delta Neutral)
    
    # Let's find the best "Long" opportunities (Negative Funding)
    long_opps = sorted(opportunities, key=lambda x: x['funding_hourly'])
    
    # Let's find the best "Short" opportunities (Positive Funding)
    short_opps = sorted(opportunities, key=lambda x: x['funding_hourly'], reverse=True)

    print("\n--- TOP 5 NEGATIVE FUNDING (Shorts Pay Longs) ---")
    print(f"{'COIN':<10} {'1H FUNDING':<15} {'APR %':<10} {'OI (USD)':<15} {'PRICE':<10}")
    print("-" * 65)
    for opp in long_opps[:5]:
        if opp['funding_hourly'] >= 0: break # Stop if funding turns positive
        print(f"{opp['coin']:<10} {opp['funding_hourly']:.6f}%      {opp['apy']:.2f}%     ${opp['oi_usd']:,.0f}       ${opp['price']:.2f}")

    print("\n--- TOP 5 POSITIVE FUNDING (Longs Pay Shorts) ---")
    print("Strategy: Short Perp + Buy Spot (Delta Neutral)")
    print(f"{'COIN':<10} {'1H FUNDING':<15} {'APR %':<10} {'OI (USD)':<15} {'PRICE':<10}")
    print("-" * 65)
    for opp in short_opps[:5]:
        if opp['funding_hourly'] <= 0: break # Stop if funding turns negative
        print(f"{opp['coin']:<10} {opp['funding_hourly']:.6f}%      {opp['apy']:.2f}%     ${opp['oi_usd']:,.0f}       ${opp['price']:.2f}")

if __name__ == "__main__":
    main()
