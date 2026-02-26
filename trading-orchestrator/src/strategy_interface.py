"""
Strategy Interface - Abstract base class for trading strategies
Defines the contract that all trading strategies must implement
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass


@dataclass
class StrategySignal:
    """Standard signal format for strategy communication"""
    symbol: str
    side: str  # 'buy' or 'sell'
    strength: float  # 0.0 to 1.0
    confidence: float  # 0.0 to 1.0
    price: Optional[float] = None
    quantity: Optional[float] = None
    order_type: str = "market"
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    risk_score: float = 0.5
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class StrategyInterface(ABC):
    """
    Abstract base class that defines the interface for all trading strategies.
    Ensures consistent integration with the Master Trading Orchestrator.
    """
    
    def __init__(self):
        self.name = ""
        self.enabled = False
        self.config = {}
        self.risk_callback = None
        self.execution_callback = None
        self.logger = None
        self._initialized = False
        self._running = False
        self._paused = False
    
    @abstractmethod
    async def initialize(self, config: Dict[str, Any], 
                        risk_callback: Optional[Callable] = None,
                        execution_callback: Optional[Callable] = None) -> bool:
        """
        Initialize the strategy with configuration and callbacks
        
        Args:
            config: Strategy-specific configuration
            risk_callback: Function to check risk before trades
            execution_callback: Function to execute trades
            
        Returns:
            bool: True if initialization successful
        """
        pass
    
    @abstractmethod
    async def start(self) -> bool:
        """
        Start the strategy's main loop
        
        Returns:
            bool: True if started successfully
        """
        pass
    
    @abstractmethod
    async def stop(self) -> bool:
        """
        Stop the strategy gracefully
        
        Returns:
            bool: True if stopped successfully
        """
        pass
    
    @abstractmethod
    async def pause(self):
        """Pause strategy execution"""
        pass
    
    @abstractmethod
    async def resume(self):
        """Resume strategy execution"""
        pass
    
    @abstractmethod
    async def get_signals(self) -> List[StrategySignal]:
        """
        Get current trading signals from the strategy
        
        Returns:
            List[StrategySignal]: List of current signals
        """
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """
        Perform health check on the strategy
        
        Returns:
            bool: True if strategy is healthy
        """
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """
        Get the strategy name
        
        Returns:
            str: Strategy name
        """
        pass
    
    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """
        Get current strategy status and metrics
        
        Returns:
            Dict[str, Any]: Status information
        """
        pass
    
    async def emergency_stop(self):
        """Emergency stop - immediate halt of all operations"""
        await self.stop()
    
    async def restart(self):
        """Restart the strategy"""
        await self.stop()
        await self.start()
    
    def is_initialized(self) -> bool:
        """Check if strategy is initialized"""
        return self._initialized
    
    def is_running(self) -> bool:
        """Check if strategy is running"""
        return self._running
    
    def is_paused(self) -> bool:
        """Check if strategy is paused"""
        return self._paused
    
    async def update_config(self, config: Dict[str, Any]):
        """Update strategy configuration"""
        self.config.update(config)
    
    def validate_signal(self, signal: StrategySignal) -> bool:
        """
        Validate a signal before sending to orchestrator
        
        Args:
            signal: The signal to validate
            
        Returns:
            bool: True if signal is valid
        """
        # Basic validation
        if not signal.symbol or not signal.side:
            return False
        
        if signal.side not in ['buy', 'sell']:
            return False
        
        if not (0.0 <= signal.strength <= 1.0):
            return False
        
        if not (0.0 <= signal.confidence <= 1.0):
            return False
        
        if signal.price is not None and signal.price <= 0:
            return False
        
        if signal.quantity is not None and signal.quantity <= 0:
            return False
        
        return True