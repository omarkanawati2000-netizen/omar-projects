"""
Arbitrage Strategy - Find mispriced events vs external data sources
"""

import asyncio
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta

import requests
import numpy as np
from loguru import logger

from .base_strategy import BaseStrategy, TradeSignal
from ..api.polymarket_client import Market, Position
from ..utils.external_data import ExternalDataProvider


class ArbitrageStrategy(BaseStrategy):
    """
    Strategy to identify arbitrage opportunities by comparing Polymarket prices
    with external data sources (polls, betting markets, prediction sites)
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("ArbitrageStrategy", config)
        
        # Strategy parameters
        self.min_arbitrage_threshold = config.get("arbitrage_threshold", 0.03)  # 3%
        self.max_data_age = config.get("max_data_age_hours", 2)  # Hours
        self.min_confidence_score = config.get("min_confidence_score", 0.6)
        self.data_source_weights = config.get("data_source_weights", {
            "betting_odds": 0.4,
            "polls": 0.3,
            "prediction_markets": 0.2,
            "expert_opinions": 0.1
        })
        
        # External data provider
        self.data_provider = ExternalDataProvider(config.get("external_data", {}))
        
        # Cache for external data
        self.price_cache = {}
        self.cache_expiry = {}
        
        logger.info(f"ArbitrageStrategy initialized with {self.min_arbitrage_threshold:.1%} threshold")
    
    async def analyze_market(self, 
                           market: Market,
                           market_data: Dict[str, Any],
                           portfolio_state: Dict[str, Any]) -> Optional[TradeSignal]:
        """Analyze market for arbitrage opportunities"""
        try:
            if not self.enabled:
                return None
            
            # Get external price estimates
            external_estimates = await self._get_external_price_estimates(market)
            
            if not external_estimates:
                return None
            
            # Calculate fair value from external sources
            fair_value = self._calculate_fair_value(external_estimates)
            
            if fair_value is None:
                return None
            
            # Compare with current market prices
            arbitrage_signal = self._identify_arbitrage_opportunity(market, fair_value, external_estimates)
            
            if arbitrage_signal:
                self.signals_generated += 1
                self.last_update = datetime.now()
                
                logger.info(f"Arbitrage opportunity: {market.question[:50]}... | "
                          f"Market: {market.yes_price:.3f}, Fair: {fair_value:.3f}")
            
            return arbitrage_signal
            
        except Exception as e:
            logger.error(f"ArbitrageStrategy analysis error: {e}")
            return None
    
    async def should_close_position(self, 
                                  position: Position,
                                  market: Market,
                                  market_data: Dict[str, Any]) -> Tuple[bool, str]:
        """Check if arbitrage position should be closed"""
        try:
            # Get updated external estimates
            external_estimates = await self._get_external_price_estimates(market)
            
            if not external_estimates:
                # Close if we can't get data
                return True, "No external data available"
            
            fair_value = self._calculate_fair_value(external_estimates)
            
            if fair_value is None:
                return True, "Cannot calculate fair value"
            
            # Determine position side
            current_price = market.yes_price if position.token_id == market.yes_token_id else market.no_price
            
            # Close if arbitrage opportunity has disappeared
            if position.token_id == market.yes_token_id:
                # Long position - close if current price >= fair value
                if current_price >= fair_value * (1 - self.min_arbitrage_threshold):
                    return True, "Arbitrage opportunity closed - YES overvalued"
            else:
                # Short position (or NO position) - close if current price <= fair value
                if current_price <= fair_value * (1 + self.min_arbitrage_threshold):
                    return True, "Arbitrage opportunity closed - NO overvalued"
            
            # Close if significant profit
            if position.unrealized_pnl > position.size * position.avg_price * 0.1:  # 10% profit
                return True, "Taking profit on arbitrage position"
            
            return False, "Arbitrage position maintained"
            
        except Exception as e:
            logger.error(f"Error checking arbitrage position close: {e}")
            return True, f"Error in analysis: {e}"
    
    async def _get_external_price_estimates(self, market: Market) -> Dict[str, Dict[str, Any]]:
        """Get price estimates from external data sources"""
        estimates = {}
        
        try:
            # Check cache first
            cache_key = f"external_{market.id}"
            if self._is_cached(cache_key):
                return self.price_cache[cache_key]
            
            # Get betting odds
            betting_odds = await self._get_betting_odds(market)
            if betting_odds:
                estimates["betting_odds"] = betting_odds
            
            # Get polling data
            polling_data = await self._get_polling_data(market)
            if polling_data:
                estimates["polls"] = polling_data
            
            # Get other prediction markets
            other_markets = await self._get_other_prediction_markets(market)
            if other_markets:
                estimates["prediction_markets"] = other_markets
            
            # Get expert opinions/models
            expert_opinions = await self._get_expert_opinions(market)
            if expert_opinions:
                estimates["expert_opinions"] = expert_opinions
            
            # Cache the results
            self.price_cache[cache_key] = estimates
            self.cache_expiry[cache_key] = datetime.now() + timedelta(hours=1)
            
            return estimates
            
        except Exception as e:
            logger.error(f"Error getting external price estimates: {e}")
            return {}
    
    async def _get_betting_odds(self, market: Market) -> Optional[Dict[str, Any]]:
        """Get betting odds from sportsbooks and betting exchanges"""
        try:
            # This would integrate with betting APIs
            # For now, returning placeholder data
            
            if "election" in market.question.lower() or "trump" in market.question.lower():
                # Simulate political betting odds
                return {
                    "price": 0.55,
                    "confidence": 0.8,
                    "source": "betting_aggregator",
                    "timestamp": datetime.now(),
                    "volume": 100000
                }
            
            elif "sports" in market.category.lower():
                # Simulate sports betting odds
                return {
                    "price": 0.45,
                    "confidence": 0.9,
                    "source": "sportsbook_odds",
                    "timestamp": datetime.now(),
                    "volume": 50000
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting betting odds: {e}")
            return None
    
    async def _get_polling_data(self, market: Market) -> Optional[Dict[str, Any]]:
        """Get polling data for political/election markets"""
        try:
            # This would integrate with polling aggregators
            # RealClearPolitics, FiveThirtyEight, etc.
            
            if "election" in market.question.lower() or "poll" in market.question.lower():
                # Simulate polling data
                return {
                    "price": 0.52,
                    "confidence": 0.7,
                    "source": "polling_aggregator",
                    "timestamp": datetime.now(),
                    "sample_size": 1500
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting polling data: {e}")
            return None
    
    async def _get_other_prediction_markets(self, market: Market) -> Optional[Dict[str, Any]]:
        """Get data from other prediction markets"""
        try:
            # This would check Kalshi, Metaculus, etc.
            # For now, returning placeholder data
            
            return {
                "price": 0.48,
                "confidence": 0.6,
                "source": "other_prediction_market",
                "timestamp": datetime.now(),
                "liquidity": 25000
            }
            
        except Exception as e:
            logger.error(f"Error getting other prediction market data: {e}")
            return None
    
    async def _get_expert_opinions(self, market: Market) -> Optional[Dict[str, Any]]:
        """Get expert opinions and model predictions"""
        try:
            # This would aggregate expert forecasts, statistical models, etc.
            # For now, returning placeholder data
            
            return {
                "price": 0.51,
                "confidence": 0.5,
                "source": "expert_aggregator",
                "timestamp": datetime.now(),
                "num_experts": 12
            }
            
        except Exception as e:
            logger.error(f"Error getting expert opinions: {e}")
            return None
    
    def _calculate_fair_value(self, external_estimates: Dict[str, Dict[str, Any]]) -> Optional[float]:
        """Calculate fair value from external estimates"""
        try:
            if not external_estimates:
                return None
            
            weighted_prices = []
            total_weight = 0
            
            for source_type, estimate in external_estimates.items():
                weight = self.data_source_weights.get(source_type, 0.1)
                confidence = estimate.get("confidence", 0.5)
                price = estimate.get("price", 0.5)
                
                # Adjust weight by confidence
                adjusted_weight = weight * confidence
                weighted_prices.append(price * adjusted_weight)
                total_weight += adjusted_weight
            
            if total_weight == 0:
                return None
            
            fair_value = sum(weighted_prices) / total_weight
            return max(0.01, min(0.99, fair_value))  # Clamp to valid range
            
        except Exception as e:
            logger.error(f"Error calculating fair value: {e}")
            return None
    
    def _identify_arbitrage_opportunity(self, 
                                      market: Market,
                                      fair_value: float,
                                      external_estimates: Dict[str, Dict[str, Any]]) -> Optional[TradeSignal]:
        """Identify arbitrage opportunity by comparing prices"""
        try:
            yes_price = market.yes_price
            no_price = market.no_price
            
            # Calculate arbitrage opportunities
            yes_arbitrage = fair_value - yes_price
            no_arbitrage = (1 - fair_value) - no_price
            
            # Check if arbitrage exceeds threshold
            best_arbitrage = None
            best_side = None
            best_token_id = None
            
            if yes_arbitrage > self.min_arbitrage_threshold:
                best_arbitrage = yes_arbitrage
                best_side = "BUY"
                best_token_id = market.yes_token_id
            elif no_arbitrage > self.min_arbitrage_threshold:
                best_arbitrage = no_arbitrage
                best_side = "BUY"
                best_token_id = market.no_token_id
            
            if best_arbitrage is None:
                return None
            
            # Calculate confidence based on data quality
            confidence = self._calculate_confidence(external_estimates)
            
            if confidence < self.min_confidence_score:
                return None
            
            # Determine suggested price and size
            suggested_price = yes_price if best_side == "BUY" and best_token_id == market.yes_token_id else no_price
            suggested_size = 100  # Base size - will be adjusted by risk manager
            
            # Create arbitrage signal
            signal = TradeSignal(
                market_id=market.id,
                token_id=best_token_id,
                side=best_side,
                confidence=confidence,
                edge_estimate=best_arbitrage,
                suggested_price=suggested_price,
                suggested_size=suggested_size,
                strategy_name=self.name,
                reasoning=f"Arbitrage opportunity: Fair value {fair_value:.3f} vs market {suggested_price:.3f}",
                timestamp=datetime.now(),
                metadata={
                    "fair_value": fair_value,
                    "arbitrage_amount": best_arbitrage,
                    "external_sources": len(external_estimates),
                    "data_confidence": confidence
                }
            )
            
            return signal
            
        except Exception as e:
            logger.error(f"Error identifying arbitrage opportunity: {e}")
            return None
    
    def _calculate_confidence(self, external_estimates: Dict[str, Dict[str, Any]]) -> float:
        """Calculate confidence score based on external data quality"""
        try:
            if not external_estimates:
                return 0.0
            
            confidence_factors = []
            
            # Number of sources
            num_sources = len(external_estimates)
            source_factor = min(1.0, num_sources / 3.0)  # Max confidence with 3+ sources
            confidence_factors.append(source_factor)
            
            # Age of data
            now = datetime.now()
            age_factors = []
            for estimate in external_estimates.values():
                timestamp = estimate.get("timestamp", now)
                age_hours = (now - timestamp).total_seconds() / 3600
                age_factor = max(0.0, 1.0 - (age_hours / self.max_data_age))
                age_factors.append(age_factor)
            
            avg_age_factor = sum(age_factors) / len(age_factors) if age_factors else 0.0
            confidence_factors.append(avg_age_factor)
            
            # Individual source confidence
            source_confidences = [est.get("confidence", 0.5) for est in external_estimates.values()]
            avg_source_confidence = sum(source_confidences) / len(source_confidences)
            confidence_factors.append(avg_source_confidence)
            
            # Price consistency (lower variance = higher confidence)
            prices = [est.get("price", 0.5) for est in external_estimates.values()]
            if len(prices) > 1:
                price_variance = np.var(prices)
                consistency_factor = max(0.0, 1.0 - (price_variance * 10))  # Scale variance
                confidence_factors.append(consistency_factor)
            
            # Overall confidence
            overall_confidence = np.mean(confidence_factors)
            return max(0.0, min(1.0, overall_confidence))
            
        except Exception as e:
            logger.error(f"Error calculating confidence: {e}")
            return 0.0
    
    def _is_cached(self, cache_key: str) -> bool:
        """Check if data is cached and not expired"""
        if cache_key not in self.price_cache:
            return False
        
        expiry = self.cache_expiry.get(cache_key, datetime.now())
        return datetime.now() < expiry
    
    def _strategy_specific_validation(self, signal: TradeSignal) -> Tuple[bool, str]:
        """Validate arbitrage-specific signal parameters"""
        try:
            # Check edge estimate
            if signal.edge_estimate < self.min_arbitrage_threshold:
                return False, "Edge below arbitrage threshold"
            
            # Check metadata
            metadata = signal.metadata
            if not metadata.get("fair_value") or not metadata.get("external_sources"):
                return False, "Missing arbitrage metadata"
            
            # Check confidence
            if signal.confidence < self.min_confidence_score:
                return False, "Confidence below minimum threshold"
            
            return True, "Valid arbitrage signal"
            
        except Exception as e:
            return False, f"Validation error: {e}"
    
    async def cleanup(self):
        """Cleanup strategy resources"""
        await super().cleanup()
        if hasattr(self.data_provider, 'cleanup'):
            await self.data_provider.cleanup()