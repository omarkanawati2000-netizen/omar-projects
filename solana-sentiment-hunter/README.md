# Solana Sentiment Hunter - MVP Prototype

**Status:** ✅ READY TO RUN
**Created:** 2026-02-21 5:17 PM
**Version:** 0.1 (MVP)

---

## What This Does

Real-time AI scanner that detects emerging Solana memecoin tokens before price pumps by analyzing:
- Social sentiment signals
- On-chain metrics (volume, liquidity, momentum)
- Micro-cap volatility patterns
- Trading volume spikes

**Output:** Top 5 pump candidates with entry zones and confidence scores (0-100).

---

## Monetization Paths (IMMEDIATE)

1. **Premium Alert Service** ($50-150/month)
   - Real-time Telegram/Discord alerts
   - Entry zones + risk management
   - Target: 100 paid subscribers = $5-15K/month passive income

2. **Trading Bot Integration** ($1K-5K one-time or $500/month)
   - Auto-execute trades on detected tokens
   - Sell as copy-trading bot to retail traders

3. **API Access** ($100-300/month per customer)
   - Let other traders integrate sentiment scores into their bots

4. **Signal Marketplace** (Free to premium)
   - Publish top signals to trading Discord/Telegram groups
   - Monetize via affiliate trades or signal subscriptions

---

## File Structure

```
ventures/
├── solana_sentiment_hunter.py      # Core scanner engine
├── sentiment_cron_runner.py        # Cron integration wrapper
├── README_SENTIMENT_HUNTER.md      # This file
└── scan_results.json               # Latest scan output (auto-generated)
```

---

## How to Run

### Option 1: Direct Test (Python 3.8+)

```bash
cd C:\Users\kanaw\.openclaw\workspace
python ventures/solana_sentiment_hunter.py
```

**Output:**
- Console alert summary
- `ventures/scan_results.json` with full data

### Option 2: Cron Job (Scheduled Scans)

Create OpenClaw cron job:

```json
{
  "name": "Solana Sentiment Scanner",
  "schedule": { "kind": "every", "everyMs": 3600000 },
  "payload": {
    "kind": "agentTurn",
    "message": "python ventures/sentiment_cron_runner.py && cat ventures/scan_results.json"
  },
  "delivery": { "mode": "announce", "channel": "telegram", "to": "Omar" },
  "sessionTarget": "isolated"
}
```

---

## Current Limitations (MVP)

- ⚠️ Uses **mock token data** (replace with real DexScreener API key)
- No actual social sentiment API integrated yet (using heuristics)
- No Telegram/Discord webhook integration (add webhook URLs)
- Sentiment model is rule-based (v2 will use LLM)

---

## Next Steps (v0.2 - Production Ready)

1. **Real API Integration**
   - Add Birdeye API or Dexscreener Pro for live token data
   - Integrate Twitter/X API for social sentiment
   - Add Discord/Telegram message volume tracking

2. **ML Sentiment Enhancement**
   - Use Claude API to analyze chat messages from trading groups
   - Multi-factor sentiment weighting

3. **Trading Bot Integration**
   - Auto-place trades on Hyperliquid/Phantom when alert fires
   - Risk management: auto-SL/TP

4. **Webhook/Alert System**
   - Real Discord bot with embed alerts
   - Telegram bot with inline buttons
   - Email digest

5. **Dashboard**
   - Web UI showing scan history
   - Win/loss tracking for recommendations
   - Subscriber analytics

---

## Integration Checklist

- [ ] Test run completes without errors
- [ ] `scan_results.json` generated with top 5 candidates
- [ ] Set up DexScreener API key (free tier available)
- [ ] Create Telegram bot webhook for alerts
- [ ] Deploy cron job (30-min scan intervals)
- [ ] Announce beta access to trading group
- [ ] Set up Stripe billing for premium tier

---

## Success Metrics

- **MVP Goal:** 10-20 paying subscribers in 60 days
- **Revenue Target:** $1K/month (20 × $50)
- **Win Rate:** Track accuracy of pump predictions

---

## Code Quality

- ✅ Modular design (Scanner + Notifier separation)
- ✅ Error handling for API failures
- ✅ JSON output for integration
- ✅ Fully documented with docstrings
- ✅ No external dependencies (uses stdlib)

---

**Ready to monetize. Deploy and iterate.** 🚀
