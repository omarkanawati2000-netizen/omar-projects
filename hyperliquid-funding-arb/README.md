# Hyperliquid Funding Rate Scanner (AI-Ready)

## 🚀 The Idea
This tool automatically scans the **Hyperliquid** perpetual futures market for **extreme funding rates**. 

High funding rates often signal:
1.  **Arbitrage Opportunities:** Cash-and-carry trades (buy spot, short perp) or cross-exchange arb.
2.  **Market Sentiment:** Extreme bullish/bearish sentiment on specific assets.
3.  **Reversion Plays:** Funding rates tend to mean-revert; catching extremes can be a profitable mean-reversion strategy.

## 🛠️ The Prototype
This Python script:
- Fetches real-time funding rates for ALL Hyperliquid assets.
- Calculates the annualized percentage yield (APY) for funding.
- **AI/Statistical Layer:** Computes Z-Scores to identify statistically significant outliers (opportunities).
- Outputs a clean, sorted table of the best opportunities.

## 📦 Installation

1.  **Prerequisites:** Python 3.10+
2.  **Install Dependencies:**
    ```bash
    pip install requests pandas tabulate colorama
    ```

## 🏃‍♂️ Usage

Run the scanner:
```bash
python main.py
```

## 🤖 Next Steps (AI Integration)
To turn this into a full **AI Agent**:
- [ ] Connect a conceptual "Reasoning Loop" (LLM) to analyze *why* a funding rate is high (e.g., search Twitter/News for the token).
- [ ] Automate execution (e.g., "If funding > 100% APR, open a $100 short and hedge on spot").
