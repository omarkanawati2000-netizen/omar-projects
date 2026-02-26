#!/usr/bin/env python3
"""
Polymarket Automated Trading System
Main entry point for the trading bot
"""

import asyncio
import signal
import sys
from pathlib import Path

from loguru import logger
from dotenv import load_dotenv

from src.core.trading_engine import TradingEngine
from src.core.config import Config
from src.utils.logger_setup import setup_logging


class TradingSystem:
    """Main trading system orchestrator"""
    
    def __init__(self):
        self.config = Config()
        self.trading_engine = None
        self.running = False
        
    async def initialize(self):
        """Initialize all system components"""
        logger.info("🚀 Initializing Polymarket Trading System...")
        
        try:
            # Initialize trading engine
            self.trading_engine = TradingEngine(self.config)
            await self.trading_engine.initialize()
            
            logger.success("✅ System initialization complete!")
            return True
            
        except Exception as e:
            logger.error(f"❌ System initialization failed: {e}")
            return False
    
    async def start(self):
        """Start the trading system"""
        if not await self.initialize():
            return False
            
        logger.info("🔄 Starting trading operations...")
        self.running = True
        
        try:
            # Start the main trading loop
            await self.trading_engine.start()
            
            # Keep the system running
            while self.running:
                await asyncio.sleep(1)
                
        except KeyboardInterrupt:
            logger.info("🛑 Received shutdown signal...")
        except Exception as e:
            logger.error(f"❌ Trading system error: {e}")
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Graceful shutdown of the trading system"""
        logger.info("🔄 Shutting down trading system...")
        self.running = False
        
        if self.trading_engine:
            await self.trading_engine.shutdown()
            
        logger.info("✅ Shutdown complete!")
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}")
        self.running = False


async def main():
    """Main entry point"""
    # Load environment variables
    load_dotenv()
    
    # Setup logging
    setup_logging()
    
    # Create and start trading system
    trading_system = TradingSystem()
    
    # Setup signal handlers
    signal.signal(signal.SIGINT, trading_system.signal_handler)
    signal.signal(signal.SIGTERM, trading_system.signal_handler)
    
    # Start the system
    await trading_system.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)