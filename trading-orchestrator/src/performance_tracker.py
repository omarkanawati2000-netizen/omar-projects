"""
Performance Tracker - Comprehensive performance analytics and strategy attribution
Real-time P&L tracking, win rates, drawdown analysis, and strategy performance
"""

import asyncio
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from collections import defaultdict
import json
import sqlite3
from pathlib import Path


@dataclass
class PerformanceMetrics:
    total_pnl: float
    daily_pnl: float
    weekly_pnl: float
    monthly_pnl: float
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    average_trade_pnl: float
    trades_count: int
    winning_trades: int
    losing_trades: int
    largest_win: float
    largest_loss: float
    average_holding_time: float
    volatility: float


@dataclass
class StrategyPerformance:
    strategy_name: str
    total_pnl: float
    total_return: float
    trades_count: int
    win_rate: float
    sharpe_ratio: float
    max_drawdown: float
    alpha: float
    beta: float
    allocation_pct: float
    contribution_to_portfolio: float


@dataclass
class TradeRecord:
    trade_id: str
    symbol: str
    strategy: str
    entry_time: datetime
    exit_time: Optional[datetime]
    entry_price: float
    exit_price: Optional[float]
    quantity: float
    side: str
    pnl: Optional[float]
    commission: float
    slippage: float
    holding_time_hours: Optional[float]
    metadata: Dict[str, Any] = field(default_factory=dict)


