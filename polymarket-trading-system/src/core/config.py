"""
Configuration management for the Polymarket trading system
"""

import os
from typing import Optional, Dict, Any
from dataclasses import dataclass
from pathlib import Path

from loguru import logger


@dataclass
class PolymarketConfig:
    """Polymarket-specific configuration"""
    private_key: str
    funder_address: str
    chain_id: int = 137  # Polygon mainnet
    host: str = "https://clob.polymarket.com"
    gamma_host: str = "https://gamma-api.polymarket.com"


@dataclass
class RiskManagementConfig:
    """Risk management parameters"""
    max_portfolio_exposure: float = 10000.0  # USD
    max_position_size: float = 1000.0        # USD per position
    max_market_exposure: float = 2000.0      # USD per market
    min_liquidity_threshold: float = 5000.0  # USD minimum market liquidity
    max_spread_threshold: float = 0.05       # 5% maximum bid-ask spread
    position_size_method: str = "kelly"      # kelly, fixed, percentage


@dataclass
class TradingConfig:
    """Trading parameters"""
    default_slippage_tolerance: float = 0.01    # 1%
    min_edge_threshold: float = 0.02            # 2% minimum edge to trade
    time_to_resolution_buffer: int = 86400      # Close positions 24h before resolution
    max_concurrent_orders: int = 20             # Maximum open orders
    order_timeout: int = 300                    # Order timeout in seconds


@dataclass
class NewsConfig:
    """News and sentiment analysis configuration"""
    news_api_key: Optional[str] = None
    twitter_api_key: Optional[str] = None
    twitter_api_secret: Optional[str] = None
    twitter_access_token: Optional[str] = None
    twitter_access_secret: Optional[str] = None
    sentiment_threshold: float = 0.1            # Minimum sentiment score to act
    news_lookback_hours: int = 24               # Hours to look back for news


@dataclass
class DatabaseConfig:
    """Database configuration"""
    url: str = "sqlite:///polymarket_trading.db"
    redis_url: str = "redis://localhost:6379"


@dataclass
class MonitoringConfig:
    """Monitoring and alerting configuration"""
    discord_webhook_url: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    enable_alerts: bool = True
    performance_report_interval: int = 3600     # Seconds between performance reports


@dataclass
class StrategyConfig:
    """Strategy configuration"""
    enabled_strategies: list = None
    arbitrage_threshold: float = 0.03           # 3% minimum arbitrage opportunity
    volume_surge_multiplier: float = 2.0       # Volume surge detection multiplier
    time_decay_threshold: float = 0.05         # Time decay trading threshold
    statistical_confidence: float = 0.7        # Statistical model confidence threshold


