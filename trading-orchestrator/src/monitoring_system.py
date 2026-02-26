"""
Monitoring System - Real-time system monitoring, alerting, and health checks
Tracks system performance, generates alerts, and maintains system health
"""

import asyncio
import logging
import psutil
import time
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json
import smtplib
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart


class AlertLevel(Enum):
    INFO = "info"
    WARNING = "warning" 
    ERROR = "error"
    CRITICAL = "critical"


class AlertChannel(Enum):
    EMAIL = "email"
    SLACK = "slack"
    DISCORD = "discord"
    SMS = "sms"
    LOG = "log"


@dataclass
class Alert:
    id: str
    level: AlertLevel
    title: str
    message: str
    component: str
    timestamp: datetime
    acknowledged: bool = False
    resolved: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SystemMetrics:
    timestamp: datetime
    cpu_usage: float
    memory_usage: float
    disk_usage: float
    network_io: Dict[str, float]
    process_count: int
    uptime_seconds: float
    trading_metrics: Dict[str, Any] = field(default_factory=dict)


class MonitoringSystem:
    """
    Comprehensive monitoring system for the trading orchestrator with
    real-time metrics, alerting, and automated health checks.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger('MonitoringSystem')
        self.config = config
        
        # Configuration
        self.heartbeat_interval = config.get('heartbeat_interval_seconds', 30)
        self.metrics_retention_days = config.get('metrics_retention_days', 30)
        self.alert_thresholds = config.get('alert_thresholds', {})
        self.notification_channels = config.get('notification_channels', [])
        
        # State tracking
        self.alerts: List[Alert] = []
        self.metrics_history: List[SystemMetrics] = []
        self.component_status = {}
        self.start_time = datetime.now()
        
        # Alert management
        self.alert_cooldown = {}  # Prevent spam
        self.alert_escalation = {}
        
        # Performance baseline
        self.baseline_metrics = None
        self.anomaly_threshold = 2.0  # Standard deviations
        
        # External monitoring
        self.external_health_checks = []
    
    async def start(self):
        """Initialize monitoring system"""
        try:
            # Start monitoring tasks
            asyncio.create_task(self._monitor_system_metrics())
            asyncio.create_task(self._monitor_trading_health())
            asyncio.create_task(self._process_alerts())
            asyncio.create_task(self._cleanup_old_data())
            
            # Initialize baseline
            await self._establish_baseline()
            
            self.logger.info("Monitoring System started successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to start Monitoring System: {e}")
            raise
    
    async def stop(self):
        """Cleanup monitoring system resources"""
        try:
            # Send final status alert
            await self.send_alert(
                AlertLevel.INFO,
                "System Shutdown",
                "Trading orchestrator monitoring system shutting down",
                "monitoring"
            )
            
            self.logger.info("Monitoring System stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping Monitoring System: {e}")
    
    async def update_metrics(self, trading_metrics: Dict[str, Any]):
        """Update trading-specific metrics"""
        try:
            # Collect system metrics
            system_metrics = await self._collect_system_metrics()
            system_metrics.trading_metrics = trading_metrics
            
            # Store metrics
            self.metrics_history.append(system_metrics)
            
            # Check for alerts
            await self._check_metric_thresholds(system_metrics)
            
            # Detect anomalies
            await self._detect_anomalies(system_metrics)
            
        except Exception as e:
            self.logger.error(f"Error updating metrics: {e}")
    
    async def _collect_system_metrics(self) -> SystemMetrics:
        """Collect current system performance metrics"""
        try:
            # CPU usage
            cpu_usage = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_usage = memory.percent
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_usage = disk.percent
            
            # Network I/O
            network = psutil.net_io_counters()
            network_io = {
                'bytes_sent': network.bytes_sent,
                'bytes_recv': network.bytes_recv,
                'packets_sent': network.packets_sent,
                'packets_recv': network.packets_recv
            }
            
            # Process count
            process_count = len(psutil.pids())
            
            # Uptime
            uptime_seconds = (datetime.now() - self.start_time).total_seconds()
            
            return SystemMetrics(
                timestamp=datetime.now(),
                cpu_usage=cpu_usage,
                memory_usage=memory_usage,
                disk_usage=disk_usage,
                network_io=network_io,
                process_count=process_count,
                uptime_seconds=uptime_seconds
            )
            
        except Exception as e:
            self.logger.error(f"Error collecting system metrics: {e}")
            return SystemMetrics(
                timestamp=datetime.now(),
                cpu_usage=0, memory_usage=0, disk_usage=0,
                network_io={}, process_count=0, uptime_seconds=0
            )
    
    async def _check_metric_thresholds(self, metrics: SystemMetrics):
        """Check if metrics exceed configured thresholds"""
        try:
            thresholds = self.alert_thresholds
            
            # CPU usage check
            cpu_warning = thresholds.get('cpu_warning', 80)
            cpu_critical = thresholds.get('cpu_critical', 95)
            
            if metrics.cpu_usage >= cpu_critical:
                await self.send_alert(
                    AlertLevel.CRITICAL,
                    "Critical CPU Usage",
                    f"CPU usage is {metrics.cpu_usage:.1f}% (critical threshold: {cpu_critical}%)",
                    "system",
                    cooldown_minutes=10
                )
            elif metrics.cpu_usage >= cpu_warning:
                await self.send_alert(
                    AlertLevel.WARNING,
                    "High CPU Usage",
                    f"CPU usage is {metrics.cpu_usage:.1f}% (warning threshold: {cpu_warning}%)",
                    "system",
                    cooldown_minutes=15
                )
            
            # Memory usage check
            memory_warning = thresholds.get('memory_warning', 85)
            memory_critical = thresholds.get('memory_critical', 95)
            
            if metrics.memory_usage >= memory_critical:
                await self.send_alert(
                    AlertLevel.CRITICAL,
                    "Critical Memory Usage",
                    f"Memory usage is {metrics.memory_usage:.1f}% (critical threshold: {memory_critical}%)",
                    "system",
                    cooldown_minutes=10
                )
            elif metrics.memory_usage >= memory_warning:
                await self.send_alert(
                    AlertLevel.WARNING,
                    "High Memory Usage",
                    f"Memory usage is {metrics.memory_usage:.1f}% (warning threshold: {memory_warning}%)",
                    "system",
                    cooldown_minutes=15
                )
            
            # Disk usage check
            disk_warning = thresholds.get('disk_warning', 85)
            disk_critical = thresholds.get('disk_critical', 95)
            
            if metrics.disk_usage >= disk_critical:
                await self.send_alert(
                    AlertLevel.CRITICAL,
                    "Critical Disk Usage",
                    f"Disk usage is {metrics.disk_usage:.1f}% (critical threshold: {disk_critical}%)",
                    "system",
                    cooldown_minutes=60
                )
            elif metrics.disk_usage >= disk_warning:
                await self.send_alert(
                    AlertLevel.WARNING,
                    "High Disk Usage",
                    f"Disk usage is {metrics.disk_usage:.1f}% (warning threshold: {disk_warning}%)",
                    "system",
                    cooldown_minutes=120
                )
            
            # Trading metrics checks
            trading_metrics = metrics.trading_metrics
            
            # Daily loss check
            daily_pnl = trading_metrics.get('daily_pnl', 0)
            max_daily_loss = thresholds.get('max_daily_loss', 1000)
            
            if daily_pnl < -max_daily_loss:
                await self.send_alert(
                    AlertLevel.CRITICAL,
                    "Daily Loss Limit Exceeded",
                    f"Daily P&L is ${daily_pnl:.2f} (limit: ${-max_daily_loss:.2f})",
                    "trading",
                    cooldown_minutes=30
                )
            
            # Risk utilization check
            risk_utilization = trading_metrics.get('risk_utilization', 0)
            if risk_utilization > thresholds.get('risk_utilization_warning', 0.8):
                await self.send_alert(
                    AlertLevel.WARNING,
                    "High Risk Utilization",
                    f"Risk utilization is {risk_utilization:.1%}",
                    "trading",
                    cooldown_minutes=30
                )
            
        except Exception as e:
            self.logger.error(f"Error checking metric thresholds: {e}")
    
    async def _detect_anomalies(self, current_metrics: SystemMetrics):
        """Detect anomalies in system behavior"""
        try:
            if not self.baseline_metrics or len(self.metrics_history) < 10:
                return
            
            # Get recent metrics for comparison
            recent_metrics = self.metrics_history[-10:]
            
            # Check CPU usage anomaly
            recent_cpu = [m.cpu_usage for m in recent_metrics]
            cpu_mean = sum(recent_cpu) / len(recent_cpu)
            cpu_std = (sum((x - cpu_mean) ** 2 for x in recent_cpu) / len(recent_cpu)) ** 0.5
            
            if cpu_std > 0 and abs(current_metrics.cpu_usage - cpu_mean) > (self.anomaly_threshold * cpu_std):
                await self.send_alert(
                    AlertLevel.WARNING,
                    "CPU Usage Anomaly Detected",
                    f"CPU usage {current_metrics.cpu_usage:.1f}% is unusual (recent avg: {cpu_mean:.1f}%)",
                    "anomaly",
                    cooldown_minutes=60
                )
            
            # Check trading performance anomaly
            trading_metrics = current_metrics.trading_metrics
            if 'total_trades' in trading_metrics:
                recent_trades = [m.trading_metrics.get('total_trades', 0) for m in recent_metrics]
                current_trades = trading_metrics['total_trades']
                
                if recent_trades and current_trades > max(recent_trades) * 3:
                    await self.send_alert(
                        AlertLevel.INFO,
                        "High Trading Volume Detected",
                        f"Current trade count ({current_trades}) is unusually high",
                        "anomaly",
                        cooldown_minutes=120
                    )
            
        except Exception as e:
            self.logger.error(f"Error detecting anomalies: {e}")
    
    async def send_alert(self, level: AlertLevel, title: str, message: str, 
                        component: str, cooldown_minutes: int = 5, 
                        metadata: Dict[str, Any] = None) -> str:
        """Send an alert through configured notification channels"""
        try:
            # Check cooldown
            alert_key = f"{component}:{title}"
            if alert_key in self.alert_cooldown:
                last_sent = self.alert_cooldown[alert_key]
                if (datetime.now() - last_sent).total_seconds() < (cooldown_minutes * 60):
                    return ""  # Skip due to cooldown
            
            # Create alert
            alert_id = f"alert_{int(time.time() * 1000)}"
            alert = Alert(
                id=alert_id,
                level=level,
                title=title,
                message=message,
                component=component,
                timestamp=datetime.now(),
                metadata=metadata or {}
            )
            
            self.alerts.append(alert)
            self.alert_cooldown[alert_key] = datetime.now()
            
            # Send through notification channels
            for channel in self.notification_channels:
                await self._send_notification(alert, channel)
            
            # Log the alert
            log_method = getattr(self.logger, level.value, self.logger.info)
            log_method(f"ALERT [{component}] {title}: {message}")
            
            return alert_id
            
        except Exception as e:
            self.logger.error(f"Error sending alert: {e}")
            return ""
    
    async def _send_notification(self, alert: Alert, channel: Dict[str, Any]):
        """Send notification through specific channel"""
        try:
            channel_type = channel.get('type')
            
            if channel_type == 'email':
                await self._send_email_notification(alert, channel)
            elif channel_type == 'slack':
                await self._send_slack_notification(alert, channel)
            elif channel_type == 'discord':
                await self._send_discord_notification(alert, channel)
            elif channel_type == 'webhook':
                await self._send_webhook_notification(alert, channel)
            
        except Exception as e:
            self.logger.error(f"Error sending notification via {channel.get('type', 'unknown')}: {e}")
    
    async def _send_email_notification(self, alert: Alert, channel: Dict[str, Any]):
        """Send email notification"""
        try:
            smtp_server = channel.get('smtp_server', 'localhost')
            smtp_port = channel.get('smtp_port', 587)
            username = channel.get('username', '')
            password = channel.get('password', '')
            from_email = channel.get('from_email', '')
            to_emails = channel.get('to_emails', [])
            
            if not to_emails:
                return
            
            # Create email
            msg = MimeMultipart()
            msg['From'] = from_email
            msg['To'] = ', '.join(to_emails)
            msg['Subject'] = f"[{alert.level.value.upper()}] {alert.title}"
            
            body = f"""
