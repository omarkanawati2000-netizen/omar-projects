"""
Risk Manager - Comprehensive risk management engine for portfolio-level controls
Handles position sizing, exposure limits, correlation checks, and drawdown monitoring
"""

import asyncio
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from dataclasses import dataclass
from collections import defaultdict
import math


@dataclass
class RiskMetrics:
    portfolio_value: float
    total_exposure: float
    risk_utilization: float
    var_1day: float
    max_drawdown: float
    correlation_risk: float
    leverage: float
    position_count: int


@dataclass
class PositionRisk:
    symbol: str
    quantity: float
    market_value: float
    risk_amount: float
    beta: float
    correlation_score: float
    var_contribution: float


class RiskManager:
    """
    Advanced risk management system with portfolio-level controls,
    real-time monitoring, and adaptive risk sizing.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger('RiskManager')
        self.config = config
        
        # Risk limits from config
        self.max_portfolio_risk = config.get('max_portfolio_risk', 0.05)
        self.max_position_size = config.get('max_position_size', 0.01)
        self.max_daily_loss = config.get('max_daily_loss', 1000.0)
        self.max_weekly_loss = config.get('max_weekly_loss', 4000.0)
        self.max_drawdown = config.get('max_drawdown', 0.10)
        self.position_limit = config.get('position_limit', 10)
        self.correlation_limit = config.get('correlation_limit', 0.7)
        self.leverage_limit = config.get('leverage_limit', 2.0)
        
        # Risk tracking
        self.positions: Dict[str, PositionRisk] = {}
        self.daily_pnl_history = []
        self.portfolio_value_history = []
        self.risk_metrics_cache = None
        self.last_update = None
        
        # Correlation matrix for risk assessment
        self.correlation_matrix = {}
        self.beta_cache = {}
        
        # Emergency stops
        self.emergency_stop_triggered = False
        self.risk_breach_count = 0
        
    async def start(self):
        """Initialize the risk manager"""
        try:
            await self._initialize_risk_models()
            self.logger.info("Risk Manager started successfully")
        except Exception as e:
            self.logger.error(f"Failed to start Risk Manager: {e}")
            raise
    
    async def stop(self):
        """Cleanup risk manager resources"""
        self.logger.info("Risk Manager stopped")
    
    async def _initialize_risk_models(self):
        """Initialize risk models and historical data"""
        # Load historical correlation data
        await self._update_correlation_matrix()
        
        # Initialize beta calculations
        await self._update_beta_cache()
        
        self.logger.info("Risk models initialized")
    
    async def check_portfolio_risk(self, signal: Dict[str, Any]) -> bool:
        """
        Comprehensive portfolio risk check before allowing a trade
        Returns True if trade is approved, False if rejected
        """
        try:
            # Emergency stop check
            if self.emergency_stop_triggered:
                self.logger.warning("Emergency stop active - rejecting all trades")
                return False
            
            # Calculate proposed position metrics
            proposed_position = await self._calculate_proposed_position(signal)
            
            # Check individual position size limit
            if not self._check_position_size_limit(proposed_position):
                self.logger.warning(f"Position size limit exceeded for {signal['symbol']}")
                return False
            
            # Check portfolio risk limit
            if not await self._check_portfolio_risk_limit(proposed_position):
                self.logger.warning("Portfolio risk limit exceeded")
                return False
            
            # Check correlation limit
            if not await self._check_correlation_limit(proposed_position):
                self.logger.warning("Correlation limit exceeded")
                return False
            
            # Check daily/weekly loss limits
            if not self._check_loss_limits():
                self.logger.warning("Daily/weekly loss limits exceeded")
                return False
            
            # Check position count limit
            if not self._check_position_count_limit(signal):
                self.logger.warning("Position count limit exceeded")
                return False
            
            # Check leverage limit
            if not await self._check_leverage_limit(proposed_position):
                self.logger.warning("Leverage limit exceeded")
                return False
            
            # Check drawdown limit
            if not self._check_drawdown_limit():
                self.logger.warning("Maximum drawdown limit exceeded")
                return False
            
            # All checks passed
            return True
            
        except Exception as e:
            self.logger.error(f"Error in portfolio risk check: {e}")
            return False
    
    def calculate_position_size(self, signal: Dict[str, Any], allocation_pct: float) -> float:
        """
        Calculate optimal position size based on risk management rules
        and strategy allocation percentage
        """
        try:
            # Get current portfolio value
            portfolio_value = self._get_current_portfolio_value()
            
            # Calculate base position size from allocation
            base_size = portfolio_value * (allocation_pct / 100.0)
            
            # Apply position size limit
            max_position_value = portfolio_value * self.max_position_size
            position_value = min(base_size, max_position_value)
            
            # Get current price for the symbol
            current_price = signal.get('price', 0)
            if current_price <= 0:
                self.logger.error(f"Invalid price for {signal['symbol']}: {current_price}")
                return 0
            
            # Calculate quantity
            quantity = position_value / current_price
            
            # Apply risk-based sizing adjustments
            risk_multiplier = self._calculate_risk_multiplier(signal)
            adjusted_quantity = quantity * risk_multiplier
            
            # Ensure minimum viable position size
            min_quantity = signal.get('min_quantity', 1)
            final_quantity = max(adjusted_quantity, min_quantity)
            
            self.logger.info(f"Position size calculated for {signal['symbol']}: {final_quantity:.2f}")
            
            return final_quantity
            
        except Exception as e:
            self.logger.error(f"Error calculating position size: {e}")
            return 0
    
    def _calculate_risk_multiplier(self, signal: Dict[str, Any]) -> float:
        """Calculate risk-based position sizing multiplier"""
        try:
            # Base multiplier
            multiplier = 1.0
            
            # Adjust based on signal strength
            signal_strength = signal.get('strength', 0.5)
            multiplier *= (0.5 + signal_strength)  # Range: 0.5 to 1.5
            
            # Adjust based on volatility
            volatility = signal.get('volatility', 0.2)
            if volatility > 0.3:  # High volatility
                multiplier *= 0.7
            elif volatility < 0.1:  # Low volatility
                multiplier *= 1.2
            
            # Adjust based on current portfolio risk utilization
            risk_utilization = self.get_risk_utilization()
            if risk_utilization > 0.8:  # High risk utilization
                multiplier *= 0.6
            elif risk_utilization < 0.3:  # Low risk utilization
                multiplier *= 1.3
            
            # Adjust based on market conditions
            market_stress = signal.get('market_stress', 0.5)
            if market_stress > 0.7:  # High market stress
                multiplier *= 0.5
            
            # Ensure reasonable bounds
            return max(0.1, min(multiplier, 2.0))
            
        except Exception as e:
            self.logger.error(f"Error calculating risk multiplier: {e}")
            return 0.5
    
    async def _calculate_proposed_position(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate metrics for a proposed position"""
        symbol = signal['symbol']
        price = signal.get('price', 0)
        
        # Calculate position size
        allocation_pct = signal.get('allocation', 5.0)
        quantity = self.calculate_position_size(signal, allocation_pct)
        market_value = quantity * price
        
        # Estimate risk amount (could be stop loss distance, VaR, etc.)
        risk_pct = signal.get('risk_pct', 0.02)  # Default 2% risk
        risk_amount = market_value * risk_pct
        
        # Get beta and correlation
        beta = await self._get_beta(symbol)
        correlation_score = await self._calculate_position_correlation(symbol)
        
        # Calculate VaR contribution
        var_contribution = self._calculate_var_contribution(market_value, beta, correlation_score)
        
        return {
            'symbol': symbol,
            'quantity': quantity,
            'market_value': market_value,
            'risk_amount': risk_amount,
            'beta': beta,
            'correlation_score': correlation_score,
            'var_contribution': var_contribution
        }
    
    def _check_position_size_limit(self, position: Dict[str, Any]) -> bool:
        """Check if position size is within limits"""
        portfolio_value = self._get_current_portfolio_value()
        position_pct = position['market_value'] / portfolio_value
        
        if position_pct > self.max_position_size:
            self.logger.warning(
                f"Position size {position_pct:.2%} exceeds limit {self.max_position_size:.2%}"
            )
            return False
        
        return True
    
    async def _check_portfolio_risk_limit(self, proposed_position: Dict[str, Any]) -> bool:
        """Check if adding position would exceed portfolio risk limit"""
        current_risk = await self._calculate_current_portfolio_risk()
        additional_risk = proposed_position['var_contribution']
        
        total_risk = current_risk + additional_risk
        portfolio_value = self._get_current_portfolio_value()
        risk_pct = total_risk / portfolio_value
        
        if risk_pct > self.max_portfolio_risk:
            self.logger.warning(
                f"Portfolio risk {risk_pct:.2%} would exceed limit {self.max_portfolio_risk:.2%}"
            )
            return False
        
        return True
    
    async def _check_correlation_limit(self, proposed_position: Dict[str, Any]) -> bool:
        """Check if position correlation is within acceptable limits"""
        correlation_score = proposed_position['correlation_score']
        
        if correlation_score > self.correlation_limit:
            self.logger.warning(
                f"Position correlation {correlation_score:.2f} exceeds limit {self.correlation_limit:.2f}"
            )
            return False
        
        return True
    
    def _check_loss_limits(self) -> bool:
        """Check daily and weekly loss limits"""
        # Check daily loss limit
        daily_pnl = self._get_daily_pnl()
        if daily_pnl < -self.max_daily_loss:
            self.logger.warning(f"Daily loss ${-daily_pnl:.2f} exceeds limit ${self.max_daily_loss:.2f}")
            return False
        
        # Check weekly loss limit
        weekly_pnl = self._get_weekly_pnl()
        if weekly_pnl < -self.max_weekly_loss:
            self.logger.warning(f"Weekly loss ${-weekly_pnl:.2f} exceeds limit ${self.max_weekly_loss:.2f}")
            return False
        
        return True
    
    def _check_position_count_limit(self, signal: Dict[str, Any]) -> bool:
        """Check if position count is within limits"""
        current_positions = len(self.positions)
        
        # If it's a new position (not adding to existing)
        symbol = signal['symbol']
        if symbol not in self.positions:
            if current_positions >= self.position_limit:
                self.logger.warning(f"Position count {current_positions} at limit {self.position_limit}")
                return False
        
        return True
    
    async def _check_leverage_limit(self, proposed_position: Dict[str, Any]) -> bool:
        """Check if leverage would exceed limits"""
        portfolio_value = self._get_current_portfolio_value()
        
        # Calculate current gross exposure
        current_exposure = sum(pos.market_value for pos in self.positions.values())
        new_exposure = current_exposure + proposed_position['market_value']
        
        leverage = new_exposure / portfolio_value
        
        if leverage > self.leverage_limit:
            self.logger.warning(f"Leverage {leverage:.2f} would exceed limit {self.leverage_limit:.2f}")
            return False
        
        return True
    
    def _check_drawdown_limit(self) -> bool:
        """Check if current drawdown exceeds limits"""
        current_drawdown = self._calculate_current_drawdown()
        
        if current_drawdown > self.max_drawdown:
            self.logger.warning(f"Drawdown {current_drawdown:.2%} exceeds limit {self.max_drawdown:.2%}")
            return False
        
        return True
    
    async def _update_correlation_matrix(self):
        """Update correlation matrix for risk assessment"""
        # This would typically fetch from market data provider
        # For now, using simplified correlation estimates
        
        # Common correlations (simplified)
        default_correlations = {
            ('SPY', 'QQQ'): 0.85,
            ('SPY', 'IWM'): 0.75,
            ('QQQ', 'IWM'): 0.70,
            ('GLD', 'SPY'): -0.1,
            ('TLT', 'SPY'): -0.3,
            ('VIX', 'SPY'): -0.7
        }
        
        # Update correlation matrix
        for (sym1, sym2), corr in default_correlations.items():
            self.correlation_matrix[(sym1, sym2)] = corr
            self.correlation_matrix[(sym2, sym1)] = corr
        
        self.logger.debug("Correlation matrix updated")
    
    async def _update_beta_cache(self):
        """Update beta calculations for portfolio risk assessment"""
        # Default beta values (simplified)
        default_betas = {
            'SPY': 1.0,
            'QQQ': 1.2,
            'IWM': 1.3,
            'GLD': 0.1,
            'TLT': -0.2,
            'VIX': -2.0
        }
        
        self.beta_cache.update(default_betas)
        self.logger.debug("Beta cache updated")
    
    async def _get_beta(self, symbol: str) -> float:
        """Get beta for a symbol"""
        return self.beta_cache.get(symbol, 1.0)  # Default beta of 1.0
    
    async def _calculate_position_correlation(self, symbol: str) -> float:
        """Calculate correlation score for a new position"""
        if not self.positions:
            return 0.0
        
        correlations = []
        for existing_symbol in self.positions.keys():
            corr = self._get_correlation(symbol, existing_symbol)
            correlations.append(abs(corr))
        
        # Return maximum correlation with existing positions
        return max(correlations) if correlations else 0.0
    
    def _get_correlation(self, symbol1: str, symbol2: str) -> float:
        """Get correlation between two symbols"""
        if symbol1 == symbol2:
            return 1.0
        
        return self.correlation_matrix.get((symbol1, symbol2), 0.3)  # Default moderate correlation
    
    def _calculate_var_contribution(self, market_value: float, beta: float, correlation: float) -> float:
        """Calculate Value-at-Risk contribution of a position"""
        # Simplified VaR calculation
        daily_volatility = 0.02  # Assume 2% daily volatility
        confidence_level = 1.96  # 95% confidence level
        
        # Individual VaR
        individual_var = market_value * daily_volatility * confidence_level
        
        # Adjust for beta and correlation
        portfolio_var_contribution = individual_var * abs(beta) * (1 + correlation)
        
        return portfolio_var_contribution
    
    async def _calculate_current_portfolio_risk(self) -> float:
        """Calculate current portfolio VaR"""
        total_var = 0.0
        
        for position in self.positions.values():
            total_var += position.var_contribution
        
        return total_var
    
    def _get_current_portfolio_value(self) -> float:
        """Get current portfolio value"""
        # This would typically come from the broker/execution engine
        # For now, return a placeholder value
        return 100000.0  # $100k portfolio
    
    def _get_daily_pnl(self) -> float:
        """Get today's P&L"""
        if not self.daily_pnl_history:
            return 0.0
        
        today = datetime.now().date()
        today_pnl = [pnl for date, pnl in self.daily_pnl_history if date == today]
        
        return sum(today_pnl)
    
    def _get_weekly_pnl(self) -> float:
        """Get this week's P&L"""
        if not self.daily_pnl_history:
            return 0.0
        
        week_start = datetime.now().date() - timedelta(days=7)
        week_pnl = [pnl for date, pnl in self.daily_pnl_history if date >= week_start]
        
        return sum(week_pnl)
    
    def _calculate_current_drawdown(self) -> float:
        """Calculate current drawdown from peak"""
        if len(self.portfolio_value_history) < 2:
            return 0.0
        
        values = [value for date, value in self.portfolio_value_history]
        peak_value = max(values)
        current_value = values[-1]
        
        drawdown = (peak_value - current_value) / peak_value
        return max(0.0, drawdown)
    
    def get_risk_utilization(self) -> float:
        """Get current risk utilization as percentage of limits"""
        try:
            current_risk = asyncio.run(self._calculate_current_portfolio_risk())
            portfolio_value = self._get_current_portfolio_value()
            max_risk = portfolio_value * self.max_portfolio_risk
            
            if max_risk <= 0:
                return 0.0
            
            utilization = current_risk / max_risk
            return min(utilization, 1.0)
            
        except Exception as e:
            self.logger.error(f"Error calculating risk utilization: {e}")
            return 0.0
    
    def get_risk_metrics(self) -> RiskMetrics:
        """Get comprehensive risk metrics"""
        portfolio_value = self._get_current_portfolio_value()
        total_exposure = sum(pos.market_value for pos in self.positions.values())
        
        return RiskMetrics(
            portfolio_value=portfolio_value,
            total_exposure=total_exposure,
            risk_utilization=self.get_risk_utilization(),
            var_1day=asyncio.run(self._calculate_current_portfolio_risk()),
            max_drawdown=self._calculate_current_drawdown(),
            correlation_risk=self._calculate_correlation_risk(),
            leverage=total_exposure / portfolio_value if portfolio_value > 0 else 0,
            position_count=len(self.positions)
        )
    
    def _calculate_correlation_risk(self) -> float:
        """Calculate portfolio correlation risk score"""
        if len(self.positions) < 2:
            return 0.0
        
        symbols = list(self.positions.keys())
        correlations = []
        
        for i, sym1 in enumerate(symbols):
            for sym2 in symbols[i+1:]:
                corr = abs(self._get_correlation(sym1, sym2))
                correlations.append(corr)
        
        return np.mean(correlations) if correlations else 0.0
    
    def validate_limits(self) -> bool:
        """Validate that all risk limits are properly configured"""
        try:
            # Check limit values are reasonable
            if not (0 < self.max_portfolio_risk <= 1):
                self.logger.error(f"Invalid max_portfolio_risk: {self.max_portfolio_risk}")
                return False
            
            if not (0 < self.max_position_size <= 1):
                self.logger.error(f"Invalid max_position_size: {self.max_position_size}")
                return False
            
            if not (0 < self.max_drawdown <= 1):
                self.logger.error(f"Invalid max_drawdown: {self.max_drawdown}")
                return False
            
            if self.position_limit <= 0:
                self.logger.error(f"Invalid position_limit: {self.position_limit}")
                return False
            
            if not (0 <= self.correlation_limit <= 1):
                self.logger.error(f"Invalid correlation_limit: {self.correlation_limit}")
                return False
            
            if self.leverage_limit <= 0:
                self.logger.error(f"Invalid leverage_limit: {self.leverage_limit}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating limits: {e}")
            return False
    
    def health_check(self) -> bool:
        """Check if risk manager is healthy"""
        try:
            # Check if limits are valid
            if not self.validate_limits():
                return False
            
            # Check if correlation matrix is populated
            if not self.correlation_matrix:
                self.logger.warning("Correlation matrix is empty")
                return False
            
            # Check if beta cache is populated
            if not self.beta_cache:
                self.logger.warning("Beta cache is empty")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Risk manager health check failed: {e}")
            return False
    
    def trigger_emergency_stop(self, reason: str):
        """Trigger emergency stop for risk management"""
        self.emergency_stop_triggered = True
        self.logger.critical(f"EMERGENCY STOP TRIGGERED: {reason}")
    
    def reset_emergency_stop(self):
        """Reset emergency stop (use with caution)"""
        self.emergency_stop_triggered = False
        self.logger.info("Emergency stop reset")
    
    def update_position(self, symbol: str, position_data: Dict[str, Any]):
        """Update position information for risk tracking"""
        try:
            self.positions[symbol] = PositionRisk(
                symbol=symbol,
                quantity=position_data['quantity'],
                market_value=position_data['market_value'],
                risk_amount=position_data.get('risk_amount', 0),
                beta=position_data.get('beta', 1.0),
                correlation_score=position_data.get('correlation_score', 0),
                var_contribution=position_data.get('var_contribution', 0)
            )
            
            self.logger.debug(f"Updated position for {symbol}")
            
        except Exception as e:
            self.logger.error(f"Error updating position {symbol}: {e}")
    
    def remove_position(self, symbol: str):
        """Remove position from risk tracking"""
        if symbol in self.positions:
            del self.positions[symbol]
            self.logger.debug(f"Removed position for {symbol}")
    
    def record_pnl(self, pnl: float, date: datetime = None):
        """Record P&L for loss limit tracking"""
        if date is None:
            date = datetime.now().date()
        
        self.daily_pnl_history.append((date, pnl))
        
        # Keep only last 30 days
        cutoff_date = datetime.now().date() - timedelta(days=30)
        self.daily_pnl_history = [
            (d, p) for d, p in self.daily_pnl_history 
            if d >= cutoff_date
        ]
    
    def record_portfolio_value(self, value: float, date: datetime = None):
        """Record portfolio value for drawdown tracking"""
        if date is None:
            date = datetime.now().date()
        
        self.portfolio_value_history.append((date, value))
        
        # Keep only last 365 days
        cutoff_date = datetime.now().date() - timedelta(days=365)
        self.portfolio_value_history = [
            (d, v) for d, v in self.portfolio_value_history 
            if d >= cutoff_date
        ]