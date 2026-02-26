"""
Risk Management System for Polymarket Trading
"""

import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict

from loguru import logger
import numpy as np

from ..core.config import RiskManagementConfig, TradingConfig
from ..api.polymarket_client import Market, Position, Order


@dataclass
class RiskMetrics:
    """Risk metrics for portfolio analysis"""
    total_exposure: float
    portfolio_var: float  # Value at Risk
    max_drawdown: float
    sharpe_ratio: float
    correlation_risk: float
    concentration_risk: float
    time_risk: float  # Risk from approaching resolution dates


@dataclass
class PositionRisk:
    """Risk analysis for individual position"""
    position_size: float
    market_exposure: float
    category_exposure: float
    time_to_resolution: int
    liquidity_risk: float
    concentration_risk: float
    correlation_risk: float


@dataclass
class TradeRisk:
    """Risk analysis for proposed trade"""
    trade_size: float
    edge_estimate: float
    confidence_level: float
    kelly_fraction: float
    max_position_size: float
    recommended_size: float
    risk_score: float


class RiskManager:
    """
    Comprehensive risk management system
    """
    
    def __init__(self, risk_config: RiskManagementConfig, trading_config: TradingConfig):
        self.risk_config = risk_config
        self.trading_config = trading_config
        
        # Track portfolio metrics
        self.positions: List[Position] = []
        self.open_orders: List[Order] = []
        self.trade_history: List[Dict] = []
        
        # Risk tracking
        self.portfolio_returns: List[float] = []
        self.daily_pnl: List[float] = []
        self.max_portfolio_value = 0.0
        self.current_portfolio_value = 0.0
        
        # Category exposure tracking
        self.category_exposure: Dict[str, float] = defaultdict(float)
        self.market_exposure: Dict[str, float] = defaultdict(float)
        
    def update_positions(self, positions: List[Position]):
        """Update current positions for risk calculation"""
        self.positions = positions
        self._calculate_exposures()
    
    def update_orders(self, orders: List[Order]):
        """Update open orders for risk calculation"""
        self.open_orders = orders
    
    def calculate_portfolio_risk(self) -> RiskMetrics:
        """Calculate comprehensive portfolio risk metrics"""
        try:
            # Total exposure
            total_exposure = sum(abs(pos.size * pos.current_price) for pos in self.positions)
            
            # Portfolio VaR (95% confidence)
            portfolio_var = self._calculate_var(confidence_level=0.95)
            
            # Maximum drawdown
            max_drawdown = self._calculate_max_drawdown()
            
            # Sharpe ratio
            sharpe_ratio = self._calculate_sharpe_ratio()
            
            # Correlation risk
            correlation_risk = self._calculate_correlation_risk()
            
            # Concentration risk
            concentration_risk = self._calculate_concentration_risk()
            
            # Time risk (positions near resolution)
            time_risk = self._calculate_time_risk()
            
            return RiskMetrics(
                total_exposure=total_exposure,
                portfolio_var=portfolio_var,
                max_drawdown=max_drawdown,
                sharpe_ratio=sharpe_ratio,
                correlation_risk=correlation_risk,
                concentration_risk=concentration_risk,
                time_risk=time_risk
            )
            
        except Exception as e:
            logger.error(f"Failed to calculate portfolio risk: {e}")
            return RiskMetrics(0, 0, 0, 0, 0, 0, 0)
    
    def analyze_position_risk(self, position: Position, market: Market) -> PositionRisk:
        """Analyze risk for individual position"""
        try:
            position_size = abs(position.size * position.current_price)
            
            # Market exposure
            market_exposure = self.market_exposure.get(market.id, 0.0)
            
            # Category exposure
            category_exposure = self.category_exposure.get(market.category, 0.0)
            
            # Time to resolution
            time_to_resolution = (market.end_date - datetime.now()).days
            
            # Liquidity risk
            liquidity_risk = self._calculate_liquidity_risk(market)
            
            # Concentration risk
            concentration_risk = position_size / max(self.current_portfolio_value, 1.0)
            
            # Correlation risk
            correlation_risk = self._calculate_position_correlation_risk(position, market)
            
            return PositionRisk(
                position_size=position_size,
                market_exposure=market_exposure,
                category_exposure=category_exposure,
                time_to_resolution=time_to_resolution,
                liquidity_risk=liquidity_risk,
                concentration_risk=concentration_risk,
                correlation_risk=correlation_risk
            )
            
        except Exception as e:
            logger.error(f"Failed to analyze position risk: {e}")
            return PositionRisk(0, 0, 0, 0, 0, 0, 0)
    
    def analyze_trade_risk(self, 
                          market: Market,
                          side: str,
                          proposed_price: float,
                          edge_estimate: float,
                          confidence_level: float) -> TradeRisk:
        """Analyze risk for proposed trade"""
        try:
            # Kelly Criterion for position sizing
            if edge_estimate <= 0 or confidence_level <= 0:
                kelly_fraction = 0.0
            else:
                # Calculate Kelly fraction: f = (bp - q) / b
                # where b = odds, p = win probability, q = lose probability
                odds = (1.0 / proposed_price) - 1.0 if proposed_price > 0 else 0.0
                win_prob = confidence_level
                kelly_fraction = (odds * win_prob - (1 - win_prob)) / odds if odds > 0 else 0.0
                kelly_fraction = max(0.0, min(kelly_fraction, 0.25))  # Cap at 25%
            
            # Maximum position size based on risk limits
            max_position_size = min(
                self.risk_config.max_position_size,
                self.risk_config.max_market_exposure - self.market_exposure.get(market.id, 0.0),
                self.risk_config.max_portfolio_exposure - self._get_total_exposure()
            )
            
            # Recommended size based on position sizing method
            if self.risk_config.position_size_method == "kelly":
                recommended_size = kelly_fraction * self.current_portfolio_value
            elif self.risk_config.position_size_method == "fixed":
                recommended_size = self.risk_config.max_position_size * 0.5
            else:  # percentage
                recommended_size = self.current_portfolio_value * 0.02  # 2% default
            
            recommended_size = min(recommended_size, max_position_size)
            
            # Calculate risk score
            risk_score = self._calculate_trade_risk_score(market, recommended_size, edge_estimate)
            
            return TradeRisk(
                trade_size=recommended_size,
                edge_estimate=edge_estimate,
                confidence_level=confidence_level,
                kelly_fraction=kelly_fraction,
                max_position_size=max_position_size,
                recommended_size=recommended_size,
                risk_score=risk_score
            )
            
        except Exception as e:
            logger.error(f"Failed to analyze trade risk: {e}")
            return TradeRisk(0, 0, 0, 0, 0, 0, 1.0)
    
    def should_close_position(self, position: Position, market: Market) -> Tuple[bool, str]:
        """Determine if position should be closed based on risk"""
        try:
            # Check time to resolution
            time_to_resolution = (market.end_date - datetime.now()).total_seconds()
            if time_to_resolution < self.trading_config.time_to_resolution_buffer:
                return True, "Time to resolution buffer exceeded"
            
            # Check unrealized loss
            if position.unrealized_pnl < -self.risk_config.max_position_size * 0.2:  # 20% loss
                return True, "Maximum loss threshold exceeded"
            
            # Check concentration risk
            position_size = abs(position.size * position.current_price)
            concentration = position_size / max(self.current_portfolio_value, 1.0)
            if concentration > 0.15:  # 15% concentration limit
                return True, "Concentration risk too high"
            
            # Check liquidity risk
            liquidity_risk = self._calculate_liquidity_risk(market)
            if liquidity_risk > 0.8:  # High liquidity risk
                return True, "High liquidity risk"
            
            return False, "No risk-based closure required"
            
        except Exception as e:
            logger.error(f"Failed to check position closure: {e}")
            return False, "Error in risk calculation"
    
    def can_place_order(self, 
                       market: Market,
                       side: str,
                       size: float,
                       price: float) -> Tuple[bool, str]:
        """Check if order can be placed within risk limits"""
        try:
            trade_value = size * price
            
            # Check portfolio exposure limit
            current_exposure = self._get_total_exposure()
            if current_exposure + trade_value > self.risk_config.max_portfolio_exposure:
                return False, "Portfolio exposure limit exceeded"
            
            # Check market exposure limit
            market_exposure = self.market_exposure.get(market.id, 0.0)
            if market_exposure + trade_value > self.risk_config.max_market_exposure:
                return False, "Market exposure limit exceeded"
            
            # Check position size limit
            if trade_value > self.risk_config.max_position_size:
                return False, "Position size limit exceeded"
            
            # Check minimum liquidity
            if market.liquidity < self.risk_config.min_liquidity_threshold:
                return False, "Insufficient market liquidity"
            
            # Check bid-ask spread
            spread = abs(market.yes_price + market.no_price - 1.0)
            if spread > self.risk_config.max_spread_threshold:
                return False, "Bid-ask spread too wide"
            
            # Check time to resolution
            time_to_resolution = (market.end_date - datetime.now()).total_seconds()
            if time_to_resolution < self.trading_config.time_to_resolution_buffer:
                return False, "Too close to resolution"
            
            # Check edge threshold
            expected_edge = self._estimate_edge(market, side, price)
            if expected_edge < self.trading_config.min_edge_threshold:
                return False, "Insufficient edge estimate"
            
            return True, "Order approved"
            
        except Exception as e:
            logger.error(f"Failed to check order placement: {e}")
            return False, "Error in risk calculation"
    
    # Private helper methods
    
    def _calculate_exposures(self):
        """Calculate exposure by category and market"""
        self.category_exposure.clear()
        self.market_exposure.clear()
        
        for position in self.positions:
            exposure = abs(position.size * position.current_price)
            
            # Market exposure
            self.market_exposure[position.market_id] += exposure
            
            # Category exposure (would need market category info)
            # For now, using a placeholder
            category = "unknown"  # Would get from market data
            self.category_exposure[category] += exposure
    
    def _get_total_exposure(self) -> float:
        """Calculate total portfolio exposure"""
        return sum(abs(pos.size * pos.current_price) for pos in self.positions)
    
    def _calculate_var(self, confidence_level: float = 0.95) -> float:
        """Calculate Value at Risk"""
        if len(self.portfolio_returns) < 10:
            return 0.0
        
        returns = np.array(self.portfolio_returns)
        return np.percentile(returns, (1 - confidence_level) * 100)
    
    def _calculate_max_drawdown(self) -> float:
        """Calculate maximum drawdown"""
        if not self.daily_pnl:
            return 0.0
        
        cumulative = np.cumsum(self.daily_pnl)
        running_max = np.maximum.accumulate(cumulative)
        drawdown = (cumulative - running_max) / np.maximum(running_max, 1.0)
        
        return abs(np.min(drawdown))
    
    def _calculate_sharpe_ratio(self, risk_free_rate: float = 0.02) -> float:
        """Calculate Sharpe ratio"""
        if len(self.portfolio_returns) < 10:
            return 0.0
        
        returns = np.array(self.portfolio_returns)
        excess_returns = returns - risk_free_rate / 252  # Daily risk-free rate
        
        if np.std(excess_returns) == 0:
            return 0.0
        
        return np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)
    
    def _calculate_correlation_risk(self) -> float:
        """Calculate portfolio correlation risk"""
        # Simplified correlation risk calculation
        # In a real implementation, this would analyze correlation between positions
        if len(self.positions) <= 1:
            return 0.0
        
        # High correlation increases risk
        return min(0.8, len(self.positions) * 0.1)
    
    def _calculate_concentration_risk(self) -> float:
        """Calculate concentration risk"""
        if not self.positions:
            return 0.0
        
        exposures = [abs(pos.size * pos.current_price) for pos in self.positions]
        total_exposure = sum(exposures)
        
        if total_exposure == 0:
            return 0.0
        
        # Herfindahl-Hirschman Index for concentration
        weights = [exp / total_exposure for exp in exposures]
        hhi = sum(w ** 2 for w in weights)
        
        return hhi
    
    def _calculate_time_risk(self) -> float:
        """Calculate time-based risk from approaching resolution dates"""
        if not self.positions:
            return 0.0
        
        time_risks = []
        now = datetime.now()
        
        for position in self.positions:
            # Would need market end date - using placeholder
            # time_to_resolution = (market.end_date - now).total_seconds()
            # time_risk = 1.0 / max(time_to_resolution / 86400, 1.0)  # Higher risk closer to resolution
            time_risks.append(0.1)  # Placeholder
        
        return np.mean(time_risks) if time_risks else 0.0
    
    def _calculate_liquidity_risk(self, market: Market) -> float:
        """Calculate liquidity risk for a market"""
        if market.liquidity <= 0:
            return 1.0  # Maximum risk
        
        # Risk increases as liquidity decreases
        risk = max(0.0, 1.0 - (market.liquidity / self.risk_config.min_liquidity_threshold))
        return min(risk, 1.0)
    
    def _calculate_position_correlation_risk(self, position: Position, market: Market) -> float:
        """Calculate correlation risk for specific position"""
        # Simplified correlation risk
        # In practice, this would analyze correlation with other positions
        return 0.1  # Placeholder
    
    def _calculate_trade_risk_score(self, 
                                  market: Market,
                                  trade_size: float,
                                  edge_estimate: float) -> float:
        """Calculate overall risk score for trade (0-1, where 1 is highest risk)"""
        risk_factors = []
        
        # Size risk
        size_risk = trade_size / max(self.risk_config.max_position_size, 1.0)
        risk_factors.append(size_risk)
        
        # Liquidity risk
        liquidity_risk = self._calculate_liquidity_risk(market)
        risk_factors.append(liquidity_risk)
        
        # Edge risk (inverse of edge)
        edge_risk = max(0.0, 1.0 - edge_estimate / 0.1)  # Risk decreases with higher edge
        risk_factors.append(edge_risk)
        
        # Time risk
        time_to_resolution = (market.end_date - datetime.now()).days
        time_risk = max(0.0, 1.0 - time_to_resolution / 30.0)  # Higher risk closer to resolution
        risk_factors.append(time_risk)
        
        # Concentration risk
        current_exposure = self._get_total_exposure()
        concentration_risk = min(1.0, (current_exposure + trade_size) / self.risk_config.max_portfolio_exposure)
        risk_factors.append(concentration_risk)
        
        # Overall risk score (weighted average)
        weights = [0.3, 0.2, 0.2, 0.15, 0.15]  # Size, liquidity, edge, time, concentration
        risk_score = sum(w * r for w, r in zip(weights, risk_factors))
        
        return min(1.0, max(0.0, risk_score))
    
    def _estimate_edge(self, market: Market, side: str, price: float) -> float:
        """Estimate trading edge for a position"""
        # Simplified edge estimation
        # In practice, this would use statistical models, news sentiment, etc.
        
        # For now, estimate based on market inefficiencies
        theoretical_price = 0.5  # Placeholder for fair value
        
        if side.upper() == "BUY":
            edge = theoretical_price - price
        else:
            edge = price - theoretical_price
        
        return max(0.0, edge)