class PerformanceTracker:
    """
    Advanced performance tracking system with real-time analytics,
    strategy attribution, and comprehensive risk metrics.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger('PerformanceTracker')
        self.config = config
        
        # Configuration
        self.benchmark_symbol = config.get('benchmark_symbol', 'SPY')
        self.attribution_window_days = config.get('attribution_window_days', 7)
        self.report_frequency = config.get('report_frequency', 'daily')
        
        # Data storage
        self.db_path = Path("data/performance.db")
        self.trades: List[TradeRecord] = []
        self.daily_pnl_history = []
        self.portfolio_value_history = []
        self.benchmark_data = []
        
        # Performance metrics cache
        self.current_metrics = None
        self.strategy_metrics: Dict[str, StrategyPerformance] = {}
        self.last_update = None
        
        # Real-time tracking
        self.session_start_time = datetime.now()
        self.session_start_value = 0.0
        self.current_portfolio_value = 0.0
        self.daily_high_value = 0.0
        self.daily_low_value = float('inf')
        
        # Risk metrics
        self.var_95 = 0.0
        self.var_99 = 0.0
        self.expected_shortfall = 0.0
        self.beta_to_market = 1.0
        
        # Initialize database
        self._init_database()
    
    async def start(self):
        """Initialize the performance tracker"""
        try:
            await self._load_historical_data()
            await self._initialize_benchmark_data()
            
            # Start background tasks
            asyncio.create_task(self._update_real_time_metrics())
            asyncio.create_task(self._generate_periodic_reports())
            
            self.logger.info("Performance Tracker started successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to start Performance Tracker: {e}")
            raise
    
    async def stop(self):
        """Cleanup performance tracker resources"""
        try:
            # Save final state
            await self._save_session_data()
            self.logger.info("Performance Tracker stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping Performance Tracker: {e}")
    
    def _init_database(self):
        """Initialize SQLite database for performance data"""
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Trades table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trade_id TEXT UNIQUE,
                    symbol TEXT,
                    strategy TEXT,
                    entry_time TIMESTAMP,
                    exit_time TIMESTAMP,
                    entry_price REAL,
                    exit_price REAL,
                    quantity REAL,
                    side TEXT,
                    pnl REAL,
                    commission REAL,
                    slippage REAL,
                    holding_time_hours REAL,
                    metadata TEXT
                )
            """)
            
            # Daily P&L table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS daily_pnl (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE UNIQUE,
                    total_pnl REAL,
                    realized_pnl REAL,
                    unrealized_pnl REAL,
                    portfolio_value REAL,
                    drawdown REAL,
                    trades_count INTEGER,
                    benchmark_return REAL
                )
            """)
            
            # Strategy performance table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS strategy_performance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE,
                    strategy_name TEXT,
                    pnl REAL,
                    trades_count INTEGER,
                    win_rate REAL,
                    sharpe_ratio REAL,
                    alpha REAL,
                    beta REAL,
                    allocation_pct REAL
                )
            """)
            
            conn.commit()
            conn.close()
            
            self.logger.info("Performance database initialized")
            
        except Exception as e:
            self.logger.error(f"Error initializing database: {e}")
            raise
    
    async def record_trade(self, execution_result: Dict[str, Any]):
        """Record a completed trade for performance tracking"""
        try:
            trade_record = TradeRecord(
                trade_id=execution_result.get('order_id', ''),
                symbol=execution_result.get('symbol', ''),
                strategy=execution_result.get('strategy', ''),
                entry_time=datetime.now(),
                exit_time=None,
                entry_price=execution_result.get('average_price', 0),
                exit_price=None,
                quantity=execution_result.get('filled_quantity', 0),
                side=execution_result.get('side', ''),
                pnl=None,
                commission=execution_result.get('commission', 0),
                slippage=execution_result.get('slippage', 0),
                holding_time_hours=None,
                metadata=execution_result.get('metadata', {})
            )
            
            self.trades.append(trade_record)
            await self._save_trade_to_db(trade_record)
            
            self.logger.debug(f"Recorded trade: {trade_record.symbol} {trade_record.side}")
            
        except Exception as e:
            self.logger.error(f"Error recording trade: {e}")
    
    async def update_trade_exit(self, trade_id: str, exit_price: float, exit_time: datetime = None):
        """Update trade with exit information"""
        try:
            exit_time = exit_time or datetime.now()
            
            # Find the trade
            trade = None
            for t in self.trades:
                if t.trade_id == trade_id:
                    trade = t
                    break
            
            if not trade:
                self.logger.warning(f"Trade not found for exit update: {trade_id}")
                return
            
            # Update exit information
            trade.exit_time = exit_time
            trade.exit_price = exit_price
            trade.holding_time_hours = (exit_time - trade.entry_time).total_seconds() / 3600
            
            # Calculate P&L
            if trade.side.lower() == 'buy':
                trade.pnl = trade.quantity * (exit_price - trade.entry_price) - trade.commission
            else:
                trade.pnl = trade.quantity * (trade.entry_price - exit_price) - trade.commission
            
            await self._update_trade_in_db(trade)
            
            self.logger.info(f"Updated trade exit: {trade_id}, P&L: ${trade.pnl:.2f}")
            
        except Exception as e:
            self.logger.error(f"Error updating trade exit: {e}")
    
    async def update_portfolio_value(self, value: float):
        """Update current portfolio value"""
        try:
            self.current_portfolio_value = value
            
            # Update daily high/low
            if value > self.daily_high_value:
                self.daily_high_value = value
            if value < self.daily_low_value:
                self.daily_low_value = value
            
            # Record in history
            self.portfolio_value_history.append({
                'timestamp': datetime.now(),
                'value': value
            })
            
            # Keep only last 1000 entries to manage memory
            if len(self.portfolio_value_history) > 1000:
                self.portfolio_value_history = self.portfolio_value_history[-1000:]
            
        except Exception as e:
            self.logger.error(f"Error updating portfolio value: {e}")
    
    async def calculate_current_metrics(self) -> PerformanceMetrics:
        """Calculate current comprehensive performance metrics"""
        try:
            # Calculate various P&L periods
            total_pnl = await self._calculate_total_pnl()
            daily_pnl = await self._calculate_daily_pnl()
            weekly_pnl = await self._calculate_weekly_pnl()
            monthly_pnl = await self._calculate_monthly_pnl()
            
            # Calculate returns
            total_return = await self._calculate_total_return()
            
            # Calculate risk metrics
            sharpe_ratio = await self._calculate_sharpe_ratio()
            max_drawdown = await self._calculate_max_drawdown()
            volatility = await self._calculate_volatility()
            
            # Calculate trade statistics
            completed_trades = [t for t in self.trades if t.pnl is not None]
            
            win_rate = 0.0
            profit_factor = 0.0
            average_trade_pnl = 0.0
            winning_trades = 0
            losing_trades = 0
            largest_win = 0.0
            largest_loss = 0.0
            average_holding_time = 0.0
            
            if completed_trades:
                winning_trades = len([t for t in completed_trades if t.pnl > 0])
                losing_trades = len([t for t in completed_trades if t.pnl < 0])
                win_rate = winning_trades / len(completed_trades)
                
                total_wins = sum(t.pnl for t in completed_trades if t.pnl > 0)
                total_losses = abs(sum(t.pnl for t in completed_trades if t.pnl < 0))
                
                if total_losses > 0:
                    profit_factor = total_wins / total_losses
                
                average_trade_pnl = sum(t.pnl for t in completed_trades) / len(completed_trades)
                
                if completed_trades:
                    largest_win = max(t.pnl for t in completed_trades)
                    largest_loss = min(t.pnl for t in completed_trades)
                    
                    holding_times = [t.holding_time_hours for t in completed_trades if t.holding_time_hours]
                    if holding_times:
                        average_holding_time = np.mean(holding_times)
            
            metrics = PerformanceMetrics(
                total_pnl=total_pnl,
                daily_pnl=daily_pnl,
                weekly_pnl=weekly_pnl,
                monthly_pnl=monthly_pnl,
                total_return=total_return,
                sharpe_ratio=sharpe_ratio,
                max_drawdown=max_drawdown,
                win_rate=win_rate,
                profit_factor=profit_factor,
                average_trade_pnl=average_trade_pnl,
                trades_count=len(completed_trades),
                winning_trades=winning_trades,
                losing_trades=losing_trades,
                largest_win=largest_win,
                largest_loss=largest_loss,
                average_holding_time=average_holding_time,
                volatility=volatility
            )
            
            self.current_metrics = metrics
            self.last_update = datetime.now()
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Error calculating performance metrics: {e}")
            return PerformanceMetrics(
                total_pnl=0, daily_pnl=0, weekly_pnl=0, monthly_pnl=0,
                total_return=0, sharpe_ratio=0, max_drawdown=0, win_rate=0,
                profit_factor=0, average_trade_pnl=0, trades_count=0,
                winning_trades=0, losing_trades=0, largest_win=0, largest_loss=0,
                average_holding_time=0, volatility=0
            )
    
    async def calculate_strategy_attribution(self) -> Dict[str, StrategyPerformance]:
        """Calculate performance attribution by strategy"""
        try:
            strategy_metrics = {}
            
            # Group trades by strategy
            strategy_trades = defaultdict(list)
            for trade in self.trades:
                if trade.pnl is not None:
                    strategy_trades[trade.strategy].append(trade)
            
            for strategy_name, trades in strategy_trades.items():
                if not trades:
                    continue
                
                # Calculate strategy-specific metrics
                total_pnl = sum(t.pnl for t in trades)
                trades_count = len(trades)
                winning_trades = len([t for t in trades if t.pnl > 0])
                win_rate = winning_trades / trades_count if trades_count > 0 else 0
                
                # Calculate returns for Sharpe ratio
                strategy_returns = [t.pnl / (t.quantity * t.entry_price) for t in trades]
                sharpe_ratio = await self._calculate_strategy_sharpe(strategy_returns)
                
                # Calculate max drawdown for this strategy
                strategy_pnl_series = np.cumsum([t.pnl for t in trades])
                max_drawdown = await self._calculate_drawdown_from_series(strategy_pnl_series)
                
                # Calculate alpha and beta (simplified)
                alpha, beta = await self._calculate_alpha_beta(strategy_returns)
                
                # Get allocation percentage (would come from orchestrator)
                allocation_pct = 50.0  # Placeholder
                
                # Calculate contribution to portfolio
                portfolio_total_pnl = await self._calculate_total_pnl()
                contribution = (total_pnl / portfolio_total_pnl * 100) if portfolio_total_pnl != 0 else 0
                
                strategy_performance = StrategyPerformance(
                    strategy_name=strategy_name,
                    total_pnl=total_pnl,
                    total_return=total_pnl / (allocation_pct * self.current_portfolio_value / 100) if self.current_portfolio_value > 0 else 0,
                    trades_count=trades_count,
                    win_rate=win_rate,
                    sharpe_ratio=sharpe_ratio,
                    max_drawdown=max_drawdown,
                    alpha=alpha,
                    beta=beta,
                    allocation_pct=allocation_pct,
                    contribution_to_portfolio=contribution
                )
                
                strategy_metrics[strategy_name] = strategy_performance
            
            self.strategy_metrics = strategy_metrics
            return strategy_metrics
            
        except Exception as e:
            self.logger.error(f"Error calculating strategy attribution: {e}")
            return {}
    
    async def _calculate_total_pnl(self) -> float:
        """Calculate total P&L from all completed trades"""
        completed_trades = [t for t in self.trades if t.pnl is not None]
        return sum(t.pnl for t in completed_trades)
    
    async def _calculate_daily_pnl(self) -> float:
        """Calculate today's P&L"""
        today = datetime.now().date()
        daily_trades = [t for t in self.trades 
                       if t.pnl is not None and t.exit_time and t.exit_time.date() == today]
        return sum(t.pnl for t in daily_trades)
    
    async def _calculate_weekly_pnl(self) -> float:
        """Calculate this week's P&L"""
        week_start = datetime.now() - timedelta(days=7)
        weekly_trades = [t for t in self.trades 
                        if t.pnl is not None and t.exit_time and t.exit_time >= week_start]
        return sum(t.pnl for t in weekly_trades)
    
    async def _calculate_monthly_pnl(self) -> float:
        """Calculate this month's P&L"""
        month_start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        monthly_trades = [t for t in self.trades 
                         if t.pnl is not None and t.exit_time and t.exit_time >= month_start]
        return sum(t.pnl for t in monthly_trades)
    
    async def _calculate_total_return(self) -> float:
        """Calculate total return percentage"""
        if self.session_start_value <= 0:
            return 0.0
        
        total_pnl = await self._calculate_total_pnl()
        return (total_pnl / self.session_start_value) * 100
    
    async def _calculate_sharpe_ratio(self) -> float:
        """Calculate Sharpe ratio"""
        try:
            completed_trades = [t for t in self.trades if t.pnl is not None]
            if len(completed_trades) < 2:
                return 0.0
            
            # Calculate returns as percentage of trade value
            returns = []
            for trade in completed_trades:
                trade_value = trade.quantity * trade.entry_price
                if trade_value > 0:
                    returns.append(trade.pnl / trade_value)
            
            if not returns:
                return 0.0
            
            mean_return = np.mean(returns)
            std_return = np.std(returns)
            
            if std_return == 0:
                return 0.0
            
            # Annualized Sharpe ratio (assuming daily trading)
            return (mean_return / std_return) * np.sqrt(252)
            
        except Exception as e:
            self.logger.error(f"Error calculating Sharpe ratio: {e}")
            return 0.0
    
    async def _calculate_max_drawdown(self) -> float:
        """Calculate maximum drawdown"""
        try:
            if not self.portfolio_value_history:
                return 0.0
            
            values = [entry['value'] for entry in self.portfolio_value_history]
            return await self._calculate_drawdown_from_series(values)
            
        except Exception as e:
            self.logger.error(f"Error calculating max drawdown: {e}")
            return 0.0
    
    async def _calculate_drawdown_from_series(self, values) -> float:
        """Calculate maximum drawdown from a series of values"""
        if len(values) < 2:
            return 0.0
        
        peak = values[0]
        max_drawdown = 0.0
        
        for value in values[1:]:
            if value > peak:
                peak = value
            else:
                drawdown = (peak - value) / peak
                max_drawdown = max(max_drawdown, drawdown)
        
        return max_drawdown * 100  # Return as percentage
    
    async def _calculate_volatility(self) -> float:
        """Calculate portfolio volatility"""
        try:
            if len(self.portfolio_value_history) < 2:
                return 0.0
            
            # Calculate daily returns
            values = [entry['value'] for entry in self.portfolio_value_history[-30:]]  # Last 30 days
            returns = []
            
            for i in range(1, len(values)):
                if values[i-1] > 0:
                    returns.append((values[i] - values[i-1]) / values[i-1])
            
            if not returns:
                return 0.0
            
            # Annualized volatility
            return np.std(returns) * np.sqrt(252) * 100  # Return as percentage
            
        except Exception as e:
            self.logger.error(f"Error calculating volatility: {e}")
            return 0.0
    
    async def _calculate_strategy_sharpe(self, returns: List[float]) -> float:
        """Calculate Sharpe ratio for a specific strategy"""
        try:
            if len(returns) < 2:
                return 0.0
            
            mean_return = np.mean(returns)
            std_return = np.std(returns)
            
            if std_return == 0:
                return 0.0
            
            return (mean_return / std_return) * np.sqrt(252)
            
        except Exception as e:
            self.logger.error(f"Error calculating strategy Sharpe ratio: {e}")
            return 0.0
    
    async def _calculate_alpha_beta(self, returns: List[float]) -> Tuple[float, float]:
        """Calculate alpha and beta vs benchmark (simplified)"""
        try:
            if len(returns) < 10:  # Need sufficient data
                return 0.0, 1.0
            
            # This is a simplified calculation
            # In practice, you'd need benchmark returns for the same periods
            
            # Placeholder calculation
            portfolio_mean = np.mean(returns)
            portfolio_std = np.std(returns)
            
            # Assume market return of 10% annually, std of 15%
            market_mean = 0.10 / 252  # Daily market return
            market_std = 0.15 / np.sqrt(252)  # Daily market std
            
            # Simplified beta calculation
            beta = portfolio_std / market_std if market_std > 0 else 1.0
            
            # Alpha calculation
            alpha = portfolio_mean - (beta * market_mean)
            
            return alpha * 252, beta  # Annualized alpha
            
        except Exception as e:
            self.logger.error(f"Error calculating alpha/beta: {e}")
            return 0.0, 1.0
    
    async def _save_trade_to_db(self, trade: TradeRecord):
        """Save trade to database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT OR REPLACE INTO trades 
                (trade_id, symbol, strategy, entry_time, exit_time, entry_price, 
                 exit_price, quantity, side, pnl, commission, slippage, 
                 holding_time_hours, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trade.trade_id, trade.symbol, trade.strategy, trade.entry_time,
                trade.exit_time, trade.entry_price, trade.exit_price, trade.quantity,
                trade.side, trade.pnl, trade.commission, trade.slippage,
                trade.holding_time_hours, json.dumps(trade.metadata)
            ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            self.logger.error(f"Error saving trade to database: {e}")
    
    async def _update_trade_in_db(self, trade: TradeRecord):
        """Update existing trade in database"""
        await self._save_trade_to_db(trade)
    
    async def _load_historical_data(self):
        """Load historical performance data"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Load trades
            trades_df = pd.read_sql_query("""
                SELECT * FROM trades WHERE exit_time IS NOT NULL
                ORDER BY exit_time DESC LIMIT 1000
            """, conn)
            
            for _, row in trades_df.iterrows():
                trade = TradeRecord(
                    trade_id=row['trade_id'],
                    symbol=row['symbol'],
                    strategy=row['strategy'],
                    entry_time=pd.to_datetime(row['entry_time']),
                    exit_time=pd.to_datetime(row['exit_time']) if row['exit_time'] else None,
                    entry_price=row['entry_price'],
                    exit_price=row['exit_price'],
                    quantity=row['quantity'],
                    side=row['side'],
                    pnl=row['pnl'],
                    commission=row['commission'],
                    slippage=row['slippage'],
                    holding_time_hours=row['holding_time_hours'],
                    metadata=json.loads(row['metadata']) if row['metadata'] else {}
                )
                self.trades.append(trade)
            
            conn.close()
            self.logger.info(f"Loaded {len(self.trades)} historical trades")
            
        except Exception as e:
            self.logger.warning(f"Could not load historical data: {e}")
    
    async def _initialize_benchmark_data(self):
        """Initialize benchmark data for comparison"""
        # Placeholder for benchmark data initialization
        # In practice, this would fetch benchmark returns from a data provider
        pass
    
    async def _save_session_data(self):
        """Save current session data"""
        try:
            # Save daily P&L summary
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            today = datetime.now().date()
            daily_pnl = await self._calculate_daily_pnl()
            
            cursor.execute("""
                INSERT OR REPLACE INTO daily_pnl 
                (date, total_pnl, portfolio_value, trades_count)
                VALUES (?, ?, ?, ?)
            """, (
                today, daily_pnl, self.current_portfolio_value, 
                len([t for t in self.trades if t.exit_time and t.exit_time.date() == today])
            ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            self.logger.error(f"Error saving session data: {e}")
    
    async def _update_real_time_metrics(self):
        """Background task to update real-time metrics"""
        while True:
            try:
                await self.calculate_current_metrics()
                await self.calculate_strategy_attribution()
                await asyncio.sleep(30)  # Update every 30 seconds
                
            except Exception as e:
                self.logger.error(f"Error updating real-time metrics: {e}")
                await asyncio.sleep(60)
    
    async def _generate_periodic_reports(self):
        """Background task to generate periodic performance reports"""
        while True:
            try:
                now = datetime.now()
                
                # Generate daily report at market close
                if now.hour == 16 and now.minute == 0:  # 4 PM
                    await self.generate_daily_report()
                
                # Generate weekly report on Sunday
                if now.weekday() == 6 and now.hour == 18:  # Sunday 6 PM
                    await self.generate_weekly_report()
                
                await asyncio.sleep(60)  # Check every minute
                
            except Exception as e:
                self.logger.error(f"Error in periodic report generation: {e}")
                await asyncio.sleep(300)  # Wait 5 minutes on error
    
    async def generate_daily_report(self) -> Dict[str, Any]:
        """Generate comprehensive daily performance report"""
        try:
            metrics = await self.calculate_current_metrics()
            strategy_attribution = await self.calculate_strategy_attribution()
            
            report = {
                'date': datetime.now().date().isoformat(),
                'summary': {
                    'daily_pnl': metrics.daily_pnl,
                    'total_pnl': metrics.total_pnl,
                    'total_return': metrics.total_return,
                    'trades_today': len([t for t in self.trades 
                                       if t.exit_time and t.exit_time.date() == datetime.now().date()]),
                    'win_rate': metrics.win_rate,
                    'sharpe_ratio': metrics.sharpe_ratio,
                    'max_drawdown': metrics.max_drawdown
                },
                'strategy_performance': {
                    name: {
                        'pnl': perf.total_pnl,
                        'trades': perf.trades_count,
                        'win_rate': perf.win_rate,
                        'contribution': perf.contribution_to_portfolio
                    }
                    for name, perf in strategy_attribution.items()
                },
                'risk_metrics': {
                    'volatility': metrics.volatility,
                    'var_95': self.var_95,
                    'max_drawdown': metrics.max_drawdown,
                    'beta': self.beta_to_market
                }
            }
            
            # Save report
            report_path = f"data/reports/daily_report_{datetime.now().date()}.json"
            Path(report_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(report_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            
            self.logger.info(f"Generated daily report: {report_path}")
            return report
            
        except Exception as e:
            self.logger.error(f"Error generating daily report: {e}")
            return {}
    
    async def generate_weekly_report(self) -> Dict[str, Any]:
        """Generate comprehensive weekly performance report"""
        try:
            metrics = await self.calculate_current_metrics()
            
            # Weekly-specific calculations
            week_start = datetime.now() - timedelta(days=7)
            weekly_trades = [t for t in self.trades 
                           if t.exit_time and t.exit_time >= week_start]
            
            report = {
                'week_ending': datetime.now().date().isoformat(),
                'summary': {
                    'weekly_pnl': metrics.weekly_pnl,
                    'total_return': metrics.total_return,
                    'trades_this_week': len(weekly_trades),
                    'weekly_sharpe': await self._calculate_weekly_sharpe(),
                    'weekly_win_rate': len([t for t in weekly_trades if t.pnl > 0]) / max(len(weekly_trades), 1)
                },
                'performance_analysis': await self._analyze_weekly_performance(),
                'recommendations': await self._generate_performance_recommendations()
            }
            
            # Save report
            report_path = f"data/reports/weekly_report_{datetime.now().date()}.json"
            Path(report_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(report_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            
            self.logger.info(f"Generated weekly report: {report_path}")
            return report
            
        except Exception as e:
            self.logger.error(f"Error generating weekly report: {e}")
            return {}
    
    async def _calculate_weekly_sharpe(self) -> float:
        """Calculate Sharpe ratio for the past week"""
        week_start = datetime.now() - timedelta(days=7)
        weekly_trades = [t for t in self.trades 
                        if t.exit_time and t.exit_time >= week_start and t.pnl is not None]
        
        if len(weekly_trades) < 2:
            return 0.0
        
        returns = [t.pnl / (t.quantity * t.entry_price) for t in weekly_trades]
        return await self._calculate_strategy_sharpe(returns)
    
    async def _analyze_weekly_performance(self) -> Dict[str, Any]:
        """Analyze weekly performance patterns"""
        return {
            'best_performing_strategy': 'momentum',  # Placeholder
            'worst_performing_strategy': 'time_decay',  # Placeholder
            'most_profitable_day': 'Tuesday',  # Placeholder
            'average_daily_pnl': 150.0,  # Placeholder
            'consistency_score': 0.75  # Placeholder
        }
    
    async def _generate_performance_recommendations(self) -> List[str]:
        """Generate performance improvement recommendations"""
        recommendations = []
        
        metrics = self.current_metrics
        if not metrics:
            return recommendations
        
        # Win rate analysis
        if metrics.win_rate < 0.5:
            recommendations.append("Consider tightening entry criteria to improve win rate")
        
        # Sharpe ratio analysis
        if metrics.sharpe_ratio < 1.0:
            recommendations.append("Review position sizing to improve risk-adjusted returns")
        
        # Drawdown analysis
        if metrics.max_drawdown > 10:
            recommendations.append("Implement stricter risk management to reduce maximum drawdown")
        
        # Strategy allocation analysis
        strategy_attribution = self.strategy_metrics
        if strategy_attribution:
            best_strategy = max(strategy_attribution.items(), key=lambda x: x[1].total_return)
            recommendations.append(f"Consider increasing allocation to {best_strategy[0]} strategy")
        
        return recommendations
    
    def get_current_metrics(self) -> Optional[PerformanceMetrics]:
        """Get cached current metrics"""
        return self.current_metrics
    
    def get_strategy_metrics(self) -> Dict[str, StrategyPerformance]:
        """Get strategy performance metrics"""
        return self.strategy_metrics
    
    def export_performance_data(self, format: str = 'json') -> Dict[str, Any]:
        """Export comprehensive performance data"""
        metrics = self.current_metrics
        strategy_metrics = self.strategy_metrics
        
        export_data = {
            'timestamp': datetime.now().isoformat(),
            'overall_performance': {
                'total_pnl': metrics.total_pnl if metrics else 0,
                'total_return': metrics.total_return if metrics else 0,
                'sharpe_ratio': metrics.sharpe_ratio if metrics else 0,
                'max_drawdown': metrics.max_drawdown if metrics else 0,
                'win_rate': metrics.win_rate if metrics else 0,
                'total_trades': metrics.trades_count if metrics else 0
            },
            'strategy_attribution': {
                name: {
                    'pnl': perf.total_pnl,
                    'return': perf.total_return,
                    'trades': perf.trades_count,
                    'win_rate': perf.win_rate,
                    'sharpe': perf.sharpe_ratio,
                    'allocation': perf.allocation_pct,
                    'contribution': perf.contribution_to_portfolio
                }
                for name, perf in strategy_metrics.items()
            },
            'recent_trades': [
                {
                    'symbol': t.symbol,
                    'strategy': t.strategy,
                    'entry_time': t.entry_time.isoformat(),
                    'exit_time': t.exit_time.isoformat() if t.exit_time else None,
                    'pnl': t.pnl,
                    'holding_time_hours': t.holding_time_hours
                }
                for t in self.trades[-50:]  # Last 50 trades
            ]
        }
        
        return export_data