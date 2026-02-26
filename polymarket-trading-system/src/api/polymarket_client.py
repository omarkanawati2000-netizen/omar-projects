"""
Polymarket API client for trading and market data
"""

import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass

import requests
import websocket
from web3 import Web3
from eth_account import Account
from loguru import logger

from py_clob_client.client import ClobClient
from py_clob_client.clob_types import OrderArgs
from py_clob_client.order_builder.constants import BUY, SELL

from ..core.config import PolymarketConfig


@dataclass
class Market:
    """Market data structure"""
    id: str
    question: str
    description: str
    end_date: datetime
    category: str
    volume: float
    liquidity: float
    yes_price: float
    no_price: float
    yes_token_id: str
    no_token_id: str
    event_slug: str
    tags: List[str]
    outcomes: List[str]
    
    
@dataclass
class Position:
    """Position data structure"""
    market_id: str
    token_id: str
    side: str
    size: float
    avg_price: float
    current_price: float
    unrealized_pnl: float
    realized_pnl: float


@dataclass
class Order:
    """Order data structure"""
    id: str
    market_id: str
    token_id: str
    side: str
    size: float
    price: float
    status: str
    created_at: datetime
    filled_size: float


class PolymarketClient:
    """
    Client for interacting with Polymarket APIs
    Handles both CLOB (trading) and Gamma (market data) APIs
    """
    
    def __init__(self, config: PolymarketConfig):
        self.config = config
        self.clob_client: Optional[ClobClient] = None
        self.api_credentials = None
        self.session = requests.Session()
        
        # WebSocket connections
        self.market_ws = None
        self.user_ws = None
        self.ws_callbacks = {}
        
        # Cache for market data
        self._markets_cache = {}
        self._cache_expiry = {}
        self._cache_ttl = 300  # 5 minutes
        
    async def initialize(self):
        """Initialize the Polymarket client"""
        logger.info("Initializing Polymarket client...")
        
        try:
            # Setup CLOB client for trading
            temp_client = ClobClient(
                host=self.config.host,
                key=self.config.private_key,
                chain_id=self.config.chain_id
            )
            
            # Create or derive API credentials
            self.api_credentials = await temp_client.create_or_derive_api_key()
            logger.info("✅ API credentials obtained")
            
            # Initialize main client with credentials
            self.clob_client = ClobClient(
                host=self.config.host,
                key=self.config.private_key,
                chain_id=self.config.chain_id,
                creds=self.api_credentials,
                signature_type=0  # EOA wallet
            )
            
            logger.success("✅ Polymarket client initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize Polymarket client: {e}")
            return False
    
    # Market Data Methods
    
    async def get_markets(self, 
                         limit: int = 100, 
                         offset: int = 0,
                         category: Optional[str] = None,
                         active: bool = True) -> List[Market]:
        """Get list of markets from Gamma API"""
        try:
            params = {
                "limit": limit,
                "offset": offset,
                "active": active
            }
            
            if category:
                params["category"] = category
            
            url = f"{self.config.gamma_host}/markets"
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            markets = []
            
            for market_data in data.get("data", []):
                try:
                    market = self._parse_market_data(market_data)
                    markets.append(market)
                except Exception as e:
                    logger.warning(f"Failed to parse market data: {e}")
                    continue
            
            logger.info(f"Retrieved {len(markets)} markets")
            return markets
            
        except Exception as e:
            logger.error(f"Failed to get markets: {e}")
            return []
    
    async def get_market_by_id(self, market_id: str) -> Optional[Market]:
        """Get specific market by ID"""
        cache_key = f"market_{market_id}"
        
        # Check cache first
        if self._is_cached(cache_key):
            return self._markets_cache[cache_key]
        
        try:
            url = f"{self.config.gamma_host}/markets/{market_id}"
            response = self.session.get(url)
            response.raise_for_status()
            
            market_data = response.json()
            market = self._parse_market_data(market_data)
            
            # Cache the result
            self._cache_market(cache_key, market)
            return market
            
        except Exception as e:
            logger.error(f"Failed to get market {market_id}: {e}")
            return None
    
    async def get_market_prices(self, token_ids: List[str]) -> Dict[str, float]:
        """Get current prices for multiple tokens"""
        try:
            prices = {}
            
            # Use CLOB client for current prices
            for token_id in token_ids:
                try:
                    # Get midpoint price
                    price_data = await self.clob_client.get_midpoint_price(token_id=token_id)
                    prices[token_id] = float(price_data.get("price", 0.0))
                except Exception as e:
                    logger.warning(f"Failed to get price for token {token_id}: {e}")
                    prices[token_id] = 0.0
            
            return prices
            
        except Exception as e:
            logger.error(f"Failed to get market prices: {e}")
            return {}
    
    async def get_order_book(self, token_id: str) -> Dict[str, Any]:
        """Get order book for a specific token"""
        try:
            order_book = await self.clob_client.get_order_book_summary(token_id=token_id)
            return order_book
            
        except Exception as e:
            logger.error(f"Failed to get order book for {token_id}: {e}")
            return {}
    
    async def get_market_volume(self, market_id: str, hours: int = 24) -> float:
        """Get trading volume for a market in the last N hours"""
        try:
            # Calculate timestamp for lookback period
            end_time = int(time.time())
            start_time = end_time - (hours * 3600)
            
            url = f"{self.config.gamma_host}/markets/{market_id}/volume"
            params = {
                "start_ts": start_time,
                "end_ts": end_time
            }
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            return float(data.get("volume", 0.0))
            
        except Exception as e:
            logger.error(f"Failed to get market volume for {market_id}: {e}")
            return 0.0
    
    # Trading Methods
    
    async def place_order(self, 
                         token_id: str,
                         side: str,
                         size: float,
                         price: float,
                         order_type: str = "GTC") -> Optional[str]:
        """Place a new order"""
        try:
            side_constant = BUY if side.upper() == "BUY" else SELL
            
            order_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=size,
                side=side_constant,
                funder=self.config.funder_address
            )
            
            # Place order using CLOB client
            response = await self.clob_client.create_and_post_order(order_args)
            order_id = response.get("orderID")
            
            logger.info(f"Order placed: {order_id} | {side} {size} @ {price}")
            return order_id
            
        except Exception as e:
            logger.error(f"Failed to place order: {e}")
            return None
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an existing order"""
        try:
            await self.clob_client.cancel_order(order_id=order_id)
            logger.info(f"Order cancelled: {order_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            return False
    
    async def cancel_all_orders(self, market_id: Optional[str] = None) -> bool:
        """Cancel all open orders, optionally filtered by market"""
        try:
            if market_id:
                await self.clob_client.cancel_all_orders(market_id=market_id)
            else:
                await self.clob_client.cancel_all_orders()
            
            logger.info("All orders cancelled")
            return True
            
        except Exception as e:
            logger.error(f"Failed to cancel all orders: {e}")
            return False
    
    async def get_open_orders(self) -> List[Order]:
        """Get all open orders"""
        try:
            orders_data = await self.clob_client.get_open_orders()
            orders = []
            
            for order_data in orders_data:
                order = self._parse_order_data(order_data)
                orders.append(order)
            
            return orders
            
        except Exception as e:
            logger.error(f"Failed to get open orders: {e}")
            return []
    
    async def get_positions(self) -> List[Position]:
        """Get current positions"""
        try:
            url = f"{self.config.gamma_host}/user/{self.config.funder_address}/positions"
            response = self.session.get(url)
            response.raise_for_status()
            
            positions_data = response.json()
            positions = []
            
            for pos_data in positions_data.get("data", []):
                position = self._parse_position_data(pos_data)
                positions.append(position)
            
            return positions
            
        except Exception as e:
            logger.error(f"Failed to get positions: {e}")
            return []
    
    async def get_balance(self) -> float:
        """Get USDC balance"""
        try:
            balance_data = await self.clob_client.get_balance()
            return float(balance_data.get("balance", 0.0))
            
        except Exception as e:
            logger.error(f"Failed to get balance: {e}")
            return 0.0
    
    async def get_trades(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent trades"""
        try:
            trades = await self.clob_client.get_trades(limit=limit)
            return trades
            
        except Exception as e:
            logger.error(f"Failed to get trades: {e}")
            return []
    
    # WebSocket Methods
    
    async def start_market_feed(self, token_ids: List[str], callback):
        """Start WebSocket feed for market data"""
        try:
            # Implementation for market WebSocket
            # This would connect to Polymarket's WebSocket API
            logger.info(f"Starting market feed for {len(token_ids)} tokens")
            
        except Exception as e:
            logger.error(f"Failed to start market feed: {e}")
    
    async def start_user_feed(self, callback):
        """Start WebSocket feed for user data"""
        try:
            # Implementation for user WebSocket
            logger.info("Starting user data feed")
            
        except Exception as e:
            logger.error(f"Failed to start user feed: {e}")
    
    # Helper Methods
    
    def _parse_market_data(self, market_data: Dict[str, Any]) -> Market:
        """Parse market data from API response"""
        try:
            # Extract outcome tokens
            outcomes = market_data.get("outcomes", [])
            yes_token_id = outcomes[0].get("id", "") if len(outcomes) > 0 else ""
            no_token_id = outcomes[1].get("id", "") if len(outcomes) > 1 else ""
            
            # Get current prices
            yes_price = float(outcomes[0].get("price", 0.0)) if len(outcomes) > 0 else 0.0
            no_price = float(outcomes[1].get("price", 0.0)) if len(outcomes) > 1 else 0.0
            
            return Market(
                id=market_data.get("id", ""),
                question=market_data.get("question", ""),
                description=market_data.get("description", ""),
                end_date=datetime.fromisoformat(market_data.get("end_date_iso", "").replace('Z', '+00:00')),
                category=market_data.get("category", ""),
                volume=float(market_data.get("volume", 0.0)),
                liquidity=float(market_data.get("liquidity", 0.0)),
                yes_price=yes_price,
                no_price=no_price,
                yes_token_id=yes_token_id,
                no_token_id=no_token_id,
                event_slug=market_data.get("event_slug", ""),
                tags=market_data.get("tags", []),
                outcomes=[outcome.get("name", "") for outcome in outcomes]
            )
            
        except Exception as e:
            logger.error(f"Failed to parse market data: {e}")
            raise
    
    def _parse_order_data(self, order_data: Dict[str, Any]) -> Order:
        """Parse order data from API response"""
        return Order(
            id=order_data.get("id", ""),
            market_id=order_data.get("market_id", ""),
            token_id=order_data.get("asset_id", ""),
            side=order_data.get("side", ""),
            size=float(order_data.get("original_size", 0.0)),
            price=float(order_data.get("price", 0.0)),
            status=order_data.get("status", ""),
            created_at=datetime.fromtimestamp(int(order_data.get("created_at", 0))),
            filled_size=float(order_data.get("size_matched", 0.0))
        )
    
    def _parse_position_data(self, pos_data: Dict[str, Any]) -> Position:
        """Parse position data from API response"""
        return Position(
            market_id=pos_data.get("market_id", ""),
            token_id=pos_data.get("asset_id", ""),
            side=pos_data.get("side", ""),
            size=float(pos_data.get("size", 0.0)),
            avg_price=float(pos_data.get("avg_price", 0.0)),
            current_price=float(pos_data.get("current_price", 0.0)),
            unrealized_pnl=float(pos_data.get("unrealized_pnl", 0.0)),
            realized_pnl=float(pos_data.get("realized_pnl", 0.0))
        )
    
    def _is_cached(self, cache_key: str) -> bool:
        """Check if data is cached and not expired"""
        if cache_key not in self._markets_cache:
            return False
        
        expiry = self._cache_expiry.get(cache_key, 0)
        return time.time() < expiry
    
    def _cache_market(self, cache_key: str, market: Market):
        """Cache market data"""
        self._markets_cache[cache_key] = market
        self._cache_expiry[cache_key] = time.time() + self._cache_ttl
    
    async def shutdown(self):
        """Cleanup resources"""
        logger.info("Shutting down Polymarket client...")
        
        # Close WebSocket connections
        if self.market_ws:
            self.market_ws.close()
        
        if self.user_ws:
            self.user_ws.close()
        
        # Close session
        self.session.close()
        
        logger.info("✅ Polymarket client shutdown complete")