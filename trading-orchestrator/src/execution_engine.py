"""
Execution Engine - Unified order management and trade execution with slippage protection
Handles order routing, position tracking, and execution optimization
"""

import asyncio
import logging
import uuid
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json
import numpy as np
import time


class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class OrderStatus(Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"


class OrderSide(Enum):
    BUY = "buy"
    SELL = "sell"


@dataclass
class Order:
    id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: Optional[float] = None
    stop_price: Optional[float] = None
    strategy: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: float = 0.0
    average_fill_price: float = 0.0
    commission: float = 0.0
    slippage: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Position:
    symbol: str
    quantity: float
    average_price: float
    market_price: float
    unrealized_pnl: float
    realized_pnl: float
    strategy: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecutionResult:
    success: bool
    order_id: str
    filled_quantity: float
    average_price: float
    total_cost: float
    commission: float
    slippage: float
    execution_time_ms: float
    error_message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class ExecutionEngine:
    """
    Advanced execution engine with intelligent order routing, slippage protection,
    and comprehensive position tracking.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger('ExecutionEngine')
        self.config = config
        
        # Configuration
        self.broker = config.get('broker', 'interactive_brokers')
        self.account_id = config.get('account_id', '')
        self.slippage_tolerance = config.get('slippage_tolerance', 0.001)
        self.timeout_seconds = config.get('timeout_seconds', 30)
        self.retry_attempts = config.get('retry_attempts', 3)
        self.order_type_default = config.get('order_type_default', 'market')
        
        # State tracking
        self.orders: Dict[str, Order] = {}
        self.positions: Dict[str, Position] = {}
        self.execution_history = []
        
        # Performance metrics
        self.total_trades = 0
        self.total_volume = 0.0
        self.total_commission = 0.0
        self.total_slippage = 0.0
        self.average_execution_time = 0.0
        
        # Market data cache for pricing
        self.market_data_cache = {}
        self.price_feed_connected = False
        
        # Order management
        self.pending_orders = {}
        self.order_queue = asyncio.Queue()
        self.execution_lock = asyncio.Lock()
        
        # Emergency controls
        self.kill_switch_active = False
        self.max_order_size = config.get('max_order_size', 1000000)
        
    async def start(self):
        """Initialize the execution engine"""
        try:
            await self._initialize_broker_connection()
            await self._start_order_processor()
            await self._start_position_monitor()
            
            self.logger.info(f"Execution Engine started with broker: {self.broker}")
            
        except Exception as e:
            self.logger.error(f"Failed to start Execution Engine: {e}")
            raise
    
    async def stop(self):
        """Cleanup execution engine resources"""
        try:
            # Cancel all pending orders
            await self._cancel_all_pending_orders()
            
            # Disconnect from broker
            await self._disconnect_broker()
            
            self.logger.info("Execution Engine stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping Execution Engine: {e}")
    
    async def _initialize_broker_connection(self):
        """Initialize connection to the broker"""
        if self.broker == 'interactive_brokers':
            await self._connect_interactive_brokers()
        elif self.broker == 'alpaca':
            await self._connect_alpaca()
        elif self.broker == 'paper':
            await self._connect_paper_trading()
        else:
            raise ValueError(f"Unsupported broker: {self.broker}")
    
    async def _connect_interactive_brokers(self):
        """Connect to Interactive Brokers TWS/Gateway"""
        # Placeholder for IB connection
        # In practice, this would use ibapi or similar
        self.price_feed_connected = True
        self.logger.info("Connected to Interactive Brokers (placeholder)")
    
    async def _connect_alpaca(self):
        """Connect to Alpaca trading API"""
        # Placeholder for Alpaca connection
        # In practice, this would use alpaca-trade-api
        self.price_feed_connected = True
        self.logger.info("Connected to Alpaca (placeholder)")
    
    async def _connect_paper_trading(self):
        """Connect to paper trading simulator"""
        self.price_feed_connected = True
        self.logger.info("Connected to paper trading simulator")
    
    async def _disconnect_broker(self):
        """Disconnect from broker"""
        self.price_feed_connected = False
        self.logger.info("Disconnected from broker")
    
    async def _start_order_processor(self):
        """Start the order processing task"""
        asyncio.create_task(self._process_order_queue())
    
    async def _start_position_monitor(self):
        """Start position monitoring task"""
        asyncio.create_task(self._monitor_positions())
    
    async def execute_trade(self, symbol: str, side: str, quantity: float, 
                          order_type: str = None, price: float = None, 
                          strategy: str = "", timeout: int = None) -> ExecutionResult:
        """
        Execute a trade with comprehensive error handling and slippage protection
        """
        try:
            start_time = time.time()
            
            # Validate inputs
            if not await self._validate_trade_inputs(symbol, side, quantity, order_type, price):
                return ExecutionResult(
                    success=False,
                    order_id="",
                    filled_quantity=0,
                    average_price=0,
                    total_cost=0,
                    commission=0,
                    slippage=0,
                    execution_time_ms=0,
                    error_message="Invalid trade inputs"
                )
            
            # Check kill switch
            if self.kill_switch_active:
                return ExecutionResult(
                    success=False,
                    order_id="",
                    filled_quantity=0,
                    average_price=0,
                    total_cost=0,
                    commission=0,
                    slippage=0,
                    execution_time_ms=0,
                    error_message="Kill switch is active"
                )
            
            # Create order
            order = await self._create_order(symbol, side, quantity, order_type, price, strategy)
            
            # Execute the order
            execution_result = await self._execute_order_with_retry(order, timeout)
            
            # Calculate execution time
            execution_time = (time.time() - start_time) * 1000
            execution_result.execution_time_ms = execution_time
            
            # Update metrics
            await self._update_execution_metrics(execution_result)
            
            # Store execution history
            self._store_execution_history(order, execution_result)
            
            return execution_result
            
        except Exception as e:
            self.logger.error(f"Error executing trade {symbol} {side} {quantity}: {e}")
            return ExecutionResult(
                success=False,
                order_id="",
                filled_quantity=0,
                average_price=0,
                total_cost=0,
                commission=0,
                slippage=0,
                execution_time_ms=0,
                error_message=str(e)
            )
    
    async def _validate_trade_inputs(self, symbol: str, side: str, quantity: float, 
                                   order_type: str, price: float) -> bool:
        """Validate trade input parameters"""
        try:
            # Check symbol
            if not symbol or len(symbol) < 1:
                self.logger.error("Invalid symbol")
                return False
            
            # Check side
            if side.lower() not in ['buy', 'sell']:
                self.logger.error(f"Invalid side: {side}")
                return False
            
            # Check quantity
            if quantity <= 0:
                self.logger.error(f"Invalid quantity: {quantity}")
                return False
            
            # Check maximum order size
            current_price = await self._get_current_price(symbol)
            order_value = quantity * current_price
            
            if order_value > self.max_order_size:
                self.logger.error(f"Order value ${order_value:,.2f} exceeds maximum ${self.max_order_size:,.2f}")
                return False
            
            # Check order type
            order_type = order_type or self.order_type_default
            if order_type not in [ot.value for ot in OrderType]:
                self.logger.error(f"Invalid order type: {order_type}")
                return False
            
            # Check price for limit orders
            if order_type in ['limit', 'stop_limit'] and (price is None or price <= 0):
                self.logger.error(f"Invalid price for {order_type} order: {price}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating trade inputs: {e}")
            return False
    
    async def _create_order(self, symbol: str, side: str, quantity: float, 
                          order_type: str, price: float, strategy: str) -> Order:
        """Create a new order object"""
        order_id = str(uuid.uuid4())
        
        order = Order(
            id=order_id,
            symbol=symbol,
            side=OrderSide(side.lower()),
            order_type=OrderType(order_type or self.order_type_default),
            quantity=quantity,
            price=price,
            strategy=strategy
        )
        
        # Set stop price for stop orders
        if order.order_type in [OrderType.STOP, OrderType.STOP_LIMIT]:
            order.stop_price = price
            if order.order_type == OrderType.STOP_LIMIT:
                # Set limit price slightly better than stop price
                offset = 0.01 if order.side == OrderSide.BUY else -0.01
                order.price = price + offset
        
        # For market orders, get current price for reference
        if order.order_type == OrderType.MARKET:
            order.price = await self._get_current_price(symbol)
        
        self.orders[order_id] = order
        return order
    
    async def _execute_order_with_retry(self, order: Order, timeout: int = None) -> ExecutionResult:
        """Execute order with retry logic"""
        timeout = timeout or self.timeout_seconds
        attempts = 0
        last_error = ""
        
        async with self.execution_lock:
            while attempts < self.retry_attempts:
                try:
                    attempts += 1
                    
                    # Check for slippage protection before execution
                    if not await self._check_slippage_protection(order):
                        return ExecutionResult(
                            success=False,
                            order_id=order.id,
                            filled_quantity=0,
                            average_price=0,
                            total_cost=0,
                            commission=0,
                            slippage=0,
                            execution_time_ms=0,
                            error_message="Slippage protection triggered"
                        )
                    
                    # Submit order to broker
                    result = await self._submit_order_to_broker(order, timeout)
                    
                    if result.success:
                        # Update order status
                        order.status = OrderStatus.FILLED
                        order.filled_quantity = result.filled_quantity
                        order.average_fill_price = result.average_price
                        order.commission = result.commission
                        order.slippage = result.slippage
                        
                        # Update position
                        await self._update_position(order, result)
                        
                        return result
                    else:
                        last_error = result.error_message
                        self.logger.warning(f"Order execution attempt {attempts} failed: {last_error}")
                        
                        if attempts < self.retry_attempts:
                            # Wait before retry
                            await asyncio.sleep(1.0 * attempts)
                
                except Exception as e:
                    last_error = str(e)
                    self.logger.error(f"Order execution attempt {attempts} error: {e}")
                    
                    if attempts < self.retry_attempts:
                        await asyncio.sleep(1.0 * attempts)
            
            # All attempts failed
            order.status = OrderStatus.REJECTED
            return ExecutionResult(
                success=False,
                order_id=order.id,
                filled_quantity=0,
                average_price=0,
                total_cost=0,
                commission=0,
                slippage=0,
                execution_time_ms=0,
                error_message=f"Failed after {attempts} attempts: {last_error}"
            )
    
    async def _check_slippage_protection(self, order: Order) -> bool:
        """Check if order would exceed slippage tolerance"""
        if order.order_type != OrderType.MARKET:
            return True  # Only check for market orders
        
        try:
            # Get current market price
            current_price = await self._get_current_price(order.symbol)
            expected_price = order.price
            
            # Calculate potential slippage
            if expected_price > 0:
                slippage = abs(current_price - expected_price) / expected_price
                
                if slippage > self.slippage_tolerance:
                    self.logger.warning(
                        f"Slippage {slippage:.4f} exceeds tolerance {self.slippage_tolerance:.4f} "
                        f"for {order.symbol}"
                    )
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error checking slippage protection: {e}")
            return False
    
    async def _submit_order_to_broker(self, order: Order, timeout: int) -> ExecutionResult:
        """Submit order to the broker (placeholder implementation)"""
        try:
            # Simulate order submission and execution
            await asyncio.sleep(0.1)  # Simulate network delay
            
            # Get current price
            current_price = await self._get_current_price(order.symbol)
            
            # Calculate execution details
            fill_price = await self._calculate_fill_price(order, current_price)
            filled_quantity = order.quantity
            total_cost = filled_quantity * fill_price
            commission = self._calculate_commission(total_cost)
            slippage = self._calculate_slippage(order.price, fill_price)
            
            # Simulate possible execution failure
            if np.random.random() < 0.05:  # 5% failure rate for testing
                return ExecutionResult(
                    success=False,
                    order_id=order.id,
                    filled_quantity=0,
                    average_price=0,
                    total_cost=0,
                    commission=0,
                    slippage=0,
                    execution_time_ms=0,
                    error_message="Simulated broker rejection"
                )
            
            return ExecutionResult(
                success=True,
                order_id=order.id,
                filled_quantity=filled_quantity,
                average_price=fill_price,
                total_cost=total_cost,
                commission=commission,
                slippage=slippage,
                execution_time_ms=100,
                metadata={'broker': self.broker}
            )
            
        except Exception as e:
            return ExecutionResult(
                success=False,
                order_id=order.id,
                filled_quantity=0,
                average_price=0,
                total_cost=0,
                commission=0,
                slippage=0,
                execution_time_ms=0,
                error_message=f"Broker submission error: {e}"
            )
    
    async def _calculate_fill_price(self, order: Order, current_price: float) -> float:
        """Calculate realistic fill price based on order type and market conditions"""
        if order.order_type == OrderType.MARKET:
            # Add some realistic slippage for market orders
            slippage_factor = np.random.normal(0, 0.0005)  # ~0.05% average slippage
            if order.side == OrderSide.BUY:
                return current_price * (1 + abs(slippage_factor))
            else:
                return current_price * (1 - abs(slippage_factor))
        
        elif order.order_type == OrderType.LIMIT:
            # Limit orders fill at limit price or better
            if order.side == OrderSide.BUY:
                return min(order.price, current_price)
            else:
                return max(order.price, current_price)
        
        else:
            # For stop orders, use current price
            return current_price
    
    def _calculate_commission(self, total_cost: float) -> float:
        """Calculate trading commission"""
        # Simple commission structure (customize based on broker)
        if self.broker == 'paper':
            return 0.0
        else:
            # Example: $0.005 per share, min $1.00
            return max(1.00, total_cost * 0.0001)
    
    def _calculate_slippage(self, expected_price: float, actual_price: float) -> float:
        """Calculate slippage amount"""
        if expected_price <= 0:
            return 0.0
        
        return abs(actual_price - expected_price) / expected_price
    
    async def _get_current_price(self, symbol: str) -> float:
        """Get current market price for symbol"""
        # Check cache first
        if symbol in self.market_data_cache:
            cache_data = self.market_data_cache[symbol]
            if (datetime.now() - cache_data['timestamp']).seconds < 5:
                return cache_data['price']
        
        # Simulate price fetch (replace with real market data)
        base_price = self._get_base_price(symbol)
        volatility = 0.01  # 1% volatility
        price_change = np.random.normal(0, volatility)
        current_price = base_price * (1 + price_change)
        
        # Cache the price
        self.market_data_cache[symbol] = {
            'price': current_price,
            'timestamp': datetime.now()
        }
        
        return current_price
    
    def _get_base_price(self, symbol: str) -> float:
        """Get base price for symbol (placeholder)"""
        base_prices = {
            'SPY': 400.0,
            'QQQ': 350.0,
            'IWM': 180.0,
            'GLD': 180.0,
            'TLT': 120.0,
            'AAPL': 175.0,
            'GOOGL': 2800.0,
            'MSFT': 380.0,
            'TSLA': 250.0
        }
        
        return base_prices.get(symbol, 100.0)
    
    async def _update_position(self, order: Order, result: ExecutionResult):
        """Update position tracking after order execution"""
        try:
            symbol = order.symbol
            
            if symbol not in self.positions:
                # New position
                self.positions[symbol] = Position(
                    symbol=symbol,
                    quantity=0,
                    average_price=0,
                    market_price=result.average_price,
                    unrealized_pnl=0,
                    realized_pnl=0,
                    strategy=order.strategy,
                    timestamp=datetime.now()
                )
            
            position = self.positions[symbol]
            
            # Calculate new position
            if order.side == OrderSide.BUY:
                new_quantity = position.quantity + result.filled_quantity
                if new_quantity > 0:
                    # Calculate new average price
                    total_cost = (position.quantity * position.average_price + 
                                result.filled_quantity * result.average_price)
                    position.average_price = total_cost / new_quantity
                position.quantity = new_quantity
            
            else:  # SELL
                position.quantity -= result.filled_quantity
                
                # Calculate realized P&L
                realized_pnl = result.filled_quantity * (result.average_price - position.average_price)
                position.realized_pnl += realized_pnl
            
            # Update market price and unrealized P&L
            position.market_price = result.average_price
            position.unrealized_pnl = position.quantity * (position.market_price - position.average_price)
            
            # Remove position if quantity is zero
            if position.quantity == 0:
                del self.positions[symbol]
            
        except Exception as e:
            self.logger.error(f"Error updating position for {order.symbol}: {e}")
    
    async def _update_execution_metrics(self, result: ExecutionResult):
        """Update execution performance metrics"""
        if result.success:
            self.total_trades += 1
            self.total_volume += result.filled_quantity * result.average_price
            self.total_commission += result.commission
            self.total_slippage += result.slippage
            
            # Update average execution time
            self.average_execution_time = (
                (self.average_execution_time * (self.total_trades - 1) + result.execution_time_ms) /
                self.total_trades
            )
    
    def _store_execution_history(self, order: Order, result: ExecutionResult):
        """Store execution history for analysis"""
        execution_record = {
            'timestamp': order.timestamp,
            'order_id': order.id,
            'symbol': order.symbol,
            'side': order.side.value,
            'order_type': order.order_type.value,
            'quantity': order.quantity,
            'strategy': order.strategy,
            'success': result.success,
            'filled_quantity': result.filled_quantity,
            'average_price': result.average_price,
            'commission': result.commission,
            'slippage': result.slippage,
            'execution_time_ms': result.execution_time_ms,
            'error_message': result.error_message
        }
        
        self.execution_history.append(execution_record)
        
        # Keep only last 10000 executions
        if len(self.execution_history) > 10000:
            self.execution_history = self.execution_history[-10000:]
    
    async def place_order(self, **kwargs) -> ExecutionResult:
        """Convenience method for placing orders"""
        return await self.execute_trade(**kwargs)
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel a pending order"""
        try:
            if order_id in self.orders:
                order = self.orders[order_id]
                if order.status in [OrderStatus.PENDING, OrderStatus.SUBMITTED]:
                    order.status = OrderStatus.CANCELLED
                    self.logger.info(f"Cancelled order {order_id}")
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Error cancelling order {order_id}: {e}")
            return False
    
    async def _cancel_all_pending_orders(self):
        """Cancel all pending orders"""
        for order_id, order in self.orders.items():
            if order.status in [OrderStatus.PENDING, OrderStatus.SUBMITTED]:
                await self.cancel_order(order_id)
    
    async def get_positions(self) -> List[Dict[str, Any]]:
        """Get current positions"""
        positions_list = []
        
        for symbol, position in self.positions.items():
            # Update market price and unrealized P&L
            current_price = await self._get_current_price(symbol)
            position.market_price = current_price
            position.unrealized_pnl = position.quantity * (current_price - position.average_price)
            
            positions_list.append({
                'symbol': position.symbol,
                'quantity': position.quantity,
                'average_price': position.average_price,
                'market_price': position.market_price,
                'market_value': position.quantity * position.market_price,
                'unrealized_pnl': position.unrealized_pnl,
                'realized_pnl': position.realized_pnl,
                'strategy': position.strategy,
                'timestamp': position.timestamp
            })
        
        return positions_list
    
    async def close_position(self, symbol: str, quantity: float = None, emergency: bool = False) -> ExecutionResult:
        """Close a position (partial or full)"""
        try:
            if symbol not in self.positions:
                return ExecutionResult(
                    success=False,
                    order_id="",
                    filled_quantity=0,
                    average_price=0,
                    total_cost=0,
                    commission=0,
                    slippage=0,
                    execution_time_ms=0,
                    error_message=f"No position found for {symbol}"
                )
            
            position = self.positions[symbol]
            close_quantity = quantity or abs(position.quantity)
            
            # Determine side for closing
            side = "sell" if position.quantity > 0 else "buy"
            
            # Use market order for emergency close
            order_type = "market" if emergency else self.order_type_default
            
            return await self.execute_trade(
                symbol=symbol,
                side=side,
                quantity=close_quantity,
                order_type=order_type,
                strategy=f"close_{position.strategy}"
            )
            
        except Exception as e:
            self.logger.error(f"Error closing position for {symbol}: {e}")
            return ExecutionResult(
                success=False,
                order_id="",
                filled_quantity=0,
                average_price=0,
                total_cost=0,
                commission=0,
                slippage=0,
                execution_time_ms=0,
                error_message=str(e)
            )
    
    async def get_unrealized_pnl(self) -> Dict[str, float]:
        """Get unrealized P&L for all positions"""
        total_unrealized = 0.0
        daily_unrealized = 0.0
        
        for position in self.positions.values():
            current_price = await self._get_current_price(position.symbol)
            unrealized_pnl = position.quantity * (current_price - position.average_price)
            total_unrealized += unrealized_pnl
            
            # Calculate daily P&L (simplified - would need yesterday's close)
            daily_pnl = position.quantity * (current_price - position.average_price) * 0.5
            daily_unrealized += daily_pnl
        
        return {
            'total': total_unrealized,
            'daily': daily_unrealized
        }
    
    async def test_connectivity(self) -> bool:
        """Test broker connectivity"""
        try:
            if not self.price_feed_connected:
                return False
            
            # Test price fetch
            test_price = await self._get_current_price('SPY')
            return test_price > 0
            
        except Exception as e:
            self.logger.error(f"Connectivity test failed: {e}")
            return False
    
    async def sync_portfolio(self) -> bool:
        """Sync portfolio with broker"""
        try:
            # In practice, this would fetch positions from the broker
            # For now, just return True
            self.logger.info("Portfolio sync completed (placeholder)")
            return True
            
        except Exception as e:
            self.logger.error(f"Portfolio sync failed: {e}")
            return False
    
    async def health_check(self) -> bool:
        """Check execution engine health"""
        try:
            # Check connectivity
            if not await self.test_connectivity():
                return False
            
            # Check for excessive pending orders
            pending_count = sum(1 for order in self.orders.values() 
                              if order.status in [OrderStatus.PENDING, OrderStatus.SUBMITTED])
            if pending_count > 10:
                self.logger.warning(f"Too many pending orders: {pending_count}")
                return False
            
            # Check if kill switch is active
            if self.kill_switch_active:
                self.logger.warning("Kill switch is active")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Execution engine health check failed: {e}")
            return False
    
    async def restart(self):
        """Restart the execution engine"""
        try:
            await self.stop()
            await asyncio.sleep(2)
            await self.start()
            self.logger.info("Execution engine restarted")
            
        except Exception as e:
            self.logger.error(f"Failed to restart execution engine: {e}")
    
    def activate_kill_switch(self, reason: str):
        """Activate kill switch to stop all trading"""
        self.kill_switch_active = True
        self.logger.critical(f"KILL SWITCH ACTIVATED: {reason}")
    
    def deactivate_kill_switch(self):
        """Deactivate kill switch (use with caution)"""
        self.kill_switch_active = False
        self.logger.warning("Kill switch deactivated")
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """Get execution performance statistics"""
        return {
            'total_trades': self.total_trades,
            'total_volume': self.total_volume,
            'total_commission': self.total_commission,
            'total_slippage': self.total_slippage,
            'average_execution_time_ms': self.average_execution_time,
            'average_commission_per_trade': self.total_commission / max(self.total_trades, 1),
            'average_slippage': self.total_slippage / max(self.total_trades, 1),
            'kill_switch_active': self.kill_switch_active,
            'pending_orders': len([o for o in self.orders.values() 
                                 if o.status in [OrderStatus.PENDING, OrderStatus.SUBMITTED]]),
            'active_positions': len(self.positions)
        }
    
    async def _process_order_queue(self):
        """Process order queue (background task)"""
        while True:
            try:
                # This would process queued orders in practice
                await asyncio.sleep(1)
                
            except Exception as e:
                self.logger.error(f"Error in order queue processor: {e}")
                await asyncio.sleep(5)
    
    async def _monitor_positions(self):
        """Monitor positions for risk management (background task)"""
        while True:
            try:
                # Update position metrics
                for position in self.positions.values():
                    current_price = await self._get_current_price(position.symbol)
                    position.market_price = current_price
                    position.unrealized_pnl = position.quantity * (current_price - position.average_price)
                
                await asyncio.sleep(10)  # Update every 10 seconds
                
            except Exception as e:
                self.logger.error(f"Error in position monitor: {e}")
                await asyncio.sleep(30)