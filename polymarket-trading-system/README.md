# Polymarket Automated Trading System

A comprehensive automated trading system for Polymarket prediction markets with advanced strategies, risk management, and analytics.

## Features

### 🔌 **Polymarket API Integration**
- Market data collection (events, odds, volume, liquidity)
- Order placement and position management 
- USDC balance and P&L tracking on Polygon
- Real-time WebSocket feeds

### 🧠 **Trading Strategies**
- **Arbitrage Detection:** Find mispriced events vs external data sources
- **Volume/Liquidity Analysis:** Trade on low-volume markets with edge
- **News Sentiment Trading:** Real-time news analysis for event outcomes
- **Statistical Models:** Historical accuracy analysis for recurring event types
- **Time Decay Trading:** Events approaching resolution with clear trends

### 📊 **Market Analysis Tools**
- Event category performance tracking (Politics/Sports/Crypto/Economics)
- Probability assessment vs market pricing
- Liquidity and slippage analysis
- Historical market accuracy patterns
- Volume surge detection

### 🛡️ **Risk Management**
- Position sizing based on confidence levels
- Portfolio diversification across event types
- Maximum exposure per market/category
- Time-based position management (close before resolution)
- Correlation analysis between markets

### 🚀 **Smart Features**
- Auto-discovery of new high-volume markets
- Whale/smart money tracking (large position alerts)
- Resolution timeline monitoring
- Automated profit-taking and loss-cutting
- Cross-platform arbitrage opportunities

### 🔄 **Integration**
- Works alongside SMC/ICT crypto system
- Shared trade journal and performance tracking
- Combined portfolio risk management
- Unified reporting and analytics

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

3. **Run the system:**
   ```bash
   python main.py
   ```

## Target Performance
- **Monthly Returns:** 5-15%
- **Risk Profile:** Lower volatility than crypto leverage trading
- **Focus:** High volume markets with clear resolution criteria
- **Edge Sources:** Information asymmetries and statistical models

## Documentation
- [Configuration Guide](docs/configuration.md)
- [Trading Strategies](docs/strategies.md)
- [Risk Management](docs/risk_management.md)
- [API Reference](docs/api_reference.md)