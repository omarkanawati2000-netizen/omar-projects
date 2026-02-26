"""
Master Trading Orchestrator - Main coordination class for multiple trading strategies
Combines time decay and momentum strategies with unified risk management
"""

import asyncio
import logging
import json
import time
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor

from .config_manager import ConfigManager
from .risk_manager import RiskManager
from .signal_processor import SignalProcessor
from .execution_engine import ExecutionEngine
from .performance_tracker import PerformanceTracker
from .strategy_interface import StrategyInterface
from .monitoring_system import MonitoringSystem
from .error_handler import ErrorHandler


class OrchestratorState(Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    PAUSING = "pausing"
    PAUSED = "paused"
    STOPPING = "stopping"
    ERROR = "error"


@dataclass
class StrategyAllocation:
    strategy_name: str
    allocation_pct: float
    max_positions: int
    enabled: bool = True


@dataclass
class OrchestratorStatus:
    state: OrchestratorState
    total_pnl: float
    daily_pnl: float
    positions_count: int
    active_strategies: List[str]
    risk_utilization: float
    last_update: datetime
    errors: List[str]


class MasterTradingOrchestrator:
    """
    Master coordinator for multiple trading strategies with unified risk management,
    signal processing, execution, and monitoring.
    """
    
    def __init__(self, config_path: str = "config/orchestrator_config.json"):
        self.logger = self._setup_logging()
        self.config_manager = ConfigManager(config_path)
        self.config = self.config_manager.load_config()
        
        # Core components
        self.risk_manager = RiskManager(self.config['risk_management'])
        self.signal_processor = SignalProcessor(self.config['signal_processing'])
        self.execution_engine = ExecutionEngine(self.config['execution'])
        self.performance_tracker = PerformanceTracker(self.config['performance'])
        self.monitoring_system = MonitoringSystem(self.config['monitoring'])
        self.error_handler = ErrorHandler(self.config['error_handling'])
        
        # State management
        self.state = OrchestratorState.STOPPED
        self.strategies: Dict[str, StrategyInterface] = {}
        self.strategy_allocations: Dict[str, StrategyAllocation] = {}
        self.active_positions = {}
        self.last_heartbeat = datetime.now()
        
        # Performance tracking
        self.session_start_time = None
        self.total_trades = 0
        self.daily_pnl = 0.0
        self.total_pnl = 0.0
        
        # Control flags
        self._shutdown_event = asyncio.Event()
        self._pause_event = asyncio.Event()
        self._executor = ThreadPoolExecutor(max_workers=4)
        
        self.logger.info("Master Trading Orchestrator initialized")

    def _setup_logging(self) -> logging.Logger:
        """Setup comprehensive logging system"""
        logger = logging.getLogger('TradingOrchestrator')
        logger.setLevel(logging.INFO)
        
        # Create handlers
        file_handler = logging.FileHandler('logs/orchestrator.log')
        console_handler = logging.StreamHandler()
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger

    async def register_strategy(self, strategy: StrategyInterface, allocation_pct: float, max_positions: int = 5):
        """Register a trading strategy with the orchestrator"""
        try:
            strategy_name = strategy.get_name()
            self.strategies[strategy_name] = strategy
            self.strategy_allocations[strategy_name] = StrategyAllocation(
                strategy_name=strategy_name,
                allocation_pct=allocation_pct,
                max_positions=max_positions
            )
            
            # Initialize strategy with orchestrator callbacks
            await strategy.initialize(
                config=self.config['strategies'].get(strategy_name, {}),
                risk_callback=self.risk_manager.check_position_risk,
                execution_callback=self.execution_engine.place_order
            )
            
            self.logger.info(f"Strategy '{strategy_name}' registered with {allocation_pct}% allocation")
            
        except Exception as e:
            self.error_handler.handle_error(f"Failed to register strategy {strategy.get_name()}", e)
            raise

    async def start(self) -> bool:
        """Start the trading orchestrator"""
        try:
            self.state = OrchestratorState.STARTING
            self.logger.info("Starting Master Trading Orchestrator...")
            
            # Run morning readiness checklist
            if not await self._morning_readiness_check():
                self.state = OrchestratorState.ERROR
                return False
            
            # Start core components
            await self.risk_manager.start()
            await self.execution_engine.start()
            await self.performance_tracker.start()
            await self.monitoring_system.start()
            
            # Start all registered strategies
            for strategy_name, strategy in self.strategies.items():
                if self.strategy_allocations[strategy_name].enabled:
                    await strategy.start()
                    self.logger.info(f"Strategy '{strategy_name}' started")
            
            # Start main orchestration loop
            self.session_start_time = datetime.now()
            self.state = OrchestratorState.RUNNING
            
            # Start background tasks
            asyncio.create_task(self._orchestration_loop())
            asyncio.create_task(self._heartbeat_loop())
            asyncio.create_task(self._monitoring_loop())
            
            self.logger.info("Master Trading Orchestrator started successfully")
            return True
            
        except Exception as e:
            self.error_handler.handle_error("Failed to start orchestrator", e)
            self.state = OrchestratorState.ERROR
            return False

    async def stop(self) -> bool:
        """Stop the trading orchestrator gracefully"""
        try:
            self.state = OrchestratorState.STOPPING
            self.logger.info("Stopping Master Trading Orchestrator...")
            
            # Signal shutdown
            self._shutdown_event.set()
            
            # Stop all strategies
            for strategy_name, strategy in self.strategies.items():
                await strategy.stop()
                self.logger.info(f"Strategy '{strategy_name}' stopped")
            
            # Close all positions if configured
            if self.config['execution'].get('close_positions_on_stop', True):
                await self._close_all_positions()
            
            # Stop core components
            await self.execution_engine.stop()
            await self.risk_manager.stop()
            await self.performance_tracker.stop()
            await self.monitoring_system.stop()
            
            self.state = OrchestratorState.STOPPED
            self.logger.info("Master Trading Orchestrator stopped")
            return True
            
        except Exception as e:
            self.error_handler.handle_error("Failed to stop orchestrator", e)
            self.state = OrchestratorState.ERROR
            return False

    async def pause(self):
        """Pause trading operations"""
        self.state = OrchestratorState.PAUSING
        self._pause_event.set()
        
        # Pause all strategies
        for strategy in self.strategies.values():
            await strategy.pause()
        
        self.state = OrchestratorState.PAUSED
        self.logger.info("Trading operations paused")

    async def resume(self):
        """Resume trading operations"""
        self._pause_event.clear()
        
        # Resume all strategies
        for strategy in self.strategies.values():
            await strategy.resume()
        
        self.state = OrchestratorState.RUNNING
        self.logger.info("Trading operations resumed")

    async def _orchestration_loop(self):
        """Main orchestration loop - coordinates all strategies"""
        while not self._shutdown_event.is_set():
            try:
                if self.state != OrchestratorState.RUNNING:
                    await asyncio.sleep(1)
                    continue
                
                # Check if paused
                if self._pause_event.is_set():
                    await asyncio.sleep(1)
                    continue
                
                # Collect signals from all strategies
                all_signals = await self._collect_strategy_signals()
                
                # Process and prioritize signals
                processed_signals = await self.signal_processor.process_signals(all_signals)
                
                # Check portfolio-level risk
                for signal in processed_signals:
                    if await self.risk_manager.check_portfolio_risk(signal):
                        # Execute approved signals
                        await self._execute_signal(signal)
                
                # Update performance metrics
                await self._update_performance_metrics()
                
                # Small delay to prevent excessive CPU usage
                await asyncio.sleep(self.config['orchestration']['loop_delay_seconds'])
                
            except Exception as e:
                self.error_handler.handle_error("Error in orchestration loop", e)
                await asyncio.sleep(5)  # Longer delay on error

    async def _collect_strategy_signals(self) -> List[Dict]:
        """Collect signals from all active strategies"""
        signals = []
        
        for strategy_name, strategy in self.strategies.items():
            if not self.strategy_allocations[strategy_name].enabled:
                continue
                
            try:
                strategy_signals = await strategy.get_signals()
                for signal in strategy_signals:
                    signal['strategy'] = strategy_name
                    signal['allocation'] = self.strategy_allocations[strategy_name].allocation_pct
                signals.extend(strategy_signals)
                
            except Exception as e:
                self.error_handler.handle_error(f"Error collecting signals from {strategy_name}", e)
        
        return signals

    async def _execute_signal(self, signal: Dict):
        """Execute a trading signal through the execution engine"""
        try:
            # Calculate position size based on strategy allocation
            position_size = self.risk_manager.calculate_position_size(
                signal, self.strategy_allocations[signal['strategy']].allocation_pct
            )
            
            # Execute the trade
            execution_result = await self.execution_engine.execute_trade(
                symbol=signal['symbol'],
                side=signal['side'],
                quantity=position_size,
                order_type=signal.get('order_type', 'market'),
                strategy=signal['strategy']
            )
            
            if execution_result['success']:
                self.total_trades += 1
                self.logger.info(f"Executed signal from {signal['strategy']}: {signal['symbol']} {signal['side']}")
                
                # Update performance tracking
                await self.performance_tracker.record_trade(execution_result)
            
        except Exception as e:
            self.error_handler.handle_error(f"Failed to execute signal", e)

    async def _morning_readiness_check(self) -> bool:
        """Run comprehensive morning readiness checklist"""
        checklist = {
            "Market connectivity": False,
            "Risk limits validation": False,
            "Strategy initialization": False,
            "Portfolio sync": False,
            "Error recovery test": False
        }
        
        try:
            # Check market connectivity
            if await self.execution_engine.test_connectivity():
                checklist["Market connectivity"] = True
            
            # Validate risk limits
            if self.risk_manager.validate_limits():
                checklist["Risk limits validation"] = True
            
            # Check strategy initialization
            if all(strategy.is_initialized() for strategy in self.strategies.values()):
                checklist["Strategy initialization"] = True
            
            # Sync portfolio
            if await self.execution_engine.sync_portfolio():
                checklist["Portfolio sync"] = True
            
            # Test error recovery
            if await self.error_handler.test_recovery_systems():
                checklist["Error recovery test"] = True
            
            # Log results
            passed = sum(checklist.values())
            total = len(checklist)
            
            self.logger.info(f"Morning readiness check: {passed}/{total} passed")
            for check, status in checklist.items():
                self.logger.info(f"  {check}: {'PASS' if status else 'FAIL'}")
            
            return passed == total
            
        except Exception as e:
            self.error_handler.handle_error("Morning readiness check failed", e)
            return False

    async def _heartbeat_loop(self):
        """Monitor system health and send heartbeats"""
        while not self._shutdown_event.is_set():
            try:
                self.last_heartbeat = datetime.now()
                
                # Health checks
                health_status = await self._check_system_health()
                
                if not health_status['healthy']:
                    self.logger.warning(f"Health check failed: {health_status['issues']}")
                    
                    # Auto-recovery attempts
                    if health_status.get('auto_recoverable', False):
                        await self._attempt_auto_recovery(health_status['issues'])
                
                await asyncio.sleep(self.config['monitoring']['heartbeat_interval_seconds'])
                
            except Exception as e:
                self.error_handler.handle_error("Heartbeat loop error", e)
                await asyncio.sleep(30)

    async def _monitoring_loop(self):
        """Continuous monitoring and alerting"""
        while not self._shutdown_event.is_set():
            try:
                await self.monitoring_system.update_metrics({
                    'total_pnl': self.total_pnl,
                    'daily_pnl': self.daily_pnl,
                    'positions_count': len(self.active_positions),
                    'total_trades': self.total_trades,
                    'system_state': self.state.value,
                    'strategies_active': len([s for s in self.strategy_allocations.values() if s.enabled])
                })
                
                await asyncio.sleep(self.config['monitoring']['update_interval_seconds'])
                
            except Exception as e:
                self.error_handler.handle_error("Monitoring loop error", e)
                await asyncio.sleep(60)

    def get_status(self) -> OrchestratorStatus:
        """Get current orchestrator status"""
        return OrchestratorStatus(
            state=self.state,
            total_pnl=self.total_pnl,
            daily_pnl=self.daily_pnl,
            positions_count=len(self.active_positions),
            active_strategies=[name for name, alloc in self.strategy_allocations.items() if alloc.enabled],
            risk_utilization=self.risk_manager.get_risk_utilization(),
            last_update=datetime.now(),
            errors=self.error_handler.get_recent_errors()
        )

    async def update_strategy_allocation(self, strategy_name: str, allocation_pct: float):
        """Update strategy allocation percentage"""
        if strategy_name in self.strategy_allocations:
            old_allocation = self.strategy_allocations[strategy_name].allocation_pct
            self.strategy_allocations[strategy_name].allocation_pct = allocation_pct
            self.logger.info(f"Updated {strategy_name} allocation: {old_allocation}% -> {allocation_pct}%")

    async def enable_strategy(self, strategy_name: str):
        """Enable a strategy"""
        if strategy_name in self.strategy_allocations:
            self.strategy_allocations[strategy_name].enabled = True
            await self.strategies[strategy_name].start()
            self.logger.info(f"Strategy '{strategy_name}' enabled")

    async def disable_strategy(self, strategy_name: str):
        """Disable a strategy"""
        if strategy_name in self.strategy_allocations:
            self.strategy_allocations[strategy_name].enabled = False
            await self.strategies[strategy_name].stop()
            self.logger.info(f"Strategy '{strategy_name}' disabled")

    async def emergency_stop(self):
        """Emergency stop - immediate halt of all operations"""
        self.logger.critical("EMERGENCY STOP TRIGGERED")
        
        # Immediately stop all strategies
        for strategy in self.strategies.values():
            try:
                await strategy.emergency_stop()
            except:
                pass
        
        # Close all positions immediately
        await self._close_all_positions(emergency=True)
        
        self.state = OrchestratorState.STOPPED
        self._shutdown_event.set()

    async def _close_all_positions(self, emergency: bool = False):
        """Close all open positions"""
        try:
            positions = await self.execution_engine.get_positions()
            
            for position in positions:
                await self.execution_engine.close_position(
                    position['symbol'], 
                    position['quantity'],
                    emergency=emergency
                )
                
            self.logger.info(f"Closed {len(positions)} positions")
            
        except Exception as e:
            self.error_handler.handle_error("Failed to close positions", e)

    async def _check_system_health(self) -> Dict:
        """Comprehensive system health check"""
        health_issues = []
        
        try:
            # Check strategy health
            for name, strategy in self.strategies.items():
                if not await strategy.health_check():
                    health_issues.append(f"Strategy {name} unhealthy")
            
            # Check execution engine
            if not await self.execution_engine.health_check():
                health_issues.append("Execution engine unhealthy")
            
            # Check risk manager
            if not self.risk_manager.health_check():
                health_issues.append("Risk manager unhealthy")
            
            # Check market connectivity
            if not await self.execution_engine.test_connectivity():
                health_issues.append("Market connectivity lost")
            
            return {
                'healthy': len(health_issues) == 0,
                'issues': health_issues,
                'auto_recoverable': all('connectivity' not in issue.lower() for issue in health_issues)
            }
            
        except Exception as e:
            return {
                'healthy': False,
                'issues': [f"Health check error: {str(e)}"],
                'auto_recoverable': False
            }

    async def _attempt_auto_recovery(self, issues: List[str]):
        """Attempt automatic recovery from known issues"""
        for issue in issues:
            try:
                if "strategy" in issue.lower():
                    strategy_name = issue.split()[1]
                    if strategy_name in self.strategies:
                        await self.strategies[strategy_name].restart()
                        self.logger.info(f"Auto-recovered strategy: {strategy_name}")
                
                elif "execution engine" in issue.lower():
                    await self.execution_engine.restart()
                    self.logger.info("Auto-recovered execution engine")
                
            except Exception as e:
                self.logger.error(f"Auto-recovery failed for '{issue}': {e}")

    async def _update_performance_metrics(self):
        """Update real-time performance metrics"""
        try:
            current_pnl = await self.execution_engine.get_unrealized_pnl()
            self.total_pnl = current_pnl['total']
            self.daily_pnl = current_pnl['daily']
            
        except Exception as e:
            self.error_handler.handle_error("Failed to update performance metrics", e)

    def __del__(self):
        """Cleanup on orchestrator destruction"""
        if hasattr(self, '_executor'):
            self._executor.shutdown(wait=True)