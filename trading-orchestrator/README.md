# Master Trading Orchestrator

A production-ready trading system that combines time decay and momentum strategies with unified risk management, signal processing, and comprehensive monitoring.

## 🚀 Features

### Core Capabilities
- **Multi-Strategy Coordination**: Seamlessly manage time decay and momentum strategies
- **Advanced Risk Management**: Portfolio-level position sizing, exposure limits, and correlation analysis
- **Intelligent Signal Processing**: Smart signal integration with conflict resolution
- **Unified Execution Engine**: Order management with slippage protection and retry logic
- **Real-time Performance Tracking**: Comprehensive analytics with strategy attribution

### Production-Ready Components
- **Web Dashboard**: Real-time monitoring and control interface
- **Error Handling**: Automatic recovery with intelligent escalation
- **Monitoring System**: Health checks, alerting, and performance metrics
- **Configuration Management**: Hot-reloadable config with risk presets
- **One-Click Deployment**: Automated setup and validation

## 📋 Quick Start

### 1. One-Click Deployment

```bash
# Clone or extract the trading orchestrator
cd trading_orchestrator

# Run deployment script
python deploy.py --environment development --config-preset moderate
```

### 2. Manual Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Run the system
python main.py
```

### 3. Access Dashboard

Open your browser and navigate to: `http://localhost:8080`

## ⚙️ Configuration

### Risk Management Presets

**Conservative**
- 2% max portfolio risk
- 0.5% max position size
- $500 max daily loss
- 5% max drawdown

**Moderate** (Default)
- 5% max portfolio risk
- 1% max position size
- $1000 max daily loss
- 10% max drawdown

**Aggressive**
- 10% max portfolio risk
- 2% max position size
- $2000 max daily loss
- 20% max drawdown

### Configuration Files

- `config/orchestrator_config.json`: Main configuration
- `config/logging.json`: Logging configuration
- `logs/`: System and strategy logs
- `data/`: Performance data and reports

## 🎯 Strategy Overview

### Time Decay Strategy
- Focuses on selling options with high time decay (theta)
- Targets 7-45 days to expiration
- Monitors theta, volume, and spreads
- 60% default allocation

### Momentum Strategy
- Identifies stocks with strong price momentum
- Uses 20-day lookback with volume confirmation
- RSI and moving average filters
- 40% default allocation

## 🛡️ Risk Management

### Portfolio Level Controls
- Maximum portfolio risk exposure
- Position size limits per trade
- Daily and weekly loss limits
- Maximum drawdown protection
- Correlation analysis between positions

### Real-time Monitoring
- Continuous risk utilization tracking
- Automatic position sizing
- Circuit breakers for component failures
- Emergency stop functionality

## 📊 Web Dashboard Features

### Real-time Overview
- System status and uptime
- Live P&L tracking
- Active positions summary
- Strategy performance metrics

### Control Interface
- Start/stop/pause system
- Enable/disable strategies
- Emergency stop button
- Real-time alerts and notifications

### Performance Analytics
- Total and daily returns
- Sharpe ratio calculation
- Win rate analysis
- Strategy attribution
- Drawdown monitoring

## 🔧 System Architecture

```
Master Trading Orchestrator
├── Strategy Layer
│   ├── Time Decay Strategy
│   ├── Momentum Strategy
│   └── Strategy Interface
├── Signal Processing
│   ├── Signal Integration
│   ├── Conflict Resolution
│   └── Priority Management
├── Risk Management
│   ├── Portfolio Risk Control
│   ├── Position Sizing
│   └── Correlation Analysis
├── Execution Engine
│   ├── Order Management
│   ├── Slippage Protection
│   └── Position Tracking
├── Performance Tracking
│   ├── Real-time Analytics
│   ├── Strategy Attribution
│   └── Report Generation
├── Monitoring System
│   ├── Health Checks
│   ├── Alert Management
│   └── System Metrics
└── Web Dashboard
    ├── Real-time UI
    ├── Control Interface
    └── API Endpoints
```

## 🚦 Startup Checklist

The system runs a comprehensive morning readiness check:

- ✅ Market connectivity test
- ✅ Risk limits validation
- ✅ Strategy initialization
- ✅ Portfolio synchronization
- ✅ Error recovery test