Trading Orchestrator Alert

Level: {alert.level.value.upper()}
Component: {alert.component}
Time: {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}

Message:
{alert.message}

Alert ID: {alert.id}
            """
            
            msg.attach(MimeText(body, 'plain'))
            
            # Send email
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            if username and password:
                server.login(username, password)
            server.send_message(msg)
            server.quit()
            
            self.logger.info(f"Email notification sent for alert {alert.id}")
            
        except Exception as e:
            self.logger.error(f"Error sending email notification: {e}")
    
    async def _send_slack_notification(self, alert: Alert, channel: Dict[str, Any]):
        """Send Slack notification (placeholder)"""
        # Placeholder for Slack integration
        self.logger.info(f"Slack notification (placeholder): {alert.title}")
    
    async def _send_discord_notification(self, alert: Alert, channel: Dict[str, Any]):
        """Send Discord notification (placeholder)"""
        # Placeholder for Discord integration
        self.logger.info(f"Discord notification (placeholder): {alert.title}")
    
    async def _send_webhook_notification(self, alert: Alert, channel: Dict[str, Any]):
        """Send webhook notification (placeholder)"""
        # Placeholder for webhook integration
        self.logger.info(f"Webhook notification (placeholder): {alert.title}")
    
    async def _monitor_system_metrics(self):
        """Background task to continuously monitor system metrics"""
        while True:
            try:
                metrics = await self._collect_system_metrics()
                await self._check_metric_thresholds(metrics)
                await asyncio.sleep(self.heartbeat_interval)
                
            except Exception as e:
                self.logger.error(f"Error in system metrics monitoring: {e}")
                await asyncio.sleep(60)
    
    async def _monitor_trading_health(self):
        """Background task to monitor trading system health"""
        while True:
            try:
                # Check component health
                await self._check_component_health()
                
                # Check external services
                await self._check_external_services()
                
                await asyncio.sleep(self.heartbeat_interval * 2)
                
            except Exception as e:
                self.logger.error(f"Error in trading health monitoring: {e}")
                await asyncio.sleep(60)
    
    async def _check_component_health(self):
        """Check health of trading system components"""
        try:
            components = ['orchestrator', 'risk_manager', 'execution_engine', 'signal_processor']
            
            for component in components:
                # This would check actual component health in practice
                # For now, just simulate health checks
                is_healthy = True  # Placeholder
                
                current_status = self.component_status.get(component, True)
                
                if is_healthy != current_status:
                    if is_healthy:
                        await self.send_alert(
                            AlertLevel.INFO,
                            f"{component.title()} Recovered",
                            f"Component {component} is now healthy",
                            component
                        )
                    else:
                        await self.send_alert(
                            AlertLevel.ERROR,
                            f"{component.title()} Unhealthy",
                            f"Component {component} has failed health check",
                            component
                        )
                
                self.component_status[component] = is_healthy
            
        except Exception as e:
            self.logger.error(f"Error checking component health: {e}")
    
    async def _check_external_services(self):
        """Check external service connectivity"""
        try:
            # Check market data connectivity
            # Check broker connectivity
            # Check database connectivity
            # This would be implemented based on actual dependencies
            pass
            
        except Exception as e:
            self.logger.error(f"Error checking external services: {e}")
    
    async def _process_alerts(self):
        """Background task to process and manage alerts"""
        while True:
            try:
                current_time = datetime.now()
                
                # Auto-resolve old alerts
                for alert in self.alerts:
                    if not alert.resolved:
                        age_hours = (current_time - alert.timestamp).total_seconds() / 3600
                        if age_hours > 24:  # Auto-resolve after 24 hours
                            alert.resolved = True
                
                # Escalate critical alerts
                await self._escalate_critical_alerts()
                
                await asyncio.sleep(300)  # Check every 5 minutes
                
            except Exception as e:
                self.logger.error(f"Error processing alerts: {e}")
                await asyncio.sleep(300)
    
    async def _escalate_critical_alerts(self):
        """Escalate unacknowledged critical alerts"""
        try:
            current_time = datetime.now()
            
            for alert in self.alerts:
                if (alert.level == AlertLevel.CRITICAL and 
                    not alert.acknowledged and 
                    not alert.resolved):
                    
                    age_minutes = (current_time - alert.timestamp).total_seconds() / 60
                    
                    # Escalate after 15 minutes
                    if age_minutes > 15 and alert.id not in self.alert_escalation:
                        await self.send_alert(
                            AlertLevel.CRITICAL,
                            f"ESCALATED: {alert.title}",
                            f"Critical alert not acknowledged after 15 minutes: {alert.message}",
                            "escalation",
                            cooldown_minutes=60
                        )
                        self.alert_escalation[alert.id] = current_time
            
        except Exception as e:
            self.logger.error(f"Error escalating alerts: {e}")
    
    async def _cleanup_old_data(self):
        """Clean up old metrics and alert data"""
        while True:
            try:
                current_time = datetime.now()
                cutoff_time = current_time - timedelta(days=self.metrics_retention_days)
                
                # Clean old metrics
                self.metrics_history = [
                    m for m in self.metrics_history 
                    if m.timestamp >= cutoff_time
                ]
                
                # Clean old alerts
                self.alerts = [
                    a for a in self.alerts 
                    if a.timestamp >= cutoff_time
                ]
                
                # Clean old cooldowns
                cutoff_cooldown = current_time - timedelta(days=1)
                self.alert_cooldown = {
                    k: v for k, v in self.alert_cooldown.items()
                    if v >= cutoff_cooldown
                }
                
                self.logger.info("Cleaned up old monitoring data")
                
                await asyncio.sleep(3600 * 6)  # Clean every 6 hours
                
            except Exception as e:
                self.logger.error(f"Error cleaning up old data: {e}")
                await asyncio.sleep(3600)
    
    async def _establish_baseline(self):
        """Establish baseline metrics for anomaly detection"""
        try:
            # Collect baseline over several intervals
            baseline_samples = []
            
            for _ in range(5):
                metrics = await self._collect_system_metrics()
                baseline_samples.append(metrics)
                await asyncio.sleep(10)
            
            # Calculate baseline averages
            if baseline_samples:
                self.baseline_metrics = {
                    'cpu_usage': sum(m.cpu_usage for m in baseline_samples) / len(baseline_samples),
                    'memory_usage': sum(m.memory_usage for m in baseline_samples) / len(baseline_samples),
                    'disk_usage': sum(m.disk_usage for m in baseline_samples) / len(baseline_samples)
                }
                
                self.logger.info(f"Established baseline metrics: {self.baseline_metrics}")
            
        except Exception as e:
            self.logger.error(f"Error establishing baseline: {e}")
    
    def acknowledge_alert(self, alert_id: str) -> bool:
        """Acknowledge an alert"""
        try:
            for alert in self.alerts:
                if alert.id == alert_id:
                    alert.acknowledged = True
                    self.logger.info(f"Alert acknowledged: {alert_id}")
                    return True
            return False
            
        except Exception as e:
            self.logger.error(f"Error acknowledging alert: {e}")
            return False
    
    def resolve_alert(self, alert_id: str) -> bool:
        """Resolve an alert"""
        try:
            for alert in self.alerts:
                if alert.id == alert_id:
                    alert.resolved = True
                    self.logger.info(f"Alert resolved: {alert_id}")
                    return True
            return False
            
        except Exception as e:
            self.logger.error(f"Error resolving alert: {e}")
            return False
    
    def get_active_alerts(self) -> List[Alert]:
        """Get list of active (unresolved) alerts"""
        return [alert for alert in self.alerts if not alert.resolved]
    
    def get_alert_summary(self) -> Dict[str, Any]:
        """Get summary of current alerts"""
        active_alerts = self.get_active_alerts()
        
        return {
            'total_alerts': len(self.alerts),
            'active_alerts': len(active_alerts),
            'critical_alerts': len([a for a in active_alerts if a.level == AlertLevel.CRITICAL]),
            'warning_alerts': len([a for a in active_alerts if a.level == AlertLevel.WARNING]),
            'unacknowledged_alerts': len([a for a in active_alerts if not a.acknowledged]),
            'last_alert_time': max([a.timestamp for a in self.alerts]) if self.alerts else None
        }
    
    def get_system_health_status(self) -> Dict[str, Any]:
        """Get overall system health status"""
        try:
            latest_metrics = self.metrics_history[-1] if self.metrics_history else None
            active_alerts = self.get_active_alerts()
            critical_alerts = [a for a in active_alerts if a.level == AlertLevel.CRITICAL]
            
            # Determine overall health
            if critical_alerts:
                health_status = "critical"
            elif len(active_alerts) > 5:
                health_status = "warning"
            elif latest_metrics and (
                latest_metrics.cpu_usage > 80 or 
                latest_metrics.memory_usage > 80
            ):
                health_status = "warning"
            else:
                health_status = "healthy"
            
            return {
                'status': health_status,
                'uptime_hours': (datetime.now() - self.start_time).total_seconds() / 3600,
                'current_metrics': {
                    'cpu_usage': latest_metrics.cpu_usage if latest_metrics else 0,
                    'memory_usage': latest_metrics.memory_usage if latest_metrics else 0,
                    'disk_usage': latest_metrics.disk_usage if latest_metrics else 0
                } if latest_metrics else {},
                'component_status': self.component_status,
                'alert_summary': self.get_alert_summary()
            }
            
        except Exception as e:
            self.logger.error(f"Error getting system health status: {e}")
            return {'status': 'error', 'error': str(e)}
    
    def export_monitoring_data(self) -> Dict[str, Any]:
        """Export comprehensive monitoring data"""
        return {
            'timestamp': datetime.now().isoformat(),
            'system_health': self.get_system_health_status(),
            'recent_metrics': [
                {
                    'timestamp': m.timestamp.isoformat(),
                    'cpu_usage': m.cpu_usage,
                    'memory_usage': m.memory_usage,
                    'disk_usage': m.disk_usage,
                    'trading_metrics': m.trading_metrics
                }
                for m in self.metrics_history[-50:]  # Last 50 metrics
            ],
            'recent_alerts': [
                {
                    'id': a.id,
                    'level': a.level.value,
                    'title': a.title,
                    'message': a.message,
                    'component': a.component,
                    'timestamp': a.timestamp.isoformat(),
                    'acknowledged': a.acknowledged,
                    'resolved': a.resolved
                }
                for a in self.alerts[-20:]  # Last 20 alerts
            ]
        }