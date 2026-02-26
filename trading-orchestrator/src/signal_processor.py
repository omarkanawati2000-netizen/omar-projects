"""
Signal Processor - Advanced signal integration, prioritization, and conflict resolution
Combines signals from multiple strategies with intelligent conflict handling
"""

import asyncio
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json


class SignalType(Enum):
    BUY = "buy"
    SELL = "sell"
    CLOSE = "close"
    HOLD = "hold"


class ConflictResolution(Enum):
    PRIORITY = "priority"
    AVERAGE = "average"
    NEWEST = "newest"
    STRONGEST = "strongest"
    WEIGHTED_AVERAGE = "weighted_average"


@dataclass
class ProcessedSignal:
    symbol: str
    signal_type: SignalType
    strength: float
    price: float
    quantity: float
    strategy: str
    timestamp: datetime
    priority: int
    confidence: float
    risk_score: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SignalConflict:
    symbol: str
    conflicting_signals: List[ProcessedSignal]
    resolution_method: ConflictResolution
    resolved_signal: Optional[ProcessedSignal]
    confidence_penalty: float


class SignalProcessor:
    """
    Advanced signal processing system that integrates multiple strategy signals,
    resolves conflicts, and prioritizes execution orders.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger('SignalProcessor')
        self.config = config
        
        # Configuration
        self.conflict_resolution = ConflictResolution(config.get('conflict_resolution', 'priority'))
        self.signal_timeout_seconds = config.get('signal_timeout_seconds', 300)
        self.min_signal_strength = config.get('min_signal_strength', 0.6)
        
        # Strategy priorities (higher number = higher priority)
        self.strategy_priorities = config.get('strategy_priorities', {
            'momentum': 10,
            'time_decay': 8,
            'mean_reversion': 6,
            'arbitrage': 15
        })
        
        # Signal processing state
        self.active_signals: Dict[str, List[ProcessedSignal]] = {}
        self.signal_history = []
        self.conflict_history = []
        self.processing_stats = {
            'total_signals': 0,
            'conflicts_resolved': 0,
            'signals_filtered': 0,
            'execution_approved': 0
        }
        
        # Signal correlation tracking
        self.signal_correlations = {}
        self.strategy_performance = {}
        
    async def process_signals(self, raw_signals: List[Dict[str, Any]]) -> List[ProcessedSignal]:
        """
        Main signal processing pipeline:
        1. Parse and validate raw signals
        2. Filter by strength and quality
        3. Detect and resolve conflicts
        4. Prioritize and rank signals
        5. Return approved execution signals
        """
        try:
            if not raw_signals:
                return []
            
            # Parse raw signals
            parsed_signals = await self._parse_raw_signals(raw_signals)
            
            # Filter signals by quality and strength
            filtered_signals = await self._filter_signals(parsed_signals)
            
            # Remove expired signals
            active_signals = await self._remove_expired_signals(filtered_signals)
            
            # Detect conflicts between signals
            conflicts = await self._detect_conflicts(active_signals)
            
            # Resolve conflicts
            resolved_signals = await self._resolve_conflicts(conflicts, active_signals)
            
            # Prioritize signals
            prioritized_signals = await self._prioritize_signals(resolved_signals)
            
            # Update processing statistics
            self._update_processing_stats(raw_signals, prioritized_signals)
            
            # Store signal history
            self._store_signal_history(prioritized_signals)
            
            self.logger.info(f"Processed {len(raw_signals)} raw signals -> {len(prioritized_signals)} execution signals")
            
            return prioritized_signals
            
        except Exception as e:
            self.logger.error(f"Error processing signals: {e}")
            return []
    
    async def _parse_raw_signals(self, raw_signals: List[Dict[str, Any]]) -> List[ProcessedSignal]:
        """Parse and validate raw signals from strategies"""
        parsed_signals = []
        
        for signal_data in raw_signals:
            try:
                # Validate required fields
                required_fields = ['symbol', 'side', 'strength', 'strategy']
                if not all(field in signal_data for field in required_fields):
                    self.logger.warning(f"Signal missing required fields: {signal_data}")
                    continue
                
                # Parse signal type
                signal_type = SignalType(signal_data['side'].lower())
                
                # Create processed signal
                processed_signal = ProcessedSignal(
                    symbol=signal_data['symbol'],
                    signal_type=signal_type,
                    strength=float(signal_data['strength']),
                    price=float(signal_data.get('price', 0)),
                    quantity=float(signal_data.get('quantity', 0)),
                    strategy=signal_data['strategy'],
                    timestamp=datetime.now(),
                    priority=self.strategy_priorities.get(signal_data['strategy'], 5),
                    confidence=float(signal_data.get('confidence', 0.5)),
                    risk_score=float(signal_data.get('risk_score', 0.5)),
                    metadata=signal_data.get('metadata', {})
                )
                
                parsed_signals.append(processed_signal)
                
            except Exception as e:
                self.logger.warning(f"Failed to parse signal {signal_data}: {e}")
                continue
        
        return parsed_signals
    
    async def _filter_signals(self, signals: List[ProcessedSignal]) -> List[ProcessedSignal]:
        """Filter signals by quality criteria"""
        filtered_signals = []
        
        for signal in signals:
            try:
                # Filter by minimum strength
                if signal.strength < self.min_signal_strength:
                    self.logger.debug(f"Signal filtered: strength {signal.strength} below minimum {self.min_signal_strength}")
                    continue
                
                # Filter by confidence level
                min_confidence = self.config.get('min_confidence', 0.3)
                if signal.confidence < min_confidence:
                    self.logger.debug(f"Signal filtered: confidence {signal.confidence} below minimum {min_confidence}")
                    continue
                
                # Filter by risk score
                max_risk_score = self.config.get('max_risk_score', 0.8)
                if signal.risk_score > max_risk_score:
                    self.logger.debug(f"Signal filtered: risk score {signal.risk_score} above maximum {max_risk_score}")
                    continue
                
                # Check signal freshness
                signal_age = (datetime.now() - signal.timestamp).total_seconds()
                if signal_age > self.signal_timeout_seconds:
                    self.logger.debug(f"Signal filtered: age {signal_age}s exceeds timeout {self.signal_timeout_seconds}s")
                    continue
                
                # Strategy-specific filtering
                if not await self._strategy_specific_filter(signal):
                    continue
                
                filtered_signals.append(signal)
                
            except Exception as e:
                self.logger.warning(f"Error filtering signal {signal.symbol}: {e}")
                continue
        
        return filtered_signals
    
    async def _strategy_specific_filter(self, signal: ProcessedSignal) -> bool:
        """Apply strategy-specific filtering rules"""
        strategy = signal.strategy
        
        # Time decay strategy filters
        if strategy == 'time_decay':
            # Require minimum time to expiration
            dte = signal.metadata.get('days_to_expiration', 0)
            if dte < 7 or dte > 45:
                self.logger.debug(f"Time decay signal filtered: DTE {dte} outside range [7, 45]")
                return False
            
            # Require minimum theta threshold
            theta = signal.metadata.get('theta', 0)
            if theta > -0.05:
                self.logger.debug(f"Time decay signal filtered: theta {theta} not negative enough")
                return False
        
        # Momentum strategy filters
        elif strategy == 'momentum':
            # Require minimum momentum strength
            momentum = signal.metadata.get('momentum_score', 0)
            if abs(momentum) < 0.02:
                self.logger.debug(f"Momentum signal filtered: momentum {momentum} below threshold")
                return False
            
            # Check volume confirmation
            volume_ratio = signal.metadata.get('volume_ratio', 1.0)
            if volume_ratio < 1.2:
                self.logger.debug(f"Momentum signal filtered: insufficient volume {volume_ratio}")
                return False
        
        return True
    
    async def _remove_expired_signals(self, signals: List[ProcessedSignal]) -> List[ProcessedSignal]:
        """Remove expired signals and clean up active signals tracking"""
        current_time = datetime.now()
        active_signals = []
        
        for signal in signals:
            signal_age = (current_time - signal.timestamp).total_seconds()
            if signal_age <= self.signal_timeout_seconds:
                active_signals.append(signal)
        
        # Update active signals tracking
        self.active_signals = {}
        for signal in active_signals:
            if signal.symbol not in self.active_signals:
                self.active_signals[signal.symbol] = []
            self.active_signals[signal.symbol].append(signal)
        
        return active_signals
    
    async def _detect_conflicts(self, signals: List[ProcessedSignal]) -> List[SignalConflict]:
        """Detect conflicts between signals for the same symbol"""
        conflicts = []
        symbol_signals = {}
        
        # Group signals by symbol
        for signal in signals:
            if signal.symbol not in symbol_signals:
                symbol_signals[signal.symbol] = []
            symbol_signals[signal.symbol].append(signal)
        
        # Check for conflicts within each symbol
        for symbol, symbol_signal_list in symbol_signals.items():
            if len(symbol_signal_list) <= 1:
                continue
            
            # Check for opposing signals
            buy_signals = [s for s in symbol_signal_list if s.signal_type == SignalType.BUY]
            sell_signals = [s for s in symbol_signal_list if s.signal_type == SignalType.SELL]
            
            if buy_signals and sell_signals:
                # Direct conflict between buy and sell
                conflicting_signals = buy_signals + sell_signals
                conflicts.append(SignalConflict(
                    symbol=symbol,
                    conflicting_signals=conflicting_signals,
                    resolution_method=self.conflict_resolution,
                    resolved_signal=None,
                    confidence_penalty=0.2
                ))
            
            # Check for multiple signals of the same type from different strategies
            elif len(buy_signals) > 1:
                conflicts.append(SignalConflict(
                    symbol=symbol,
                    conflicting_signals=buy_signals,
                    resolution_method=self.conflict_resolution,
                    resolved_signal=None,
                    confidence_penalty=0.1
                ))
            
            elif len(sell_signals) > 1:
                conflicts.append(SignalConflict(
                    symbol=symbol,
                    conflicting_signals=sell_signals,
                    resolution_method=self.conflict_resolution,
                    resolved_signal=None,
                    confidence_penalty=0.1
                ))
        
        return conflicts
    
    async def _resolve_conflicts(self, conflicts: List[SignalConflict], all_signals: List[ProcessedSignal]) -> List[ProcessedSignal]:
        """Resolve signal conflicts using configured resolution method"""
        resolved_signals = []
        conflicted_symbols = set()
        
        for conflict in conflicts:
            try:
                conflicted_symbols.add(conflict.symbol)
                
                if conflict.resolution_method == ConflictResolution.PRIORITY:
                    resolved_signal = await self._resolve_by_priority(conflict)
                elif conflict.resolution_method == ConflictResolution.AVERAGE:
                    resolved_signal = await self._resolve_by_average(conflict)
                elif conflict.resolution_method == ConflictResolution.NEWEST:
                    resolved_signal = await self._resolve_by_newest(conflict)
                elif conflict.resolution_method == ConflictResolution.STRONGEST:
                    resolved_signal = await self._resolve_by_strongest(conflict)
                elif conflict.resolution_method == ConflictResolution.WEIGHTED_AVERAGE:
                    resolved_signal = await self._resolve_by_weighted_average(conflict)
                else:
                    resolved_signal = await self._resolve_by_priority(conflict)
                
                if resolved_signal:
                    # Apply confidence penalty
                    resolved_signal.confidence *= (1.0 - conflict.confidence_penalty)
                    resolved_signals.append(resolved_signal)
                    conflict.resolved_signal = resolved_signal
                
                # Store conflict in history
                self.conflict_history.append(conflict)
                
            except Exception as e:
                self.logger.error(f"Error resolving conflict for {conflict.symbol}: {e}")
        
        # Add non-conflicted signals
        for signal in all_signals:
            if signal.symbol not in conflicted_symbols:
                resolved_signals.append(signal)
        
        return resolved_signals
    
    async def _resolve_by_priority(self, conflict: SignalConflict) -> Optional[ProcessedSignal]:
        """Resolve conflict by strategy priority"""
        highest_priority_signal = max(conflict.conflicting_signals, key=lambda s: s.priority)
        
        self.logger.info(f"Resolved conflict for {conflict.symbol} by priority: {highest_priority_signal.strategy}")
        return highest_priority_signal
    
    async def _resolve_by_average(self, conflict: SignalConflict) -> Optional[ProcessedSignal]:
        """Resolve conflict by averaging signal parameters"""
        signals = conflict.conflicting_signals
        
        # Only average if signals are of the same type
        signal_types = set(s.signal_type for s in signals)
        if len(signal_types) > 1:
            # Fall back to priority resolution for opposing signals
            return await self._resolve_by_priority(conflict)
        
        # Average the signals
        avg_strength = np.mean([s.strength for s in signals])
        avg_confidence = np.mean([s.confidence for s in signals])
        avg_risk_score = np.mean([s.risk_score for s in signals])
        
        # Use the highest priority strategy as the base
        base_signal = max(signals, key=lambda s: s.priority)
        
        resolved_signal = ProcessedSignal(
            symbol=base_signal.symbol,
            signal_type=base_signal.signal_type,
            strength=avg_strength,
            price=base_signal.price,
            quantity=base_signal.quantity,
            strategy=f"averaged_{base_signal.strategy}",
            timestamp=datetime.now(),
            priority=base_signal.priority,
            confidence=avg_confidence,
            risk_score=avg_risk_score,
            metadata={'averaged_from': [s.strategy for s in signals]}
        )
        
        self.logger.info(f"Resolved conflict for {conflict.symbol} by averaging {len(signals)} signals")
        return resolved_signal
    
    async def _resolve_by_newest(self, conflict: SignalConflict) -> Optional[ProcessedSignal]:
        """Resolve conflict by selecting the newest signal"""
        newest_signal = max(conflict.conflicting_signals, key=lambda s: s.timestamp)
        
        self.logger.info(f"Resolved conflict for {conflict.symbol} by newest: {newest_signal.strategy}")
        return newest_signal
    
    async def _resolve_by_strongest(self, conflict: SignalConflict) -> Optional[ProcessedSignal]:
        """Resolve conflict by selecting the strongest signal"""
        strongest_signal = max(conflict.conflicting_signals, key=lambda s: s.strength)
        
        self.logger.info(f"Resolved conflict for {conflict.symbol} by strength: {strongest_signal.strategy}")
        return strongest_signal
    
    async def _resolve_by_weighted_average(self, conflict: SignalConflict) -> Optional[ProcessedSignal]:
        """Resolve conflict using weighted average based on strength and confidence"""
        signals = conflict.conflicting_signals
        
        # Only average if signals are of the same type
        signal_types = set(s.signal_type for s in signals)
        if len(signal_types) > 1:
            return await self._resolve_by_priority(conflict)
        
        # Calculate weights based on strength * confidence
        weights = [s.strength * s.confidence for s in signals]
        total_weight = sum(weights)
        
        if total_weight == 0:
            return await self._resolve_by_priority(conflict)
        
        # Normalize weights
        normalized_weights = [w / total_weight for w in weights]
        
        # Calculate weighted averages
        weighted_strength = sum(w * s.strength for w, s in zip(normalized_weights, signals))
        weighted_confidence = sum(w * s.confidence for w, s in zip(normalized_weights, signals))
        weighted_risk = sum(w * s.risk_score for w, s in zip(normalized_weights, signals))
        
        # Use the signal with highest weight as base
        max_weight_idx = normalized_weights.index(max(normalized_weights))
        base_signal = signals[max_weight_idx]
        
        resolved_signal = ProcessedSignal(
            symbol=base_signal.symbol,
            signal_type=base_signal.signal_type,
            strength=weighted_strength,
            price=base_signal.price,
            quantity=base_signal.quantity,
            strategy=f"weighted_{base_signal.strategy}",
            timestamp=datetime.now(),
            priority=base_signal.priority,
            confidence=weighted_confidence,
            risk_score=weighted_risk,
            metadata={'weighted_from': [(s.strategy, w) for s, w in zip(signals, normalized_weights)]}
        )
        
        self.logger.info(f"Resolved conflict for {conflict.symbol} by weighted average")
        return resolved_signal
    
    async def _prioritize_signals(self, signals: List[ProcessedSignal]) -> List[ProcessedSignal]:
        """Prioritize and rank signals for execution"""
        if not signals:
            return []
        
        # Calculate priority scores
        for signal in signals:
            priority_score = self._calculate_priority_score(signal)
            signal.metadata['priority_score'] = priority_score
        
        # Sort by priority score (highest first)
        prioritized_signals = sorted(signals, key=lambda s: s.metadata['priority_score'], reverse=True)
        
        # Apply position limits and diversification
        final_signals = await self._apply_diversification_limits(prioritized_signals)
        
        return final_signals
    
    def _calculate_priority_score(self, signal: ProcessedSignal) -> float:
        """Calculate composite priority score for signal ranking"""
        # Base score from strategy priority
        base_score = signal.priority * 10
        
        # Strength multiplier (0.5 to 1.5)
        strength_multiplier = 0.5 + signal.strength
        
        # Confidence boost
        confidence_boost = signal.confidence * 20
        
        # Risk penalty
        risk_penalty = signal.risk_score * 30
        
        # Time decay penalty (newer signals get slight boost)
        age_seconds = (datetime.now() - signal.timestamp).total_seconds()
        time_penalty = min(age_seconds / 60, 5)  # Max 5 point penalty after 5 minutes
        
        # Strategy performance modifier
        strategy_performance = self.strategy_performance.get(signal.strategy, 0.0)
        performance_modifier = strategy_performance * 10
        
        # Final score calculation
        priority_score = (base_score * strength_multiplier + 
                         confidence_boost - 
                         risk_penalty - 
                         time_penalty + 
                         performance_modifier)
        
        return max(priority_score, 0.0)
    
    async def _apply_diversification_limits(self, signals: List[ProcessedSignal]) -> List[ProcessedSignal]:
        """Apply diversification and position limits"""
        # Configuration for limits
        max_signals_per_strategy = self.config.get('max_signals_per_strategy', 5)
        max_signals_per_symbol = self.config.get('max_signals_per_symbol', 1)
        max_total_signals = self.config.get('max_total_signals', 10)
        
        final_signals = []
        strategy_counts = {}
        symbol_counts = {}
        
        for signal in signals:
            # Check strategy limit
            strategy_count = strategy_counts.get(signal.strategy, 0)
            if strategy_count >= max_signals_per_strategy:
                continue
            
            # Check symbol limit
            symbol_count = symbol_counts.get(signal.symbol, 0)
            if symbol_count >= max_signals_per_symbol:
                continue
            
            # Check total limit
            if len(final_signals) >= max_total_signals:
                break
            
            # Add signal
            final_signals.append(signal)
            strategy_counts[signal.strategy] = strategy_count + 1
            symbol_counts[signal.symbol] = symbol_count + 1
        
        return final_signals
    
    def _update_processing_stats(self, raw_signals: List[Dict], final_signals: List[ProcessedSignal]):
        """Update processing statistics"""
        self.processing_stats['total_signals'] += len(raw_signals)
        self.processing_stats['execution_approved'] += len(final_signals)
        self.processing_stats['signals_filtered'] += len(raw_signals) - len(final_signals)
    
    def _store_signal_history(self, signals: List[ProcessedSignal]):
        """Store signal history for analysis"""
        for signal in signals:
            self.signal_history.append({
                'timestamp': signal.timestamp,
                'symbol': signal.symbol,
                'signal_type': signal.signal_type.value,
                'strength': signal.strength,
                'strategy': signal.strategy,
                'priority_score': signal.metadata.get('priority_score', 0)
            })
        
        # Keep only last 1000 signals
        if len(self.signal_history) > 1000:
            self.signal_history = self.signal_history[-1000:]
    
    def get_processing_stats(self) -> Dict[str, Any]:
        """Get signal processing statistics"""
        stats = self.processing_stats.copy()
        
        # Add calculated metrics
        if stats['total_signals'] > 0:
            stats['approval_rate'] = stats['execution_approved'] / stats['total_signals']
            stats['filter_rate'] = stats['signals_filtered'] / stats['total_signals']
        else:
            stats['approval_rate'] = 0.0
            stats['filter_rate'] = 0.0
        
        stats['conflicts_resolved'] = len(self.conflict_history)
        
        return stats
    
    def get_strategy_signal_counts(self) -> Dict[str, int]:
        """Get signal counts by strategy"""
        strategy_counts = {}
        for signal_data in self.signal_history:
            strategy = signal_data['strategy']
            strategy_counts[strategy] = strategy_counts.get(strategy, 0) + 1
        
        return strategy_counts
    
    def update_strategy_performance(self, strategy: str, performance_score: float):
        """Update strategy performance for signal prioritization"""
        self.strategy_performance[strategy] = performance_score
        self.logger.info(f"Updated {strategy} performance score: {performance_score:.3f}")
    
    def get_recent_conflicts(self, hours: int = 24) -> List[SignalConflict]:
        """Get recent signal conflicts"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        recent_conflicts = []
        for conflict in self.conflict_history:
            # Check if any signal in the conflict is recent
            if any(signal.timestamp >= cutoff_time for signal in conflict.conflicting_signals):
                recent_conflicts.append(conflict)
        
        return recent_conflicts
    
    def clear_old_data(self, days: int = 7):
        """Clear old signal data to free memory"""
        cutoff_time = datetime.now() - timedelta(days=days)
        
        # Clear old signal history
        self.signal_history = [
            signal for signal in self.signal_history 
            if signal['timestamp'] >= cutoff_time
        ]
        
        # Clear old conflicts
        self.conflict_history = [
            conflict for conflict in self.conflict_history 
            if any(signal.timestamp >= cutoff_time for signal in conflict.conflicting_signals)
        ]
        
        self.logger.info(f"Cleared signal data older than {days} days")
    
    def export_signal_analysis(self) -> Dict[str, Any]:
        """Export comprehensive signal analysis data"""
        return {
            'processing_stats': self.get_processing_stats(),
            'strategy_counts': self.get_strategy_signal_counts(),
            'recent_conflicts': len(self.get_recent_conflicts()),
            'active_signals_count': sum(len(signals) for signals in self.active_signals.values()),
            'strategy_performance': self.strategy_performance.copy(),
            'config': {
                'conflict_resolution': self.conflict_resolution.value,
                'min_signal_strength': self.min_signal_strength,
                'signal_timeout_seconds': self.signal_timeout_seconds
            }
        }