## 📈 API Endpoints

### System Status
- `GET /api/status` - Current system status
- `POST /api/control/{action}` - System control (start/stop/pause/resume)

### Trading Data
- `GET /api/positions` - Current positions
- `GET /api/metrics` - Performance metrics
- `GET /api/strategies` - Strategy status

### Monitoring
- `GET /api/errors` - Recent errors
- `GET /api/alerts` - Active alerts
- `WebSocket /ws/updates` - Real-time updates

## 🔒 Security Features

- Optional authentication for web dashboard
- Sensitive data masking in exports
- Error handling without data exposure
- Configuration validation

## 🐛 Error Handling

### Automatic Recovery
- Connection failures → Retry with backoff
- Component failures → Automatic restart
- Memory issues → System restart
- Data validation errors → Skip and log

### Escalation System
- Critical errors → Immediate escalation
- Consecutive failures → Threshold-based escalation
- Error rate monitoring → Automatic alerts

## 📝 Logging

### Log Levels
- **DEBUG**: Detailed development information
- **INFO**: General operational messages
- **WARNING**: Important notices
- **ERROR**: Error conditions
- **CRITICAL**: Critical system issues

### Log Files
- `logs/trading_system.log`: Main system log
- `logs/orchestrator.log`: Orchestrator-specific events
- `logs/strategies/`: Strategy-specific logs

## 🧪 Testing

```bash
# Run tests
pytest tests/

# Run with coverage
pytest --cov=src tests/

# Run specific test suite
pytest tests/test_risk_manager.py
```

## 📦 Dependencies

### Core Requirements
- Python 3.8+
- NumPy, Pandas
- AsyncIO support
- FastAPI for web interface

### Optional Features
- Interactive Brokers API (for live trading)
- Alpaca Trading API (for live trading)
- Email notifications
- Advanced plotting

## 🚀 Deployment Options

### Development
```bash
python deploy.py --environment development
```

### Production
```bash
python deploy.py --environment production --config-preset conservative
```

### Docker (Optional)
```bash
docker build -t trading-orchestrator .
docker run -p 8080:8080 trading-orchestrator
```

## 🔧 Customization

### Adding New Strategies
1. Inherit from `StrategyInterface`
2. Implement required methods
3. Register with orchestrator
4. Configure allocation

```python
class MyStrategy(StrategyInterface):
    async def get_signals(self):
        # Your strategy logic
        return signals
```

### Custom Risk Rules
1. Modify `RiskManager` class
2. Add new validation methods
3. Update configuration schema

### Dashboard Customization
1. Edit templates in `web_dashboard/templates/`
2. Customize CSS in `web_dashboard/static/css/`
3. Add JavaScript in `web_dashboard/static/js/`

## 📚 Documentation

- [Architecture Guide](docs/architecture.md)
- [Strategy Development](docs/strategies.md)
- [Risk Management](docs/risk_management.md)
- [API Reference](docs/api.md)
- [Deployment Guide](docs/deployment.md)

## ⚠️ Important Notes

### Demo Mode
- System starts in paper trading mode by default
- Uses simulated market data
- No real money at risk

### Live Trading Setup
1. Configure real broker credentials
2. Test thoroughly in paper mode
3. Start with small position sizes
4. Monitor continuously

### Risk Warnings
- Trading involves substantial risk
- Past performance doesn't guarantee future results
- Never risk more than you can afford to lose
- This software is for educational purposes

## 🤝 Support

### Getting Help
1. Check the logs in `logs/` directory
2. Review configuration in `config/`
3. Use the web dashboard for real-time status
4. Enable DEBUG logging for detailed information

### Common Issues
- Port 8080 already in use → Change port in config
- Permission errors → Run with appropriate permissions
- Import errors → Verify all dependencies installed
- Database issues → Check `data/` directory permissions

## 📄 License

This project is provided as-is for educational and demonstration purposes. Use at your own risk for live trading.

## 🙏 Acknowledgments

- Built with Python asyncio for high performance
- Uses FastAPI for modern web interface
- Incorporates professional trading system patterns
- Designed for scalability and maintainability

---

**Happy Trading! 📈**

*Remember: This is a sophisticated trading system. Take time to understand each component before deploying to live markets.*