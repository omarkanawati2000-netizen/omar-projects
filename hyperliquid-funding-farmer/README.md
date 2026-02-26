# Hyperliquid Funding Rate Scanner (MVP)

**Goal:** Identify high-yield "Cash & Carry" or "Funding Arb" opportunities on Hyperliquid.

## How to Run
```bash
python scanner.py
```

## Strategy Guide

### 1. Negative Funding (Top Section)
- **Scenario:** Shorts are paying Longs.
- **Why:** The perp price is lower than spot price (backwardation).
- **The Play:** **LONG Perp + SHORT Spot** (if you can short spot elsewhere) OR just **LONG Perp** if you are bullish.
- **Risk:** High (Directional risk on the Long unless hedged).

### 2. Positive Funding (Bottom Section)
- **Scenario:** Longs are paying Shorts.
- **Why:** The perp price is higher than spot price (contango).
- **The Play:** **SHORT Perp + BUY Spot**.
- **Yield:** You collect the funding rate every hour while holding a delta-neutral position (your Spot Long cancels out your Perp Short).
- **Risk:** Low (Delta Neutral). Execution risk on entry/exit slippage.

## Next Steps
- This script just *finds* the opportunities.
- To *automate* the trading, we need to add:
  - Wallet connection (private key).
  - Execution logic (place limit orders on both sides).
  - Monitoring logic (rebalance if funding flips).
