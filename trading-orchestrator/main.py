#!/usr/bin/env python3
"""
Master Trading Orchestrator - Main Entry Point
Production-ready trading system with comprehensive monitoring and control
"""

import asyncio
import logging
import signal
import sys
import os
from pathlib import Path
from typing import Optional

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from master_orchestrator import MasterTradingOrchestrator
from web_dashboard import WebDashboard
from sample_strategies import TimeDecayStrategy, MomentumStrategy


class TradingSystem:
    """
    Main trading system wrapper that manages the orchestrator and all components.
    Provides easy startup, shutdown, and monitoring capabilities.
    """
    
    def __init__(self, config_path: str = "config/orchestrator_config.json"):
        self.config_path = config_path
        self.orchestrator: Optional[MasterTradingOrchestrator] = None
        self.web_dashboard: Optional[WebDashboard] = None
        self.logger = self._setup_logging()
        self.shutdown_event = asyncio.Event()
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _setup_logging(self) -> logging.Logger:
        """Setup comprehensive logging system"""
        # Create logs directory
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        # Configure root logger
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('logs/trading_system.log'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        logger = logging.getLogger('TradingSystem')
        logger.info("Logging system initialized")
        
        return logger
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.shutdown_event.set()
    
    async def start(self) -> bool:
        """Start the complete trading system"""
        try:
            self.logger.info("🚀 Starting Master Trading Orchestrator System...")
            
            # Initialize orchestrator
            self.logger.info("Initializing orchestrator...")
            self.orchestrator = MasterTradingOrchestrator(self.config_path)
            
            # Register sample strategies
            self.logger.info("Registering trading strategies...")
            await self._register_strategies()
            
            # Start orchestrator
            self.logger.info("Starting orchestrator...")
            if not await self.orchestrator.start():
                self.logger.error("Failed to start orchestrator")
                return False
            
            # Start web dashboard
            if self.orchestrator.config.get('web_dashboard', {}).get('enabled', True):
                self.logger.info("Starting web dashboard...")
                await self._start_web_dashboard()
            
            # Display startup summary
            self._display_startup_summary()
            
            # Wait for shutdown signal
            await self.shutdown_event.wait()
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start trading system: {e}")
            return False
    
    async def stop(self):
        """Stop the trading system gracefully"""
        try:
            self.logger.info("Stopping Master Trading Orchestrator System...")
            
            # Stop web dashboard
            if self.web_dashboard:
                await self.web_dashboard.stop()
            
            # Stop orchestrator
            if self.orchestrator:
                await self.orchestrator.stop()
            
            self.logger.info("✅ Trading system stopped successfully")
            
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}")
    
    async def _register_strategies(self):
        """Register trading strategies with the orchestrator"""
        try:
            # Time Decay Strategy
            time_decay_strategy = TimeDecayStrategy()
            await self.orchestrator.register_strategy(
                strategy=time_decay_strategy,
                allocation_pct=60,  # 60% allocation
                max_positions=10
            )
            
            # Momentum Strategy
            momentum_strategy = MomentumStrategy()
            await self.orchestrator.register_strategy(
                strategy=momentum_strategy,
                allocation_pct=40,  # 40% allocation
                max_positions=8
            )
            
            self.logger.info("Successfully registered trading strategies")
            
        except Exception as e:
            self.logger.error(f"Error registering strategies: {e}")
            raise
    
    async def _start_web_dashboard(self):
        """Start the web dashboard"""
        try:
            dashboard_config = self.orchestrator.config.get('web_dashboard', {})
            self.web_dashboard = WebDashboard(self.orchestrator, dashboard_config)
            
            success = await self.web_dashboard.start()
            if success:
                host = dashboard_config.get('host', '0.0.0.0')
                port = dashboard_config.get('port', 8080)
                self.logger.info(f"📊 Web dashboard available at: http://{host}:{port}")
            else:
                self.logger.warning("Web dashboard failed to start")
                
        except Exception as e:
            self.logger.error(f"Error starting web dashboard: {e}")
    
    def _display_startup_summary(self):
        """Display startup summary information"""
        if not self.orchestrator:
            return
        
        config = self.orchestrator.config
        
        self.logger.info("=" * 60)
        self.logger.info("🎯 MASTER TRADING ORCHESTRATOR - SYSTEM READY")
        self.logger.info("=" * 60)
        
        # System Configuration
        risk_config = config.get('risk_management', {})
        self.logger.info(f"📊 Risk Profile: {risk_config.get('preset', 'custom').upper()}")
        self.logger.info(f"💰 Max Daily Loss: ${risk_config.get('max_daily_loss', 0):,.2f}")
        self.logger.info(f"📈 Max Portfolio Risk: {risk_config.get('max_portfolio_risk', 0):.1%}")
        self.logger.info(f"🎲 Max Drawdown: {risk_config.get('max_drawdown', 0):.1%}")
        
        # Strategies
        strategies = config.get('strategies', {})
        self.logger.info(f"🔧 Active Strategies: {len(strategies)}")
        for name, strategy_config in strategies.items():
            if strategy_config.get('enabled', True):
                allocation = strategy_config.get('allocation_pct', 0)
                self.logger.info(f"   • {name.replace('_', ' ').title()}: {allocation}% allocation")
        
        # Execution
        execution_config = config.get('execution', {})
        broker = execution_config.get('broker', 'unknown')
        self.logger.info(f"🏦 Broker: {broker.replace('_', ' ').title()}")
        
        # Web Dashboard
        dashboard_config = config.get('web_dashboard', {})
        if dashboard_config.get('enabled', True):
            host = dashboard_config.get('host', '0.0.0.0')
            port = dashboard_config.get('port', 8080)
            self.logger.info(f"🌐 Dashboard: http://{host}:{port}")
        
        self.logger.info("=" * 60)
        self.logger.info("📝 Commands:")
        self.logger.info("   • Ctrl+C: Graceful shutdown")
        self.logger.info("   • Check logs/trading_system.log for detailed logs")
        self.logger.info("   • Monitor via web dashboard for real-time updates")
        self.logger.info("=" * 60)
    
    def get_status(self) -> dict:
        """Get current system status"""
        if not self.orchestrator:
            return {"status": "not_initialized"}
        
        return {
            "status": "running",
            "orchestrator_status": self.orchestrator.get_status(),
            "strategies_count": len(self.orchestrator.strategies),
            "web_dashboard_enabled": self.web_dashboard is not None
        }


async def main():
    """Main entry point"""
    print("🚀 Master Trading Orchestrator")
    print("=" * 50)
    
    # Change to script directory
    os.chdir(Path(__file__).parent)
    
    # Initialize trading system
    trading_system = TradingSystem()
    
    try:
        # Start the system
        success = await trading_system.start()
        
        if not success:
            print("❌ Failed to start trading system")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n⚠️  Shutdown signal received...")
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        sys.exit(1)
    finally:
        # Ensure clean shutdown
        await trading_system.stop()
        print("👋 Goodbye!")


if __name__ == "__main__":
    # Run the trading system
    asyncio.run(main())