class Config:
    """Main configuration class"""
    
    def __init__(self):
        self.polymarket = self._load_polymarket_config()
        self.risk_management = self._load_risk_management_config()
        self.trading = self._load_trading_config()
        self.news = self._load_news_config()
        self.database = self._load_database_config()
        self.monitoring = self._load_monitoring_config()
        self.strategy = self._load_strategy_config()
        
        self._validate_config()
    
    def _load_polymarket_config(self) -> PolymarketConfig:
        """Load Polymarket-specific configuration"""
        private_key = os.getenv("POLYMARKET_PRIVATE_KEY")
        if not private_key:
            raise ValueError("POLYMARKET_PRIVATE_KEY is required")
        
        funder_address = os.getenv("POLYMARKET_FUNDER_ADDRESS")
        if not funder_address:
            raise ValueError("POLYMARKET_FUNDER_ADDRESS is required")
        
        return PolymarketConfig(
            private_key=private_key,
            funder_address=funder_address,
            chain_id=int(os.getenv("POLYMARKET_CHAIN_ID", 137)),
            host=os.getenv("POLYMARKET_HOST", "https://clob.polymarket.com"),
            gamma_host=os.getenv("POLYMARKET_GAMMA_HOST", "https://gamma-api.polymarket.com")
        )
    
    def _load_risk_management_config(self) -> RiskManagementConfig:
        """Load risk management configuration"""
        return RiskManagementConfig(
            max_portfolio_exposure=float(os.getenv("MAX_PORTFOLIO_EXPOSURE", 10000.0)),
            max_position_size=float(os.getenv("MAX_POSITION_SIZE", 1000.0)),
            max_market_exposure=float(os.getenv("MAX_MARKET_EXPOSURE", 2000.0)),
            min_liquidity_threshold=float(os.getenv("MIN_LIQUIDITY_THRESHOLD", 5000.0)),
            max_spread_threshold=float(os.getenv("MAX_SPREAD_THRESHOLD", 0.05)),
            position_size_method=os.getenv("POSITION_SIZE_METHOD", "kelly")
        )
    
    def _load_trading_config(self) -> TradingConfig:
        """Load trading configuration"""
        return TradingConfig(
            default_slippage_tolerance=float(os.getenv("DEFAULT_SLIPPAGE_TOLERANCE", 0.01)),
            min_edge_threshold=float(os.getenv("MIN_EDGE_THRESHOLD", 0.02)),
            time_to_resolution_buffer=int(os.getenv("TIME_TO_RESOLUTION_BUFFER", 86400)),
            max_concurrent_orders=int(os.getenv("MAX_CONCURRENT_ORDERS", 20)),
            order_timeout=int(os.getenv("ORDER_TIMEOUT", 300))
        )
    
    def _load_news_config(self) -> NewsConfig:
        """Load news and sentiment configuration"""
        return NewsConfig(
            news_api_key=os.getenv("NEWS_API_KEY"),
            twitter_api_key=os.getenv("TWITTER_API_KEY"),
            twitter_api_secret=os.getenv("TWITTER_API_SECRET"),
            twitter_access_token=os.getenv("TWITTER_ACCESS_TOKEN"),
            twitter_access_secret=os.getenv("TWITTER_ACCESS_SECRET"),
            sentiment_threshold=float(os.getenv("SENTIMENT_THRESHOLD", 0.1)),
            news_lookback_hours=int(os.getenv("NEWS_LOOKBACK_HOURS", 24))
        )
    
    def _load_database_config(self) -> DatabaseConfig:
        """Load database configuration"""
        return DatabaseConfig(
            url=os.getenv("DATABASE_URL", "sqlite:///polymarket_trading.db"),
            redis_url=os.getenv("REDIS_URL", "redis://localhost:6379")
        )
    
    def _load_monitoring_config(self) -> MonitoringConfig:
        """Load monitoring configuration"""
        return MonitoringConfig(
            discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL"),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN"),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID"),
            enable_alerts=os.getenv("ENABLE_ALERTS", "true").lower() == "true",
            performance_report_interval=int(os.getenv("PERFORMANCE_REPORT_INTERVAL", 3600))
        )
    
    def _load_strategy_config(self) -> StrategyConfig:
        """Load strategy configuration"""
        enabled_strategies = os.getenv("ENABLED_STRATEGIES", "arbitrage,volume_analysis,news_sentiment,statistical,time_decay").split(",")
        
        return StrategyConfig(
            enabled_strategies=[s.strip() for s in enabled_strategies],
            arbitrage_threshold=float(os.getenv("ARBITRAGE_THRESHOLD", 0.03)),
            volume_surge_multiplier=float(os.getenv("VOLUME_SURGE_MULTIPLIER", 2.0)),
            time_decay_threshold=float(os.getenv("TIME_DECAY_THRESHOLD", 0.05)),
            statistical_confidence=float(os.getenv("STATISTICAL_CONFIDENCE", 0.7))
        )
    
    def _validate_config(self):
        """Validate configuration values"""
        # Validate private key format
        if not self.polymarket.private_key.startswith(('0x', '0X')):
            if len(self.polymarket.private_key) == 64:
                self.polymarket.private_key = '0x' + self.polymarket.private_key
            else:
                raise ValueError("Invalid private key format")
        
        # Validate risk management values
        if self.risk_management.max_position_size > self.risk_management.max_portfolio_exposure:
            raise ValueError("Max position size cannot exceed max portfolio exposure")
        
        if self.risk_management.max_market_exposure > self.risk_management.max_portfolio_exposure:
            raise ValueError("Max market exposure cannot exceed max portfolio exposure")
        
        # Validate trading values
        if self.trading.min_edge_threshold <= 0:
            raise ValueError("Min edge threshold must be positive")
        
        if self.trading.default_slippage_tolerance <= 0:
            raise ValueError("Slippage tolerance must be positive")
        
        logger.info("✅ Configuration validation passed")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return {
            "polymarket": {
                "funder_address": self.polymarket.funder_address,
                "chain_id": self.polymarket.chain_id,
                "host": self.polymarket.host,
                "gamma_host": self.polymarket.gamma_host
            },
            "risk_management": {
                "max_portfolio_exposure": self.risk_management.max_portfolio_exposure,
                "max_position_size": self.risk_management.max_position_size,
                "max_market_exposure": self.risk_management.max_market_exposure,
                "min_liquidity_threshold": self.risk_management.min_liquidity_threshold,
                "max_spread_threshold": self.risk_management.max_spread_threshold
            },
            "trading": {
                "default_slippage_tolerance": self.trading.default_slippage_tolerance,
                "min_edge_threshold": self.trading.min_edge_threshold,
                "time_to_resolution_buffer": self.trading.time_to_resolution_buffer,
                "max_concurrent_orders": self.trading.max_concurrent_orders
            },
            "strategy": {
                "enabled_strategies": self.strategy.enabled_strategies,
                "arbitrage_threshold": self.strategy.arbitrage_threshold,
                "volume_surge_multiplier": self.strategy.volume_surge_multiplier
            }
        }