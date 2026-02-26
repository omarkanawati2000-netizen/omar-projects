"""
Sample Trading Strategies - Example implementations for Time Decay and Momentum
Demonstrates how to implement the StrategyInterface for integration with the orchestrator
"""

import asyncio
import logging
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from strategy_interface import StrategyInterface, StrategySignal


@dataclass
class MarketData:
    """Simple market data structure for strategy calculations"""
    symbol: str
    price: float
    volume: int
    timestamp: datetime
    high: float = 0
    low: float = 0
    open: float = 0
    
    def __post_init__(self):
        if self.high == 0:
            self.high = self.price * 1.01
        if self.low == 0:
            self.low = self.price * 0.99
        if self.open == 0:
            self.open = self.price * 0.999


class TimeDecayStrategy(StrategyInterface):
    """
    Time Decay (Theta) Strategy
    Focuses on selling options with high time decay to capture theta premium
    """
    
    def __init__(self):
        super().__init__()
        self.name = "time_decay"
        self.logger = logging.getLogger('TimeDecayStrategy')
        
        # Strategy parameters
        self.theta_threshold = -0.05
        self.dte_min = 7
        self.dte_max = 45
        self.volume_min = 100
        self.spread_max = 0.05
        self.symbols = ["SPY", "QQQ", "IWM", "AAPL", "MSFT"]
        
        # State tracking
        self.market_data = {}
        self.option_chain_data = {}
        self.current_signals = []
        self.last_signal_time = None
        
        # Performance tracking
        self.signals_generated = 0
        self.successful_trades = 0
    
    async def initialize(self, config: Dict[str, Any], 
                        risk_callback: Optional[callable] = None,
                        execution_callback: Optional[callable] = None) -> bool:
        """Initialize the time decay strategy"""
        try:
            self.config = config
            self.risk_callback = risk_callback
            self.execution_callback = execution_callback
            
            # Update parameters from config
            self.theta_threshold = config.get('theta_threshold', self.theta_threshold)
            self.dte_min = config.get('dte_min', self.dte_min)
            self.dte_max = config.get('dte_max', self.dte_max)
            self.symbols = config.get('symbols', self.symbols)
            
            self._initialized = True
            self.logger.info(f"Time Decay Strategy initialized with {len(self.symbols)} symbols")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Time Decay Strategy: {e}")
            return False
    
    async def start(self) -> bool:
        """Start the strategy's main loop"""
        try:
            if not self._initialized:
                self.logger.error("Strategy not initialized")
                return False
            
            self._running = True
            self._paused = False
            
            # Start strategy loop
            asyncio.create_task(self._strategy_loop())
            
            self.logger.info("Time Decay Strategy started")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start Time Decay Strategy: {e}")
            return False
    
    async def stop(self) -> bool:
        """Stop the strategy"""
        try:
            self._running = False
            self.logger.info("Time Decay Strategy stopped")
            return True
            
        except Exception as e:
            self.logger.error(f"Error stopping Time Decay Strategy: {e}")
            return False
    
    async def pause(self):
        """Pause strategy execution"""
        self._paused = True
        self.logger.info("Time Decay Strategy paused")
    
    async def resume(self):
        """Resume strategy execution"""
        self._paused = False
        self.logger.info("Time Decay Strategy resumed")
    
    async def get_signals(self) -> List[StrategySignal]:
        """Get current trading signals"""
        return self.current_signals.copy()
    
    async def health_check(self) -> bool:
        """Perform health check"""
        try:
            # Check if we have recent market data
            if not self.market_data:
                return False
            
            # Check if strategy is generating signals periodically
            if (self.last_signal_time and 
                (datetime.now() - self.last_signal_time).total_seconds() > 3600):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return False
    
    def get_name(self) -> str:
        """Get strategy name"""
        return self.name
    
    def get_status(self) -> Dict[str, Any]:
        """Get current strategy status"""
        return {
            "name": self.name,
            "initialized": self._initialized,
            "running": self._running,
            "paused": self._paused,
            "signals_generated": self.signals_generated,
            "successful_trades": self.successful_trades,
            "symbols_tracked": len(self.market_data),
            "current_signals": len(self.current_signals),
            "last_signal_time": self.last_signal_time.isoformat() if self.last_signal_time else None
        }
    
    async def _strategy_loop(self):
        """Main strategy execution loop"""
        while self._running:
            try:
                if self._paused:
                    await asyncio.sleep(5)
                    continue
                
                # Update market data
                await self._update_market_data()
                
                # Scan for time decay opportunities
                await self._scan_time_decay_opportunities()
                
                # Clean up old signals
                self._cleanup_old_signals()
                
                # Sleep before next iteration
                await asyncio.sleep(30)  # Run every 30 seconds
                
            except Exception as e:
                self.logger.error(f"Error in strategy loop: {e}")
                await asyncio.sleep(60)
    
    async def _update_market_data(self):
        """Update market data for tracked symbols"""
        try:
            for symbol in self.symbols:
                # Simulate market data fetch
                price = self._get_simulated_price(symbol)
                volume = np.random.randint(1000, 10000)
                
                self.market_data[symbol] = MarketData(
                    symbol=symbol,
                    price=price,
                    volume=volume,
                    timestamp=datetime.now()
                )
                
        except Exception as e:
            self.logger.error(f"Error updating market data: {e}")
    
    def _get_simulated_price(self, symbol: str) -> float:
        """Get simulated price for symbol (replace with real data feed)"""
        base_prices = {
            'SPY': 400.0,
            'QQQ': 350.0,
            'IWM': 180.0,
            'AAPL': 175.0,
            'MSFT': 380.0,
            'GOOGL': 2800.0,
            'AMZN': 3200.0,
            'TSLA': 250.0
        }
        
        base_price = base_prices.get(symbol, 100.0)
        
        # Add some random movement
        change_pct = np.random.normal(0, 0.01)  # 1% daily volatility
        return base_price * (1 + change_pct)
    
    async def _scan_time_decay_opportunities(self):
        """Scan for time decay trading opportunities"""
        try:
            new_signals = []
            
            for symbol in self.symbols:
                if symbol not in self.market_data:
                    continue
                
                # Simulate option chain analysis
                opportunities = await self._analyze_option_chain(symbol)
                
                for opportunity in opportunities:
                    signal = self._create_time_decay_signal(symbol, opportunity)
                    if signal and self.validate_signal(signal):
                        new_signals.append(signal)
            
            # Update current signals
            self.current_signals = new_signals
            
            if new_signals:
                self.signals_generated += len(new_signals)
                self.last_signal_time = datetime.now()
                self.logger.info(f"Generated {len(new_signals)} time decay signals")
            
        except Exception as e:
            self.logger.error(f"Error scanning time decay opportunities: {e}")
    
    async def _analyze_option_chain(self, symbol: str) -> List[Dict[str, Any]]:
        """Analyze option chain for time decay opportunities"""
        opportunities = []
        
        try:
            market_data = self.market_data[symbol]
            current_price = market_data.price
            
            # Simulate option chain data
            for days_to_expiry in range(self.dte_min, self.dte_max + 1, 7):
                for strike_offset in [-0.05, -0.02, 0.02, 0.05]:  # Strike prices around current
                    strike_price = current_price * (1 + strike_offset)
                    
                    # Simulate option Greeks
                    theta = self._simulate_theta(days_to_expiry, strike_offset)
                    delta = self._simulate_delta(strike_offset)
                    iv = self._simulate_iv()
                    
                    # Check if meets theta threshold
                    if theta < self.theta_threshold:
                        opportunities.append({
                            'strike_price': strike_price,
                            'days_to_expiry': days_to_expiry,
                            'theta': theta,
                            'delta': delta,
                            'implied_volatility': iv,
                            'option_type': 'put' if strike_offset < 0 else 'call'
                        })
            
            return opportunities[:5]  # Limit to top 5 opportunities
            
        except Exception as e:
            self.logger.error(f"Error analyzing option chain for {symbol}: {e}")
            return []
    
    def _simulate_theta(self, days_to_expiry: int, strike_offset: float) -> float:
        """Simulate option theta (time decay)"""
        # Simplified theta calculation
        time_factor = 1 / max(days_to_expiry, 1)
        moneyness_factor = 1 - abs(strike_offset) * 2
        
        return -0.02 * time_factor * moneyness_factor * np.random.uniform(0.5, 1.5)
    
    def _simulate_delta(self, strike_offset: float) -> float:
        """Simulate option delta"""
        if strike_offset < 0:  # Put option
            return -0.3 + strike_offset
        else:  # Call option
            return 0.3 + strike_offset
    
    def _simulate_iv(self) -> float:
        """Simulate implied volatility"""
        return np.random.uniform(0.15, 0.35)  # 15% to 35% IV
    
    def _create_time_decay_signal(self, symbol: str, opportunity: Dict[str, Any]) -> Optional[StrategySignal]:
        """Create a time decay trading signal"""
        try:
            # Calculate signal strength based on theta and other factors
            theta_strength = abs(opportunity['theta']) / 0.1  # Normalize theta
            time_strength = 1.0 - (opportunity['days_to_expiry'] - self.dte_min) / (self.dte_max - self.dte_min)
            
            signal_strength = min(0.95, (theta_strength + time_strength) / 2)
            
            # Calculate confidence based on market conditions
            confidence = np.random.uniform(0.6, 0.9)  # Simulate confidence calculation
            
            # Calculate risk score
            risk_score = abs(opportunity['delta']) * 0.5 + opportunity['implied_volatility']
            risk_score = min(0.95, risk_score)
            
            signal = StrategySignal(
                symbol=symbol,
                side="sell",  # Selling options for time decay
                strength=signal_strength,
                confidence=confidence,
                price=self.market_data[symbol].price,
                order_type="limit",
                risk_score=risk_score,
                metadata={
                    "strategy_type": "time_decay",
                    "strike_price": opportunity['strike_price'],
                    "days_to_expiry": opportunity['days_to_expiry'],
                    "theta": opportunity['theta'],
                    "delta": opportunity['delta'],
                    "implied_volatility": opportunity['implied_volatility'],
                    "option_type": opportunity['option_type']
                }
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Error creating time decay signal: {e}")
            return None
    
    def _cleanup_old_signals(self):
        """Remove old or expired signals"""
        current_time = datetime.now()
        
        # Remove signals older than 5 minutes
        self.current_signals = [
            signal for signal in self.current_signals
            if (current_time - signal.metadata.get('created_at', current_time)).total_seconds() < 300
        ]


class MomentumStrategy(StrategyInterface):
    """
    Momentum Strategy
    Identifies and trades stocks with strong price momentum and volume confirmation
    """
    
    def __init__(self):
        super().__init__()
        self.name = "momentum"
        self.logger = logging.getLogger('MomentumStrategy')
        
        # Strategy parameters
        self.lookback_days = 20
        self.momentum_threshold = 0.02
        self.volume_ratio_min = 1.2
        self.rsi_oversold = 30
        self.rsi_overbought = 70
        self.symbols = ["SPY", "QQQ", "IWM", "XLF", "XLE"]
        
        # State tracking
        self.price_history = {}
        self.volume_history = {}
        self.current_signals = []
        self.last_signal_time = None
        
        # Technical indicators
        self.rsi_values = {}
        self.moving_averages = {}
        
        # Performance tracking
        self.signals_generated = 0
        self.successful_trades = 0
    
    async def initialize(self, config: Dict[str, Any], 
                        risk_callback: Optional[callable] = None,
                        execution_callback: Optional[callable] = None) -> bool:
        """Initialize the momentum strategy"""
        try:
            self.config = config
            self.risk_callback = risk_callback
            self.execution_callback = execution_callback
            
            # Update parameters from config
            self.lookback_days = config.get('lookback_days', self.lookback_days)
            self.momentum_threshold = config.get('momentum_threshold', self.momentum_threshold)
            self.symbols = config.get('symbols', self.symbols)
            
            # Initialize price history
            await self._initialize_price_history()
            
            self._initialized = True
            self.logger.info(f"Momentum Strategy initialized with {len(self.symbols)} symbols")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Momentum Strategy: {e}")
            return False
    
    async def start(self) -> bool:
        """Start the strategy's main loop"""
        try:
            if not self._initialized:
                self.logger.error("Strategy not initialized")
                return False
            
            self._running = True
            self._paused = False
            
            # Start strategy loop
            asyncio.create_task(self._strategy_loop())
            
            self.logger.info("Momentum Strategy started")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start Momentum Strategy: {e}")
            return False
    
    async def stop(self) -> bool:
        """Stop the strategy"""
        try:
            self._running = False
            self.logger.info("Momentum Strategy stopped")
            return True
            
        except Exception as e:
            self.logger.error(f"Error stopping Momentum Strategy: {e}")
            return False
    
    async def pause(self):
        """Pause strategy execution"""
        self._paused = True
        self.logger.info("Momentum Strategy paused")
    
    async def resume(self):
        """Resume strategy execution"""
        self._paused = False
        self.logger.info("Momentum Strategy resumed")
    
    async def get_signals(self) -> List[StrategySignal]:
        """Get current trading signals"""
        return self.current_signals.copy()
    
    async def health_check(self) -> bool:
        """Perform health check"""
        try:
            # Check if we have sufficient price history
            for symbol in self.symbols:
                if symbol not in self.price_history or len(self.price_history[symbol]) < 10:
                    return False
            
            # Check if strategy is generating signals periodically
            if (self.last_signal_time and 
                (datetime.now() - self.last_signal_time).total_seconds() > 3600):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return False
    
    def get_name(self) -> str:
        """Get strategy name"""
        return self.name
    
    def get_status(self) -> Dict[str, Any]:
        """Get current strategy status"""
        return {
            "name": self.name,
            "initialized": self._initialized,
            "running": self._running,
            "paused": self._paused,
            "signals_generated": self.signals_generated,
            "successful_trades": self.successful_trades,
            "symbols_tracked": len(self.price_history),
            "current_signals": len(self.current_signals),
            "last_signal_time": self.last_signal_time.isoformat() if self.last_signal_time else None
        }
    
    async def _initialize_price_history(self):
        """Initialize price history for all symbols"""
        try:
            for symbol in self.symbols:
                # Simulate historical price data
                prices = []
                volumes = []
                base_price = self._get_base_price(symbol)
                
                for i in range(self.lookback_days + 10):
                    # Generate realistic price movement
                    if i == 0:
                        price = base_price
                    else:
                        change = np.random.normal(0, 0.02)  # 2% daily volatility
                        price = prices[-1] * (1 + change)
                    
                    prices.append(price)
                    volumes.append(np.random.randint(100000, 1000000))
                
                self.price_history[symbol] = prices
                self.volume_history[symbol] = volumes
                
        except Exception as e:
            self.logger.error(f"Error initializing price history: {e}")
    
    def _get_base_price(self, symbol: str) -> float:
        """Get base price for symbol"""
        base_prices = {
            'SPY': 400.0,
            'QQQ': 350.0,
            'IWM': 180.0,
            'XLF': 35.0,
            'XLE': 80.0,
            'XLK': 150.0,
            'XLV': 120.0,
            'XLI': 100.0
        }
        return base_prices.get(symbol, 100.0)
    
    async def _strategy_loop(self):
        """Main strategy execution loop"""
        while self._running:
            try:
                if self._paused:
                    await asyncio.sleep(5)
                    continue
                
                # Update price data
                await self._update_price_data()
                
                # Calculate technical indicators
                await self._calculate_indicators()
                
                # Scan for momentum opportunities
                await self._scan_momentum_opportunities()
                
                # Clean up old signals
                self._cleanup_old_signals()
                
                # Sleep before next iteration
                await asyncio.sleep(60)  # Run every minute
                
            except Exception as e:
                self.logger.error(f"Error in strategy loop: {e}")
                await asyncio.sleep(120)
    
    async def _update_price_data(self):
        """Update price data for all symbols"""
        try:
            for symbol in self.symbols:
                if symbol not in self.price_history:
                    self.price_history[symbol] = []
                    self.volume_history[symbol] = []
                
                # Simulate new price data
                if self.price_history[symbol]:
                    last_price = self.price_history[symbol][-1]
                    change = np.random.normal(0, 0.005)  # 0.5% intraday movement
                    new_price = last_price * (1 + change)
                else:
                    new_price = self._get_base_price(symbol)
                
                new_volume = np.random.randint(50000, 500000)
                
                # Add new data and maintain lookback window
                self.price_history[symbol].append(new_price)
                self.volume_history[symbol].append(new_volume)
                
                # Keep only required history
                max_history = self.lookback_days + 20
                if len(self.price_history[symbol]) > max_history:
                    self.price_history[symbol] = self.price_history[symbol][-max_history:]
                    self.volume_history[symbol] = self.volume_history[symbol][-max_history:]
                
        except Exception as e:
            self.logger.error(f"Error updating price data: {e}")
    
    async def _calculate_indicators(self):
        """Calculate technical indicators for all symbols"""
        try:
            for symbol in self.symbols:
                if len(self.price_history[symbol]) < self.lookback_days:
                    continue
                
                prices = np.array(self.price_history[symbol])
                volumes = np.array(self.volume_history[symbol])
                
                # Calculate RSI
                self.rsi_values[symbol] = self._calculate_rsi(prices)
                
                # Calculate moving averages
                self.moving_averages[symbol] = {
                    'sma_10': np.mean(prices[-10:]),
                    'sma_20': np.mean(prices[-20:]),
                    'ema_10': self._calculate_ema(prices, 10),
                    'ema_20': self._calculate_ema(prices, 20)
                }
                
        except Exception as e:
            self.logger.error(f"Error calculating indicators: {e}")
    
    def _calculate_rsi(self, prices: np.ndarray, period: int = 14) -> float:
        """Calculate Relative Strength Index"""
        try:
            if len(prices) < period + 1:
                return 50.0
            
            deltas = np.diff(prices)
            gains = np.where(deltas > 0, deltas, 0)
            losses = np.where(deltas < 0, -deltas, 0)
            
            avg_gain = np.mean(gains[-period:])
            avg_loss = np.mean(losses[-period:])
            
            if avg_loss == 0:
                return 100.0
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return rsi
            
        except Exception as e:
            self.logger.error(f"Error calculating RSI: {e}")
            return 50.0
    
    def _calculate_ema(self, prices: np.ndarray, period: int) -> float:
        """Calculate Exponential Moving Average"""
        try:
            if len(prices) < period:
                return np.mean(prices)
            
            alpha = 2 / (period + 1)
            ema = prices[0]
            
            for price in prices[1:]:
                ema = alpha * price + (1 - alpha) * ema
            
            return ema
            
        except Exception as e:
            self.logger.error(f"Error calculating EMA: {e}")
            return np.mean(prices) if len(prices) > 0 else 0.0
    
    async def _scan_momentum_opportunities(self):
        """Scan for momentum trading opportunities"""
        try:
            new_signals = []
            
            for symbol in self.symbols:
                if (symbol not in self.price_history or 
                    len(self.price_history[symbol]) < self.lookback_days):
                    continue
                
                signal = await self._analyze_momentum(symbol)
                if signal and self.validate_signal(signal):
                    new_signals.append(signal)
            
            # Update current signals
            self.current_signals = new_signals
            
            if new_signals:
                self.signals_generated += len(new_signals)
                self.last_signal_time = datetime.now()
                self.logger.info(f"Generated {len(new_signals)} momentum signals")
            
        except Exception as e:
            self.logger.error(f"Error scanning momentum opportunities: {e}")
    
    async def _analyze_momentum(self, symbol: str) -> Optional[StrategySignal]:
        """Analyze momentum for a specific symbol"""
        try:
            prices = np.array(self.price_history[symbol])
            volumes = np.array(self.volume_history[symbol])
            current_price = prices[-1]
            
            # Calculate momentum indicators
            price_change = (current_price - prices[-self.lookback_days]) / prices[-self.lookback_days]
            volume_ratio = np.mean(volumes[-5:]) / np.mean(volumes[-20:-5])
            
            rsi = self.rsi_values.get(symbol, 50)
            ma_data = self.moving_averages.get(symbol, {})
            
            # Determine signal direction and strength
            signal_side = None
            signal_strength = 0.0
            
            # Bullish momentum conditions
            if (price_change > self.momentum_threshold and
                volume_ratio > self.volume_ratio_min and
                rsi < self.rsi_overbought and
                current_price > ma_data.get('ema_20', current_price)):
                
                signal_side = "buy"
                signal_strength = min(0.95, abs(price_change) * 10 + (volume_ratio - 1) * 0.5)
            
            # Bearish momentum conditions
            elif (price_change < -self.momentum_threshold and
                  volume_ratio > self.volume_ratio_min and
                  rsi > self.rsi_oversold and
                  current_price < ma_data.get('ema_20', current_price)):
                
                signal_side = "sell"
                signal_strength = min(0.95, abs(price_change) * 10 + (volume_ratio - 1) * 0.5)
            
            if not signal_side:
                return None
            
            # Calculate confidence and risk
            confidence = min(0.9, signal_strength * 0.8 + 0.1)
            risk_score = max(0.1, 1.0 - signal_strength)
            
            signal = StrategySignal(
                symbol=symbol,
                side=signal_side,
                strength=signal_strength,
                confidence=confidence,
                price=current_price,
                order_type="market",
                risk_score=risk_score,
                metadata={
                    "strategy_type": "momentum",
                    "price_change": price_change,
                    "volume_ratio": volume_ratio,
                    "rsi": rsi,
                    "momentum_score": price_change,
                    "created_at": datetime.now()
                }
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Error analyzing momentum for {symbol}: {e}")
            return None
    
    def _cleanup_old_signals(self):
        """Remove old or expired signals"""
        current_time = datetime.now()
        
        # Remove signals older than 10 minutes
        self.current_signals = [
            signal for signal in self.current_signals
            if (current_time - signal.metadata.get('created_at', current_time)).total_seconds() < 600
        ]