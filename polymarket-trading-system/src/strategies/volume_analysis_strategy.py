"""
Volume Analysis Strategy - Trade on low-volume markets with edge
"""

from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import numpy as np
from loguru import logger

from .base_strategy import BaseStrategy, TradeSignal
from ..api.polymarket_client import Market, Position


class VolumeAnalysisStrategy(BaseStrategy):
    """
    Strategy to identify opportunities in markets with unusual volume patterns
    or low liquidity where informed trading can move prices efficiently
    """
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__("VolumeAnalysisStrategy", config)
        
        # Strategy parameters
        self.min_volume_surge = config.get("volume_surge_multiplier", 2.0)  # 2x normal volume
        self.max_liquidity_for_trade = config.get("max_liquidity_threshold", 50000)  # USD
        self.min_volume_for_analysis = config.get("min_volume_threshold", 1000)  # USD
        self.lookback_periods = config.get("lookback_periods", [24, 168, 720])  # Hours: 1d, 1w, 1m
        self.volume_percentile_threshold = config.get("volume_percentile", 80)  # 80th percentile
        self.slippage_impact_threshold = config.get("slippage_threshold", 0.02)  # 2%
        
        # Volume tracking
        self.volume_history = {}  # market_id -> volume data
        self.volume_patterns = {}  # market_id -> pattern analysis
        
        logger.info(f"VolumeAnalysisStrategy initialized")
    
    async def analyze_market(self, 
                           market: Market,
                           market_data: Dict[str, Any],
                           portfolio_state: Dict[str, Any]) -> Optional[TradeSignal]:
        """Analyze market for volume-based opportunities"""
        try:
            if not self.enabled:
                return None
            
            # Update volume history
            await self._update_volume_history(market, market_data)
            
            # Analyze volume patterns
            volume_signal = await self._analyze_volume_patterns(market, market_data)
            
            if volume_signal:
                self.signals_generated += 1
                self.last_update = datetime.now()
                
                logger.info(f"Volume opportunity: {market.question[:50]}... | "
                          f"Signal: {volume_signal.reasoning}")
            
            return volume_signal
            
        except Exception as e:
            logger.error(f"VolumeAnalysisStrategy analysis error: {e}")
            return None
    
    async def should_close_position(self, 
                                  position: Position,
                                  market: Market,
                                  market_data: Dict[str, Any]) -> Tuple[bool, str]:
        """Check if volume-based position should be closed"""
        try:
            # Check if volume characteristics have changed
            current_analysis = await self._analyze_current_volume_state(market, market_data)
            
            # Close if volume surge has ended (for surge-based positions)
            if current_analysis.get("volume_surge_ended", False):
                return True, "Volume surge ended"
            
            # Close if liquidity has increased significantly (reduces our edge)
            if market.liquidity > self.max_liquidity_for_trade * 2:
                return True, "Market liquidity increased significantly"
            
            # Close if we're now on the wrong side of volume flow
            if current_analysis.get("volume_against_position", False):
                return True, "Volume flow against position"
            
            # Take profit on significant moves in low-liquidity markets
            if (market.liquidity < self.max_liquidity_for_trade and 
                position.unrealized_pnl > position.size * position.avg_price * 0.08):  # 8% profit
                return True, "Taking profit in low-liquidity market"
            
            return False, "Volume position maintained"
            
        except Exception as e:
            logger.error(f"Error checking volume position close: {e}")
            return True, f"Error in analysis: {e}"
    
    async def _update_volume_history(self, market: Market, market_data: Dict[str, Any]):
        """Update volume history for market"""
        try:
            current_time = datetime.now()
            
            if market.id not in self.volume_history:
                self.volume_history[market.id] = []
            
            # Get volume data
            volume_24h = market_data.get("volume_24h", market.volume)
            volume_1h = market_data.get("volume_1h", 0)
            
            # Add new data point
            volume_data = {
                "timestamp": current_time,
                "volume_24h": volume_24h,
                "volume_1h": volume_1h,
                "liquidity": market.liquidity,
                "yes_price": market.yes_price,
                "no_price": market.no_price
            }
            
            self.volume_history[market.id].append(volume_data)
            
            # Keep only recent history (last 30 days)
            cutoff_time = current_time - timedelta(days=30)
            self.volume_history[market.id] = [
                v for v in self.volume_history[market.id] 
                if v["timestamp"] > cutoff_time
            ]
            
        except Exception as e:
            logger.error(f"Error updating volume history: {e}")
    
    async def _analyze_volume_patterns(self, 
                                     market: Market,
                                     market_data: Dict[str, Any]) -> Optional[TradeSignal]:
        """Analyze volume patterns for trading opportunities"""
        try:
            history = self.volume_history.get(market.id, [])
            
            if len(history) < 10:  # Need sufficient history
                return None
            
            # Check for volume surge opportunity
            surge_signal = self._check_volume_surge(market, history, market_data)
            if surge_signal:
                return surge_signal
            
            # Check for low-liquidity opportunity
            liquidity_signal = self._check_low_liquidity_opportunity(market, history, market_data)
            if liquidity_signal:
                return liquidity_signal
            
            # Check for volume-price divergence
            divergence_signal = self._check_volume_price_divergence(market, history, market_data)
            if divergence_signal:
                return divergence_signal
            
            # Check for volume breakout
            breakout_signal = self._check_volume_breakout(market, history, market_data)
            if breakout_signal:
                return breakout_signal
            
            return None
            
        except Exception as e:
            logger.error(f"Error analyzing volume patterns: {e}")
            return None
    
    def _check_volume_surge(self, 
                           market: Market,
                           history: List[Dict],
                           market_data: Dict[str, Any]) -> Optional[TradeSignal]:
        """Check for volume surge opportunities"""
        try:
            if len(history) < 24:  # Need at least 24 hours of data
                return None
            
            # Get recent volume
            recent_1h = history[-1]["volume_1h"]
            
            # Calculate average hourly volume
            hourly_volumes = []
            for i in range(min(24, len(history) - 1)):
                if i == 0:
                    continue
                prev_volume = history[-(i+1)]["volume_24h"]
                curr_volume = history[-i]["volume_24h"]
                hourly_vol = max(0, curr_volume - prev_volume)
                hourly_volumes.append(hourly_vol)
            
            if not hourly_volumes:
                return None
            
            avg_hourly = np.mean(hourly_volumes)
            
            # Check for surge
            if recent_1h > avg_hourly * self.min_volume_surge and recent_1h > self.min_volume_for_analysis:
                
                # Determine direction of surge
                price_change = self._get_price_change_direction(history)
                
                if price_change is None:
                    return None
                
                # Generate signal in direction of volume
                side = "BUY" if price_change > 0 else "SELL"
                token_id = market.yes_token_id if price_change > 0 else market.no_token_id
                price = market.yes_price if price_change > 0 else market.no_price
                
                # Calculate confidence based on surge magnitude
                surge_ratio = recent_1h / avg_hourly
                confidence = min(0.9, 0.5 + (surge_ratio - self.min_volume_surge) * 0.1)
                
                # Calculate edge estimate
                edge_estimate = abs(price_change) * 0.5  # Conservative edge estimate
                
                return TradeSignal(
                    market_id=market.id,
                    token_id=token_id,
                    side=side,
                    confidence=confidence,
                    edge_estimate=edge_estimate,
                    suggested_price=price,
                    suggested_size=50,  # Base size
                    strategy_name=self.name,
                    reasoning=f"Volume surge detected: {surge_ratio:.1f}x normal volume",
                    timestamp=datetime.now(),
                    metadata={
                        "surge_ratio": surge_ratio,
                        "recent_volume": recent_1h,
                        "avg_volume": avg_hourly,
                        "price_change": price_change
                    }
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error checking volume surge: {e}")
            return None
    
    def _check_low_liquidity_opportunity(self, 
                                       market: Market,
                                       history: List[Dict],
                                       market_data: Dict[str, Any]) -> Optional[TradeSignal]:
        """Check for opportunities in low-liquidity markets"""
        try:
            # Only trade in markets with low liquidity
            if market.liquidity > self.max_liquidity_for_trade:
                return None
            
            # Check if there's sufficient volume to indicate interest
            if market.volume < self.min_volume_for_analysis:
                return None
            
            # Check order book for inefficiencies
            order_book = market_data.get("order_book", {})
            if not order_book:
                return None
            
            # Analyze order book depth
            bid_depth = order_book.get("bids", [])
            ask_depth = order_book.get("asks", [])
            
            if not bid_depth or not ask_depth:
                return None
            
            # Calculate potential slippage impact
            test_size = 100  # Test with $100 trade
            slippage = self._calculate_potential_slippage(order_book, test_size)
            
            if slippage < self.slippage_impact_threshold:
                return None  # Not enough edge
            
            # Look for price inefficiency
            fair_value = self._estimate_fair_value_from_volume(history)
            if fair_value is None:
                return None
            
            # Check for mispricing
            yes_mispricing = fair_value - market.yes_price
            no_mispricing = (1 - fair_value) - market.no_price
            
            best_opportunity = None
            if abs(yes_mispricing) > self.slippage_impact_threshold:
                if yes_mispricing > 0:  # YES underpriced
                    best_opportunity = ("BUY", market.yes_token_id, market.yes_price, yes_mispricing)
                else:  # YES overpriced
                    best_opportunity = ("SELL", market.yes_token_id, market.yes_price, -yes_mispricing)
            
            if abs(no_mispricing) > abs(yes_mispricing) and abs(no_mispricing) > self.slippage_impact_threshold:
                if no_mispricing > 0:  # NO underpriced
                    best_opportunity = ("BUY", market.no_token_id, market.no_price, no_mispricing)
                else:  # NO overpriced
                    best_opportunity = ("SELL", market.no_token_id, market.no_price, -no_mispricing)
            
            if best_opportunity:
                side, token_id, price, edge = best_opportunity
                
                # Confidence based on liquidity gap and edge
                confidence = min(0.8, 0.4 + edge * 5)  # Higher edge = higher confidence
                
                return TradeSignal(
                    market_id=market.id,
                    token_id=token_id,
                    side=side,
                    confidence=confidence,
                    edge_estimate=abs(edge),
                    suggested_price=price,
                    suggested_size=min(test_size, market.liquidity * 0.1),  # Conservative sizing
                    strategy_name=self.name,
                    reasoning=f"Low liquidity opportunity: {edge:.3f} edge with {slippage:.3f} slippage",
                    timestamp=datetime.now(),
                    metadata={
                        "liquidity": market.liquidity,
                        "estimated_slippage": slippage,
                        "fair_value": fair_value,
                        "edge": edge
                    }
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error checking low liquidity opportunity: {e}")
            return None
    
    def _check_volume_price_divergence(self, 
                                     market: Market,
                                     history: List[Dict],
                                     market_data: Dict[str, Any]) -> Optional[TradeSignal]:
        """Check for volume-price divergence signals"""
        try:
            if len(history) < 48:  # Need 48 hours of data
                return None
            
            # Get price and volume changes over different periods
            periods = [6, 12, 24]  # Hours
            divergences = []
            
            for period in periods:
                if len(history) < period:
                    continue
                
                # Price change
                old_price = history[-period]["yes_price"]
                new_price = history[-1]["yes_price"]
                price_change = (new_price - old_price) / old_price
                
                # Volume change
                old_volume = history[-period]["volume_24h"]
                new_volume = history[-1]["volume_24h"]
                volume_change = (new_volume - old_volume) / max(old_volume, 1)
                
                # Check for divergence
                if (price_change > 0.02 and volume_change < -0.1) or \
                   (price_change < -0.02 and volume_change < -0.1):
                    divergences.append({
                        "period": period,
                        "price_change": price_change,
                        "volume_change": volume_change,
                        "strength": abs(price_change) + abs(volume_change)
                    })
            
            if not divergences:
                return None
            
            # Find strongest divergence
            strongest = max(divergences, key=lambda x: x["strength"])
            
            if strongest["strength"] < 0.15:  # Minimum divergence threshold
                return None
            
            # Generate signal opposite to price move (expecting reversion)
            if strongest["price_change"] > 0:
                # Price up, volume down -> expect reversion down
                side = "SELL"
                token_id = market.yes_token_id
                price = market.yes_price
            else:
                # Price down, volume down -> expect reversion up
                side = "BUY"
                token_id = market.yes_token_id
                price = market.yes_price
            
            confidence = min(0.7, strongest["strength"] * 2)
            edge_estimate = abs(strongest["price_change"]) * 0.3  # Conservative
            
            return TradeSignal(
                market_id=market.id,
                token_id=token_id,
                side=side,
                confidence=confidence,
                edge_estimate=edge_estimate,
                suggested_price=price,
                suggested_size=30,
                strategy_name=self.name,
                reasoning=f"Volume-price divergence over {strongest['period']}h: "
                         f"Price {strongest['price_change']:+.1%}, Volume {strongest['volume_change']:+.1%}",
                timestamp=datetime.now(),
                metadata=strongest
            )
            
        except Exception as e:
            logger.error(f"Error checking volume-price divergence: {e}")
            return None
    
    def _check_volume_breakout(self, 
                             market: Market,
                             history: List[Dict],
                             market_data: Dict[str, Any]) -> Optional[TradeSignal]:
        """Check for volume breakout signals"""
        try:
            if len(history) < 72:  # Need 72 hours for proper analysis
                return None
            
            # Calculate volume percentiles
            volumes = [h["volume_24h"] for h in history[-72:]]
            current_volume = history[-1]["volume_24h"]
            
            volume_percentile = (sum(1 for v in volumes if v < current_volume) / len(volumes)) * 100
            
            if volume_percentile < self.volume_percentile_threshold:
                return None
            
            # Check if price is also breaking out
            prices = [h["yes_price"] for h in history[-24:]]  # Last 24 hours
            price_trend = self._calculate_price_trend(prices)
            
            if abs(price_trend) < 0.01:  # Need some price movement
                return None
            
            # Generate signal in direction of breakout
            side = "BUY" if price_trend > 0 else "SELL"
            token_id = market.yes_token_id if price_trend > 0 else market.no_token_id
            price = market.yes_price if price_trend > 0 else market.no_price
            
            confidence = min(0.8, (volume_percentile - 80) / 20 + 0.4)
            edge_estimate = abs(price_trend) * 0.4
            
            return TradeSignal(
                market_id=market.id,
                token_id=token_id,
                side=side,
                confidence=confidence,
                edge_estimate=edge_estimate,
                suggested_price=price,
                suggested_size=40,
                strategy_name=self.name,
                reasoning=f"Volume breakout: {volume_percentile:.0f}th percentile with {price_trend:+.1%} price trend",
                timestamp=datetime.now(),
                metadata={
                    "volume_percentile": volume_percentile,
                    "price_trend": price_trend,
                    "current_volume": current_volume
                }
            )
            
        except Exception as e:
            logger.error(f"Error checking volume breakout: {e}")
            return None
    
    # Helper methods
    
    def _get_price_change_direction(self, history: List[Dict]) -> Optional[float]:
        """Get recent price change direction"""
        if len(history) < 6:
            return None
        
        old_price = history[-6]["yes_price"]
        new_price = history[-1]["yes_price"]
        
        return (new_price - old_price) / old_price
    
    def _calculate_potential_slippage(self, order_book: Dict, trade_size: float) -> float:
        """Calculate potential slippage for trade size"""
        try:
            # Simplified slippage calculation
            # In practice, would walk through order book
            
            bids = order_book.get("bids", [])
            asks = order_book.get("asks", [])
            
            if not bids or not asks:
                return 0.0
            
            top_bid = float(bids[0][0]) if bids else 0.0
            top_ask = float(asks[0][0]) if asks else 1.0
            
            spread = top_ask - top_bid
            
            # Estimate slippage as function of spread and trade size
            depth_factor = min(2.0, trade_size / 100)  # Assume $100 base depth
            slippage = spread * depth_factor
            
            return slippage
            
        except Exception as e:
            logger.error(f"Error calculating slippage: {e}")
            return 0.0
    
    def _estimate_fair_value_from_volume(self, history: List[Dict]) -> Optional[float]:
        """Estimate fair value based on volume-weighted price"""
        try:
            if len(history) < 24:
                return None
            
            # Volume-weighted average price over last 24 hours
            total_volume = 0
            weighted_sum = 0
            
            for i in range(min(24, len(history))):
                data = history[-(i+1)]
                volume = data.get("volume_1h", 0)
                price = data["yes_price"]
                
                total_volume += volume
                weighted_sum += volume * price
            
            if total_volume == 0:
                return None
            
            return weighted_sum / total_volume
            
        except Exception as e:
            logger.error(f"Error estimating fair value: {e}")
            return None
    
    def _calculate_price_trend(self, prices: List[float]) -> float:
        """Calculate price trend using linear regression"""
        try:
            if len(prices) < 3:
                return 0.0
            
            x = np.arange(len(prices))
            y = np.array(prices)
            
            # Simple linear regression
            slope = np.corrcoef(x, y)[0, 1] * (np.std(y) / np.std(x))
            
            # Normalize by time period
            return slope * len(prices)
            
        except Exception as e:
            logger.error(f"Error calculating price trend: {e}")
            return 0.0
    
    async def _analyze_current_volume_state(self, 
                                          market: Market,
                                          market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze current volume state for position management"""
        try:
            history = self.volume_history.get(market.id, [])
            
            if len(history) < 10:
                return {}
            
            # Check if volume surge has ended
            recent_volumes = [h["volume_1h"] for h in history[-6:]]  # Last 6 hours
            avg_recent = np.mean(recent_volumes) if recent_volumes else 0
            
            longer_volumes = [h["volume_1h"] for h in history[-24:-6]]  # Previous 18 hours
            avg_longer = np.mean(longer_volumes) if longer_volumes else 0
            
            volume_surge_ended = avg_recent < avg_longer * 0.7 if avg_longer > 0 else False
            
            # Check volume direction
            volume_trend = self._calculate_volume_trend(history[-12:])  # Last 12 hours
            
            analysis = {
                "volume_surge_ended": volume_surge_ended,
                "volume_trend": volume_trend,
                "current_liquidity": market.liquidity,
                "volume_against_position": False  # Would need position context
            }
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing current volume state: {e}")
            return {}
    
    def _calculate_volume_trend(self, history: List[Dict]) -> float:
        """Calculate volume trend"""
        try:
            if len(history) < 3:
                return 0.0
            
            volumes = [h["volume_1h"] for h in history]
            x = np.arange(len(volumes))
            
            if np.std(volumes) == 0:
                return 0.0
            
            correlation = np.corrcoef(x, volumes)[0, 1]
            return correlation
            
        except Exception as e:
            logger.error(f"Error calculating volume trend: {e}")
            return 0.0