"""
Web Dashboard - Real-time web interface for monitoring and controlling the trading orchestrator
Provides live metrics, controls, and comprehensive system overview
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

try:
    from fastapi import FastAPI, WebSocket, Request, HTTPException, Depends
    from fastapi.templating import Jinja2Templates
    from fastapi.staticfiles import StaticFiles
    from fastapi.security import HTTPBasic, HTTPBasicCredentials
    from fastapi.responses import HTMLResponse
    import uvicorn
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    print("FastAPI not available. Web dashboard will be disabled.")
    FastAPI = None


class WebDashboard:
    """
    Real-time web dashboard for monitoring and controlling the Master Trading Orchestrator.
    Provides live updates via WebSocket and REST API endpoints.
    """
    
    def __init__(self, orchestrator, config: Dict[str, Any]):
        if not FASTAPI_AVAILABLE:
            self.logger = logging.getLogger('WebDashboard')
            self.logger.warning("FastAPI not available. Web dashboard disabled.")
            return
            
        self.orchestrator = orchestrator
        self.config = config
        self.logger = logging.getLogger('WebDashboard')
        
        # Configuration
        self.host = config.get('host', '0.0.0.0')
        self.port = config.get('port', 8080)
        self.update_interval = config.get('update_interval_seconds', 5)
        self.auth_enabled = config.get('auth_enabled', False)
        self.username = config.get('username', 'admin')
        self.password = config.get('password', 'trading123')
        
        # FastAPI app
        self.app = FastAPI(title="Trading Orchestrator Dashboard", version="1.0.0")
        
        # Templates and static files
        template_dir = Path(__file__).parent.parent / "web_dashboard" / "templates"
        static_dir = Path(__file__).parent.parent / "web_dashboard" / "static"
        
        if template_dir.exists():
            self.templates = Jinja2Templates(directory=str(template_dir))
        else:
            self.templates = None
        
        if static_dir.exists():
            self.app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
        
        # Security
        if self.auth_enabled:
            self.security = HTTPBasic()
        
        # WebSocket connections
        self.websocket_connections = []
        
        # Setup routes
        self._setup_routes()
        
        self.logger.info("Web dashboard initialized")
    
    def _setup_routes(self):
        """Setup FastAPI routes"""
        if not FASTAPI_AVAILABLE:
            return
        
        @self.app.get("/", response_class=HTMLResponse)
        async def dashboard_home(request: Request, credentials: Optional[HTTPBasicCredentials] = None):
            if self.auth_enabled:
                credentials = Depends(self.security)(credentials)
                if not self._verify_credentials(credentials):
                    raise HTTPException(status_code=401, detail="Invalid credentials")
            
            if self.templates:
                return self.templates.TemplateResponse("dashboard.html", {"request": request})
            else:
                return self._get_simple_dashboard()
        
        @self.app.get("/api/status")
        async def get_status():
            return await self._get_system_status()
        
        @self.app.get("/api/metrics")
        async def get_metrics():
            return await self._get_performance_metrics()
        
        @self.app.get("/api/positions")
        async def get_positions():
            return await self._get_current_positions()
        
        @self.app.get("/api/strategies")
        async def get_strategies():
            return await self._get_strategy_status()
        
        @self.app.get("/api/errors")
        async def get_errors():
            return await self._get_recent_errors()
        
        @self.app.get("/api/alerts")
        async def get_alerts():
            return await self._get_active_alerts()
        
        @self.app.post("/api/control/{action}")
        async def control_action(action: str, credentials: Optional[HTTPBasicCredentials] = None):
            if self.auth_enabled:
                credentials = Depends(self.security)(credentials)
                if not self._verify_credentials(credentials):
                    raise HTTPException(status_code=401, detail="Invalid credentials")
            
            return await self._execute_control_action(action)
        
        @self.app.post("/api/strategy/{strategy_name}/{action}")
        async def strategy_control(strategy_name: str, action: str, credentials: Optional[HTTPBasicCredentials] = None):
            if self.auth_enabled:
                credentials = Depends(self.security)(credentials)
                if not self._verify_credentials(credentials):
                    raise HTTPException(status_code=401, detail="Invalid credentials")
            
            return await self._execute_strategy_action(strategy_name, action)
        
        @self.app.websocket("/ws/updates")
        async def websocket_updates(websocket: WebSocket):
            await self._handle_websocket(websocket)
    
    def _verify_credentials(self, credentials: HTTPBasicCredentials) -> bool:
        """Verify authentication credentials"""
        if credentials.username == self.username and credentials.password == self.password:
            return True
        return False
    
    async def _get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        try:
            orchestrator_status = self.orchestrator.get_status()
            
            return {
                "timestamp": datetime.now().isoformat(),
                "status": orchestrator_status.state.value,
                "uptime_hours": (datetime.now() - self.orchestrator.session_start_time).total_seconds() / 3600 if self.orchestrator.session_start_time else 0,
                "total_pnl": orchestrator_status.total_pnl,
                "daily_pnl": orchestrator_status.daily_pnl,
                "positions_count": orchestrator_status.positions_count,
                "active_strategies": orchestrator_status.active_strategies,
                "risk_utilization": orchestrator_status.risk_utilization,
                "total_trades": self.orchestrator.total_trades,
                "errors": len(orchestrator_status.errors)
            }
        except Exception as e:
            self.logger.error(f"Error getting system status: {e}")
            return {"error": str(e)}
    
    async def _get_performance_metrics(self) -> Dict[str, Any]:
        """Get performance metrics"""
        try:
            if hasattr(self.orchestrator, 'performance_tracker'):
                metrics = self.orchestrator.performance_tracker.get_current_metrics()
                strategy_metrics = self.orchestrator.performance_tracker.get_strategy_metrics()
                
                return {
                    "timestamp": datetime.now().isoformat(),
                    "overall": {
                        "total_pnl": metrics.total_pnl if metrics else 0,
                        "daily_pnl": metrics.daily_pnl if metrics else 0,
                        "total_return": metrics.total_return if metrics else 0,
                        "sharpe_ratio": metrics.sharpe_ratio if metrics else 0,
                        "max_drawdown": metrics.max_drawdown if metrics else 0,
                        "win_rate": metrics.win_rate if metrics else 0,
                        "trades_count": metrics.trades_count if metrics else 0,
                        "volatility": metrics.volatility if metrics else 0
                    },
                    "strategies": {
                        name: {
                            "total_pnl": perf.total_pnl,
                            "total_return": perf.total_return,
                            "trades_count": perf.trades_count,
                            "win_rate": perf.win_rate,
                            "allocation_pct": perf.allocation_pct,
                            "contribution": perf.contribution_to_portfolio
                        }
                        for name, perf in strategy_metrics.items()
                    }
                }
            else:
                return {"error": "Performance tracker not available"}
                
        except Exception as e:
            self.logger.error(f"Error getting performance metrics: {e}")
            return {"error": str(e)}
    
    async def _get_current_positions(self) -> Dict[str, Any]:
        """Get current positions"""
        try:
            if hasattr(self.orchestrator, 'execution_engine'):
                positions = await self.orchestrator.execution_engine.get_positions()
                
                return {
                    "timestamp": datetime.now().isoformat(),
                    "positions": positions,
                    "total_positions": len(positions),
                    "total_market_value": sum(pos.get('market_value', 0) for pos in positions),
                    "total_unrealized_pnl": sum(pos.get('unrealized_pnl', 0) for pos in positions)
                }
            else:
                return {"error": "Execution engine not available"}
                
        except Exception as e:
            self.logger.error(f"Error getting positions: {e}")
            return {"error": str(e)}
    
    async def _get_strategy_status(self) -> Dict[str, Any]:
        """Get strategy status information"""
        try:
            strategies_status = {}
            
            for name, strategy in self.orchestrator.strategies.items():
                allocation = self.orchestrator.strategy_allocations.get(name)
                strategies_status[name] = {
                    "enabled": allocation.enabled if allocation else False,
                    "allocation_pct": allocation.allocation_pct if allocation else 0,
                    "max_positions": allocation.max_positions if allocation else 0,
                    "is_running": strategy.is_running(),
                    "is_paused": strategy.is_paused(),
                    "health": await strategy.health_check()
                }
            
            return {
                "timestamp": datetime.now().isoformat(),
                "strategies": strategies_status
            }
            
        except Exception as e:
            self.logger.error(f"Error getting strategy status: {e}")
            return {"error": str(e)}
    
    async def _get_recent_errors(self) -> Dict[str, Any]:
        """Get recent errors"""
        try:
            if hasattr(self.orchestrator, 'error_handler'):
                recent_errors = self.orchestrator.error_handler.get_recent_errors(hours=24, limit=20)
                error_stats = self.orchestrator.error_handler.get_error_statistics()
                
                return {
                    "timestamp": datetime.now().isoformat(),
                    "recent_errors": recent_errors,
                    "statistics": error_stats
                }
            else:
                return {"error": "Error handler not available"}
                
        except Exception as e:
            self.logger.error(f"Error getting recent errors: {e}")
            return {"error": str(e)}
    
    async def _get_active_alerts(self) -> Dict[str, Any]:
        """Get active alerts"""
        try:
            if hasattr(self.orchestrator, 'monitoring_system'):
                active_alerts = self.orchestrator.monitoring_system.get_active_alerts()
                alert_summary = self.orchestrator.monitoring_system.get_alert_summary()
                
                return {
                    "timestamp": datetime.now().isoformat(),
                    "active_alerts": [
                        {
                            "id": alert.id,
                            "level": alert.level.value,
                            "title": alert.title,
                            "message": alert.message,
                            "component": alert.component,
                            "timestamp": alert.timestamp.isoformat(),
                            "acknowledged": alert.acknowledged
                        }
                        for alert in active_alerts
                    ],
                    "summary": alert_summary
                }
            else:
                return {"error": "Monitoring system not available"}
                
        except Exception as e:
            self.logger.error(f"Error getting active alerts: {e}")
            return {"error": str(e)}
    
    async def _execute_control_action(self, action: str) -> Dict[str, Any]:
        """Execute system control actions"""
        try:
            if action == "start":
                success = await self.orchestrator.start()
                return {"success": success, "message": f"System start {'successful' if success else 'failed'}"}
            
            elif action == "stop":
                success = await self.orchestrator.stop()
                return {"success": success, "message": f"System stop {'successful' if success else 'failed'}"}
            
            elif action == "pause":
                await self.orchestrator.pause()
                return {"success": True, "message": "System paused"}
            
            elif action == "resume":
                await self.orchestrator.resume()
                return {"success": True, "message": "System resumed"}
            
            elif action == "emergency_stop":
                await self.orchestrator.emergency_stop()
                return {"success": True, "message": "Emergency stop executed"}
            
            else:
                return {"success": False, "error": f"Unknown action: {action}"}
                
        except Exception as e:
            self.logger.error(f"Error executing control action {action}: {e}")
            return {"success": False, "error": str(e)}
    
    async def _execute_strategy_action(self, strategy_name: str, action: str) -> Dict[str, Any]:
        """Execute strategy-specific actions"""
        try:
            if strategy_name not in self.orchestrator.strategies:
                return {"success": False, "error": f"Strategy {strategy_name} not found"}
            
            if action == "enable":
                await self.orchestrator.enable_strategy(strategy_name)
                return {"success": True, "message": f"Strategy {strategy_name} enabled"}
            
            elif action == "disable":
                await self.orchestrator.disable_strategy(strategy_name)
                return {"success": True, "message": f"Strategy {strategy_name} disabled"}
            
            elif action == "restart":
                strategy = self.orchestrator.strategies[strategy_name]
                await strategy.restart()
                return {"success": True, "message": f"Strategy {strategy_name} restarted"}
            
            else:
                return {"success": False, "error": f"Unknown action: {action}"}
                
        except Exception as e:
            self.logger.error(f"Error executing strategy action {strategy_name}.{action}: {e}")
            return {"success": False, "error": str(e)}
    
    async def _handle_websocket(self, websocket: WebSocket):
        """Handle WebSocket connections for real-time updates"""
        await websocket.accept()
        self.websocket_connections.append(websocket)
        
        try:
            while True:
                # Send periodic updates
                update_data = await self._get_dashboard_update()
                await websocket.send_text(json.dumps(update_data))
                await asyncio.sleep(self.update_interval)
                
        except Exception as e:
            self.logger.error(f"WebSocket error: {e}")
        finally:
            if websocket in self.websocket_connections:
                self.websocket_connections.remove(websocket)
    
    async def _get_dashboard_update(self) -> Dict[str, Any]:
        """Get complete dashboard update data"""
        return {
            "timestamp": datetime.now().isoformat(),
            "status": await self._get_system_status(),
            "metrics": await self._get_performance_metrics(),
            "positions": await self._get_current_positions(),
            "strategies": await self._get_strategy_status(),
            "alerts": await self._get_active_alerts()
        }
    
    def _get_simple_dashboard(self) -> str:
        """Get simple HTML dashboard when templates are not available"""
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Trading Orchestrator Dashboard</title>
            <meta charset="UTF-8">
            <meta http-equiv="refresh" content="5">
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }
                .container { max-width: 1200px; margin: 0 auto; }
                .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                         color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; }
                .card { background: white; border-radius: 8px; padding: 20px; margin-bottom: 20px; 
                       box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
                .metric { display: inline-block; margin-right: 30px; }
                .metric-value { font-size: 24px; font-weight: bold; color: #333; }
                .metric-label { font-size: 12px; color: #666; text-transform: uppercase; }
                .status-running { color: #28a745; }
                .status-stopped { color: #dc3545; }
                .status-paused { color: #ffc107; }
                .positive { color: #28a745; }
                .negative { color: #dc3545; }
                table { width: 100%; border-collapse: collapse; }
                th, td { padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }
                th { background-color: #f8f9fa; font-weight: 600; }
                .control-buttons { margin: 10px 0; }
                .btn { padding: 8px 16px; margin-right: 10px; border: none; border-radius: 4px; 
                      background-color: #007bff; color: white; text-decoration: none; 
                      cursor: pointer; display: inline-block; }
                .btn-danger { background-color: #dc3545; }
                .btn-warning { background-color: #ffc107; color: #212529; }
                .btn-success { background-color: #28a745; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🚀 Master Trading Orchestrator</h1>
                    <p>Real-time monitoring and control dashboard</p>
                </div>
                
                <div class="card">
                    <h2>System Status</h2>
                    <div id="status-content">
                        <p>Loading system status...</p>
                    </div>
                </div>
                
                <div class="card">
                    <h2>Performance Metrics</h2>
                    <div id="metrics-content">
                        <p>Loading performance metrics...</p>
                    </div>
                </div>
                
                <div class="card">
                    <h2>Quick Actions</h2>
                    <div class="control-buttons">
                        <button class="btn btn-success" onclick="controlAction('start')">Start System</button>
                        <button class="btn btn-warning" onclick="controlAction('pause')">Pause Trading</button>
                        <button class="btn" onclick="controlAction('resume')">Resume Trading</button>
                        <button class="btn btn-danger" onclick="controlAction('stop')">Stop System</button>
                        <button class="btn btn-danger" onclick="controlAction('emergency_stop')">Emergency Stop</button>
                    </div>
                </div>
                
                <div class="card">
                    <h2>API Endpoints</h2>
                    <p>Access real-time data via REST API:</p>
                    <ul>
                        <li><a href="/api/status">/api/status</a> - System status</li>
                        <li><a href="/api/metrics">/api/metrics</a> - Performance metrics</li>
                        <li><a href="/api/positions">/api/positions</a> - Current positions</li>
                        <li><a href="/api/strategies">/api/strategies</a> - Strategy status</li>
                        <li><a href="/api/errors">/api/errors</a> - Recent errors</li>
                        <li><a href="/api/alerts">/api/alerts</a> - Active alerts</li>
                    </ul>
                </div>
            </div>
            
            <script>
                async function loadData() {
                    try {
                        // Load status
                        const statusResponse = await fetch('/api/status');
                        const statusData = await statusResponse.json();
                        updateStatusDisplay(statusData);
                        
                        // Load metrics
                        const metricsResponse = await fetch('/api/metrics');
                        const metricsData = await metricsResponse.json();
                        updateMetricsDisplay(metricsData);
                        
                    } catch (error) {
                        console.error('Error loading data:', error);
                    }
                }
                
                function updateStatusDisplay(data) {
                    const statusHtml = `
                        <div class="metric">
                            <div class="metric-value status-${data.status}">${data.status.toUpperCase()}</div>
                            <div class="metric-label">Status</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value ${data.total_pnl >= 0 ? 'positive' : 'negative'}">
                                $${data.total_pnl.toFixed(2)}
                            </div>
                            <div class="metric-label">Total P&L</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value ${data.daily_pnl >= 0 ? 'positive' : 'negative'}">
                                $${data.daily_pnl.toFixed(2)}
                            </div>
                            <div class="metric-label">Daily P&L</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${data.positions_count}</div>
                            <div class="metric-label">Positions</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${data.total_trades}</div>
                            <div class="metric-label">Total Trades</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${(data.risk_utilization * 100).toFixed(1)}%</div>
                            <div class="metric-label">Risk Utilization</div>
                        </div>
                    `;
                    document.getElementById('status-content').innerHTML = statusHtml;
                }
                
                function updateMetricsDisplay(data) {
                    if (data.error) {
                        document.getElementById('metrics-content').innerHTML = '<p>Error loading metrics</p>';
                        return;
                    }
                    
                    const overall = data.overall;
                    const metricsHtml = `
                        <div class="metric">
                            <div class="metric-value">${(overall.total_return * 100).toFixed(2)}%</div>
                            <div class="metric-label">Total Return</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${overall.sharpe_ratio.toFixed(2)}</div>
                            <div class="metric-label">Sharpe Ratio</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${overall.max_drawdown.toFixed(2)}%</div>
                            <div class="metric-label">Max Drawdown</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${(overall.win_rate * 100).toFixed(1)}%</div>
                            <div class="metric-label">Win Rate</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${overall.trades_count}</div>
                            <div class="metric-label">Total Trades</div>
                        </div>
                        <div class="metric">
                            <div class="metric-value">${overall.volatility.toFixed(2)}%</div>
                            <div class="metric-label">Volatility</div>
                        </div>
                    `;
                    document.getElementById('metrics-content').innerHTML = metricsHtml;
                }
                
                async function controlAction(action) {
                    try {
                        const response = await fetch(`/api/control/${action}`, { method: 'POST' });
                        const result = await response.json();
                        
                        if (result.success) {
                            alert(result.message);
                            setTimeout(loadData, 2000); // Refresh data after 2 seconds
                        } else {
                            alert('Error: ' + (result.error || result.message));
                        }
                    } catch (error) {
                        alert('Error executing action: ' + error.message);
                    }
                }
                
                // Load data on page load and refresh every 10 seconds
                loadData();
                setInterval(loadData, 10000);
            </script>
        </body>
        </html>
        """
    
    async def start(self):
        """Start the web dashboard server"""
        if not FASTAPI_AVAILABLE:
            self.logger.warning("FastAPI not available. Web dashboard cannot be started.")
            return False
        
        try:
            config = uvicorn.Config(
                app=self.app,
                host=self.host,
                port=self.port,
                log_level="info"
            )
            server = uvicorn.Server(config)
            
            # Start server in background task
            asyncio.create_task(server.serve())
            
            self.logger.info(f"Web dashboard started on http://{self.host}:{self.port}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start web dashboard: {e}")
            return False
    
    async def stop(self):
        """Stop the web dashboard server"""
        self.logger.info("Web dashboard stopped")
    
    async def broadcast_update(self, data: Dict[str, Any]):
        """Broadcast update to all connected WebSocket clients"""
        if not self.websocket_connections:
            return
        
        message = json.dumps(data)
        disconnected = []
        
        for websocket in self.websocket_connections:
            try:
                await websocket.send_text(message)
            except Exception:
                disconnected.append(websocket)
        
        # Remove disconnected clients
        for websocket in disconnected:
            self.websocket_connections.remove(websocket)