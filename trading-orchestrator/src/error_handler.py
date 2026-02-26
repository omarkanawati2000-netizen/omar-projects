"""
Error Handler - Comprehensive error handling, recovery, and escalation system
Handles errors gracefully with automatic recovery and intelligent escalation
"""

import asyncio
import logging
import traceback
import json
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict, deque
import pickle
import os


class ErrorSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RecoveryAction(Enum):
    RETRY = "retry"
    RESTART_COMPONENT = "restart_component"
    RESTART_SYSTEM = "restart_system"
    MANUAL_INTERVENTION = "manual_intervention"
    IGNORE = "ignore"


@dataclass
class ErrorRecord:
    id: str
    timestamp: datetime
    component: str
    error_type: str
    message: str
    severity: ErrorSeverity
    traceback: str
    context: Dict[str, Any]
    recovery_attempted: bool = False
    recovery_action: Optional[RecoveryAction] = None
    recovery_success: bool = False
    escalated: bool = False
    resolved: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RecoveryStrategy:
    error_pattern: str
    component: str
    action: RecoveryAction
    max_attempts: int
    backoff_seconds: float
    success_rate: float = 0.0
    last_used: Optional[datetime] = None


class ErrorHandler:
    """
    Advanced error handling system with intelligent recovery strategies,
    automatic escalation, and comprehensive error tracking.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.logger = logging.getLogger('ErrorHandler')
        self.config = config
        
        # Configuration
        self.auto_recovery = config.get('auto_recovery', True)
        self.max_recovery_attempts = config.get('max_recovery_attempts', 3)
        self.escalation_thresholds = config.get('escalation_thresholds', {})
        self.error_retention_days = config.get('error_retention_days', 30)
        
        # Error tracking
        self.errors: List[ErrorRecord] = []
        self.error_patterns = defaultdict(int)
        self.component_errors = defaultdict(list)
        self.recovery_attempts = defaultdict(int)
        
        # Recovery strategies
        self.recovery_strategies: List[RecoveryStrategy] = []
        self._load_default_recovery_strategies()
        
        # Circuit breakers
        self.circuit_breakers = {}
        self.circuit_breaker_thresholds = {
            'failure_rate': 0.5,  # 50% failure rate
            'min_requests': 10,   # Minimum requests before considering circuit break
            'timeout_seconds': 300  # 5 minute timeout
        }
        
        # Error rate tracking
        self.error_rate_window = deque(maxlen=100)  # Last 100 operations
        self.consecutive_errors = 0
        self.last_error_time = None
        
        # Recovery callbacks
        self.recovery_callbacks: Dict[str, Callable] = {}
        
        # Escalation tracking
        self.escalation_history = []
        self.manual_intervention_requests = []
    
    def handle_error(self, message: str, exception: Exception, 
                    component: str = "unknown", 
                    context: Dict[str, Any] = None,
                    severity: ErrorSeverity = ErrorSeverity.MEDIUM) -> str:
        """
        Main entry point for error handling
        
        Args:
            message: Human-readable error message
            exception: The exception that occurred
            component: Component where error occurred
            context: Additional context information
            severity: Error severity level
            
        Returns:
            str: Error ID for tracking
        """
        try:
            # Create error record
            error_record = self._create_error_record(
                message, exception, component, context, severity
            )
            
            # Store error
            self.errors.append(error_record)
            self._update_error_tracking(error_record)
            
            # Log the error
            self._log_error(error_record)
            
            # Check circuit breakers
            self._update_circuit_breakers(component, False)
            
            # Attempt automatic recovery if enabled
            if self.auto_recovery and severity in [ErrorSeverity.LOW, ErrorSeverity.MEDIUM]:
                asyncio.create_task(self._attempt_recovery(error_record))
            
            # Check for escalation
            asyncio.create_task(self._check_escalation_conditions(error_record))
            
            return error_record.id
            
        except Exception as e:
            # Error in error handling - log and continue
            self.logger.critical(f"Error in error handler: {e}")
            return ""
    
    def _create_error_record(self, message: str, exception: Exception, 
                           component: str, context: Dict[str, Any], 
                           severity: ErrorSeverity) -> ErrorRecord:
        """Create a comprehensive error record"""
        error_id = f"err_{int(datetime.now().timestamp() * 1000)}"
        
        return ErrorRecord(
            id=error_id,
            timestamp=datetime.now(),
            component=component,
            error_type=type(exception).__name__,
            message=message,
            severity=severity,
            traceback=traceback.format_exc(),
            context=context or {},
            metadata={
                'exception_args': str(exception.args) if exception.args else '',
                'exception_str': str(exception)
            }
        )
    
    def _update_error_tracking(self, error_record: ErrorRecord):
        """Update error tracking statistics"""
        # Update error patterns
        pattern_key = f"{error_record.component}:{error_record.error_type}"
        self.error_patterns[pattern_key] += 1
        
        # Update component errors
        self.component_errors[error_record.component].append(error_record.timestamp)
        
        # Update error rate tracking
        self.error_rate_window.append((datetime.now(), False))  # False = error
        
        # Update consecutive errors
        if self.last_error_time and (datetime.now() - self.last_error_time).total_seconds() < 60:
            self.consecutive_errors += 1
        else:
            self.consecutive_errors = 1
        
        self.last_error_time = datetime.now()
    
    def _log_error(self, error_record: ErrorRecord):
        """Log error with appropriate level"""
        log_message = (
            f"[{error_record.component}] {error_record.message} "
            f"({error_record.error_type}) - ID: {error_record.id}"
        )
        
        if error_record.severity == ErrorSeverity.CRITICAL:
            self.logger.critical(log_message)
        elif error_record.severity == ErrorSeverity.HIGH:
            self.logger.error(log_message)
        elif error_record.severity == ErrorSeverity.MEDIUM:
            self.logger.warning(log_message)
        else:
            self.logger.info(log_message)
        
        # Log full traceback for high severity errors
        if error_record.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            self.logger.error(f"Full traceback for {error_record.id}:\n{error_record.traceback}")
    
    async def _attempt_recovery(self, error_record: ErrorRecord):
        """Attempt automatic recovery for the error"""
        try:
            # Find applicable recovery strategy
            strategy = self._find_recovery_strategy(error_record)
            
            if not strategy:
                self.logger.info(f"No recovery strategy found for error {error_record.id}")
                return
            
            # Check if we've exceeded max attempts for this error pattern
            pattern_key = f"{error_record.component}:{error_record.error_type}"
            if self.recovery_attempts[pattern_key] >= self.max_recovery_attempts:
                self.logger.warning(f"Max recovery attempts exceeded for pattern: {pattern_key}")
                await self._escalate_error(error_record, "Max recovery attempts exceeded")
                return
            
            # Mark recovery attempt
            error_record.recovery_attempted = True
            error_record.recovery_action = strategy.action
            self.recovery_attempts[pattern_key] += 1
            
            self.logger.info(f"Attempting recovery for error {error_record.id} using strategy: {strategy.action.value}")
            
            # Execute recovery action
            success = await self._execute_recovery_action(strategy, error_record)
            
            error_record.recovery_success = success
            
            if success:
                error_record.resolved = True
                self._update_recovery_strategy_success(strategy, True)
                self.logger.info(f"Recovery successful for error {error_record.id}")
                
                # Reset consecutive errors on successful recovery
                self.consecutive_errors = 0
            else:
                self._update_recovery_strategy_success(strategy, False)
                self.logger.warning(f"Recovery failed for error {error_record.id}")
                
                # Consider escalation
                await self._escalate_error(error_record, "Recovery failed")
            
        except Exception as e:
            self.logger.error(f"Error during recovery attempt: {e}")
            error_record.recovery_success = False
    
    def _find_recovery_strategy(self, error_record: ErrorRecord) -> Optional[RecoveryStrategy]:
        """Find the best recovery strategy for an error"""
        matching_strategies = []
        
        for strategy in self.recovery_strategies:
            # Check if strategy applies to this component
            if strategy.component != "any" and strategy.component != error_record.component:
                continue
            
            # Check if error pattern matches
            if strategy.error_pattern in error_record.error_type or strategy.error_pattern == "any":
                matching_strategies.append(strategy)
        
        if not matching_strategies:
            return None
        
        # Return strategy with best success rate
        return max(matching_strategies, key=lambda s: s.success_rate)
    
    async def _execute_recovery_action(self, strategy: RecoveryStrategy, 
                                     error_record: ErrorRecord) -> bool:
        """Execute a specific recovery action"""
        try:
            if strategy.action == RecoveryAction.RETRY:
                return await self._retry_operation(error_record)
            
            elif strategy.action == RecoveryAction.RESTART_COMPONENT:
                return await self._restart_component(error_record.component)
            
            elif strategy.action == RecoveryAction.RESTART_SYSTEM:
                return await self._restart_system()
            
            elif strategy.action == RecoveryAction.IGNORE:
                self.logger.info(f"Ignoring error {error_record.id} as per recovery strategy")
                return True
            
            elif strategy.action == RecoveryAction.MANUAL_INTERVENTION:
                await self._request_manual_intervention(error_record)
                return False  # Manual intervention required
            
            else:
                self.logger.warning(f"Unknown recovery action: {strategy.action}")
                return False
            
        except Exception as e:
            self.logger.error(f"Error executing recovery action {strategy.action}: {e}")
            return False
    
    async def _retry_operation(self, error_record: ErrorRecord) -> bool:
        """Retry the operation that failed"""
        try:
            component = error_record.component
            
            # Get retry callback for component
            if component in self.recovery_callbacks:
                callback = self.recovery_callbacks[component]
                result = await callback(error_record.context)
                return result
            else:
                self.logger.warning(f"No retry callback registered for component: {component}")
                return False
            
        except Exception as e:
            self.logger.error(f"Error during retry operation: {e}")
            return False
    
    async def _restart_component(self, component: str) -> bool:
        """Restart a specific component"""
        try:
            restart_callback_key = f"{component}_restart"
            
            if restart_callback_key in self.recovery_callbacks:
                callback = self.recovery_callbacks[restart_callback_key]
                result = await callback({})
                
                if result:
                    self.logger.info(f"Component {component} restarted successfully")
                    return True
                else:
                    self.logger.error(f"Failed to restart component {component}")
                    return False
            else:
                self.logger.warning(f"No restart callback registered for component: {component}")
                return False
            
        except Exception as e:
            self.logger.error(f"Error restarting component {component}: {e}")
            return False
    
    async def _restart_system(self) -> bool:
        """Restart the entire system (use with caution)"""
        try:
            self.logger.critical("Attempting system restart due to critical error")
            
            if "system_restart" in self.recovery_callbacks:
                callback = self.recovery_callbacks["system_restart"]
                result = await callback({})
                return result
            else:
                self.logger.error("No system restart callback registered")
                return False
            
        except Exception as e:
            self.logger.error(f"Error during system restart: {e}")
            return False
    
    async def _request_manual_intervention(self, error_record: ErrorRecord):
        """Request manual intervention for error resolution"""
        try:
            intervention_request = {
                'error_id': error_record.id,
                'timestamp': datetime.now(),
                'component': error_record.component,
                'error_type': error_record.error_type,
                'message': error_record.message,
                'severity': error_record.severity.value,
                'context': error_record.context
            }
            
            self.manual_intervention_requests.append(intervention_request)
            
            # Send notification (would integrate with monitoring system)
            self.logger.critical(
                f"MANUAL INTERVENTION REQUIRED for error {error_record.id}: "
                f"{error_record.message}"
            )
            
        except Exception as e:
            self.logger.error(f"Error requesting manual intervention: {e}")
    
    def _update_recovery_strategy_success(self, strategy: RecoveryStrategy, success: bool):
        """Update recovery strategy success rate"""
        try:
            # Simple success rate calculation (could be more sophisticated)
            if strategy.success_rate == 0.0:
                strategy.success_rate = 1.0 if success else 0.0
            else:
                # Exponential moving average
                alpha = 0.1
                strategy.success_rate = (
                    alpha * (1.0 if success else 0.0) + 
                    (1 - alpha) * strategy.success_rate
                )
            
            strategy.last_used = datetime.now()
            
        except Exception as e:
            self.logger.error(f"Error updating recovery strategy success rate: {e}")
    
    async def _check_escalation_conditions(self, error_record: ErrorRecord):
        """Check if error should be escalated"""
        try:
            should_escalate = False
            escalation_reason = ""
            
            # Check severity-based escalation
            if error_record.severity == ErrorSeverity.CRITICAL:
                should_escalate = True
                escalation_reason = "Critical severity error"
            
            # Check consecutive error threshold
            consecutive_threshold = self.escalation_thresholds.get('consecutive_failures', 5)
            if self.consecutive_errors >= consecutive_threshold:
                should_escalate = True
                escalation_reason = f"Consecutive errors exceeded threshold ({consecutive_threshold})"
            
            # Check error rate threshold
            error_rate_threshold = self.escalation_thresholds.get('error_rate_per_hour', 10)
            recent_errors = len([
                e for e in self.errors 
                if (datetime.now() - e.timestamp).total_seconds() < 3600
            ])
            
            if recent_errors >= error_rate_threshold:
                should_escalate = True
                escalation_reason = f"Error rate exceeded threshold ({error_rate_threshold}/hour)"
            
            # Check component-specific error patterns
            component_errors_recent = len([
                ts for ts in self.component_errors[error_record.component]
                if (datetime.now() - ts).total_seconds() < 1800  # 30 minutes
            ])
            
            if component_errors_recent >= 5:
                should_escalate = True
                escalation_reason = f"Component {error_record.component} error spike"
            
            if should_escalate:
                await self._escalate_error(error_record, escalation_reason)
            
        except Exception as e:
            self.logger.error(f"Error checking escalation conditions: {e}")
    
    async def _escalate_error(self, error_record: ErrorRecord, reason: str):
        """Escalate an error to higher level support"""
        try:
            if error_record.escalated:
                return  # Already escalated
            
            error_record.escalated = True
            
            escalation_entry = {
                'error_id': error_record.id,
                'timestamp': datetime.now(),
                'reason': reason,
                'component': error_record.component,
                'severity': error_record.severity.value,
                'message': error_record.message
            }
            
            self.escalation_history.append(escalation_entry)
            
            self.logger.critical(
                f"ERROR ESCALATED - {reason}: "
                f"[{error_record.component}] {error_record.message} "
                f"(ID: {error_record.id})"
            )
            
            # Integration point for external escalation systems
            # (e.g., PagerDuty, email alerts, etc.)
            
        except Exception as e:
            self.logger.error(f"Error during escalation: {e}")
    
    def _load_default_recovery_strategies(self):
        """Load default recovery strategies"""
        default_strategies = [
            RecoveryStrategy(
                error_pattern="ConnectionError",
                component="any",
                action=RecoveryAction.RETRY,
                max_attempts=3,
                backoff_seconds=5.0
            ),
            RecoveryStrategy(
                error_pattern="TimeoutError",
                component="any",
                action=RecoveryAction.RETRY,
                max_attempts=2,
                backoff_seconds=10.0
            ),
            RecoveryStrategy(
                error_pattern="BrokerConnectionError",
                component="execution_engine",
                action=RecoveryAction.RESTART_COMPONENT,
                max_attempts=2,
                backoff_seconds=30.0
            ),
            RecoveryStrategy(
                error_pattern="DatabaseError",
                component="any",
                action=RecoveryAction.RESTART_COMPONENT,
                max_attempts=1,
                backoff_seconds=60.0
            ),
            RecoveryStrategy(
                error_pattern="MemoryError",
                component="any",
                action=RecoveryAction.RESTART_SYSTEM,
                max_attempts=1,
                backoff_seconds=0.0
            ),
            RecoveryStrategy(
                error_pattern="DataValidationError",
                component="any",
                action=RecoveryAction.IGNORE,
                max_attempts=1,
                backoff_seconds=0.0
            )
        ]
        
        self.recovery_strategies.extend(default_strategies)
        self.logger.info(f"Loaded {len(default_strategies)} default recovery strategies")
    
    def register_recovery_callback(self, component: str, callback: Callable):
        """Register a recovery callback for a component"""
        self.recovery_callbacks[component] = callback
        self.logger.info(f"Registered recovery callback for component: {component}")
    
    def add_recovery_strategy(self, strategy: RecoveryStrategy):
        """Add a custom recovery strategy"""
        self.recovery_strategies.append(strategy)
        self.logger.info(f"Added recovery strategy: {strategy.error_pattern} -> {strategy.action.value}")
    
    def _update_circuit_breakers(self, component: str, success: bool):
        """Update circuit breaker status"""
        try:
            if component not in self.circuit_breakers:
                self.circuit_breakers[component] = {
                    'state': 'closed',  # closed, open, half-open
                    'failure_count': 0,
                    'success_count': 0,
                    'last_failure': None,
                    'total_requests': 0
                }
            
            breaker = self.circuit_breakers[component]
            breaker['total_requests'] += 1
            
            if success:
                breaker['success_count'] += 1
                if breaker['state'] == 'half-open' and breaker['success_count'] >= 3:
                    breaker['state'] = 'closed'
                    breaker['failure_count'] = 0
                    self.logger.info(f"Circuit breaker for {component} closed (recovered)")
            else:
                breaker['failure_count'] += 1
                breaker['last_failure'] = datetime.now()
                
                # Check if should open circuit breaker
                if breaker['total_requests'] >= self.circuit_breaker_thresholds['min_requests']:
                    failure_rate = breaker['failure_count'] / breaker['total_requests']
                    if failure_rate >= self.circuit_breaker_thresholds['failure_rate']:
                        if breaker['state'] != 'open':
                            breaker['state'] = 'open'
                            self.logger.warning(f"Circuit breaker for {component} opened (failure rate: {failure_rate:.2%})")
            
            # Check if should transition to half-open
            if (breaker['state'] == 'open' and 
                breaker['last_failure'] and
                (datetime.now() - breaker['last_failure']).total_seconds() > 
                self.circuit_breaker_thresholds['timeout_seconds']):
                
                breaker['state'] = 'half-open'
                breaker['success_count'] = 0
                self.logger.info(f"Circuit breaker for {component} half-opened (testing)")
            
        except Exception as e:
            self.logger.error(f"Error updating circuit breaker: {e}")
    
    def is_circuit_breaker_open(self, component: str) -> bool:
        """Check if circuit breaker is open for a component"""
        if component not in self.circuit_breakers:
            return False
        
        return self.circuit_breakers[component]['state'] == 'open'
    
    async def test_recovery_systems(self) -> bool:
        """Test recovery systems functionality"""
        try:
            self.logger.info("Testing error recovery systems...")
            
            # Test basic error handling
            test_exception = Exception("Test error for recovery system validation")
            error_id = self.handle_error(
                "Test error for system validation",
                test_exception,
                "test_component",
                {"test": True},
                ErrorSeverity.LOW
            )
            
            # Check if error was recorded
            test_error = None
            for error in self.errors:
                if error.id == error_id:
                    test_error = error
                    break
            
            if not test_error:
                self.logger.error("Test error was not recorded properly")
                return False
            
            # Test recovery strategy matching
            strategy = self._find_recovery_strategy(test_error)
            if not strategy:
                self.logger.warning("No recovery strategy found for test error (this may be expected)")
            
            # Mark test error as resolved
            test_error.resolved = True
            
            self.logger.info("Error recovery system test completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Error recovery system test failed: {e}")
            return False
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get comprehensive error statistics"""
        try:
            current_time = datetime.now()
            
            # Recent errors (last 24 hours)
            recent_errors = [
                e for e in self.errors 
                if (current_time - e.timestamp).total_seconds() < 86400
            ]
            
            # Group by severity
            severity_counts = {severity.value: 0 for severity in ErrorSeverity}
            for error in recent_errors:
                severity_counts[error.severity.value] += 1
            
            # Component error counts
            component_counts = defaultdict(int)
            for error in recent_errors:
                component_counts[error.component] += 1
            
            # Recovery success rate
            recovery_attempted = [e for e in recent_errors if e.recovery_attempted]
            recovery_success_rate = 0.0
            if recovery_attempted:
                successful_recoveries = len([e for e in recovery_attempted if e.recovery_success])
                recovery_success_rate = successful_recoveries / len(recovery_attempted)
            
            # Error rate
            hourly_errors = len([
                e for e in self.errors 
                if (current_time - e.timestamp).total_seconds() < 3600
            ])
            
            return {
                'total_errors': len(self.errors),
                'recent_errors_24h': len(recent_errors),
                'hourly_error_rate': hourly_errors,
                'consecutive_errors': self.consecutive_errors,
                'severity_breakdown': severity_counts,
                'component_breakdown': dict(component_counts),
                'recovery_success_rate': recovery_success_rate,
                'escalated_errors': len([e for e in recent_errors if e.escalated]),
                'unresolved_errors': len([e for e in recent_errors if not e.resolved]),
                'manual_interventions': len(self.manual_intervention_requests),
                'circuit_breaker_status': {
                    comp: breaker['state'] 
                    for comp, breaker in self.circuit_breakers.items()
                }
            }
            
        except Exception as e:
            self.logger.error(f"Error getting error statistics: {e}")
            return {}
    
    def get_recent_errors(self, hours: int = 24, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent errors for display"""
        try:
            cutoff_time = datetime.now() - timedelta(hours=hours)
            
            recent_errors = [
                e for e in self.errors 
                if e.timestamp >= cutoff_time
            ]
            
            # Sort by timestamp (newest first) and limit
            recent_errors.sort(key=lambda x: x.timestamp, reverse=True)
            recent_errors = recent_errors[:limit]
            
            # Convert to dict format
            error_list = []
            for error in recent_errors:
                error_list.append({
                    'id': error.id,
                    'timestamp': error.timestamp.isoformat(),
                    'component': error.component,
                    'error_type': error.error_type,
                    'message': error.message,
                    'severity': error.severity.value,
                    'recovery_attempted': error.recovery_attempted,
                    'recovery_success': error.recovery_success,
                    'escalated': error.escalated,
                    'resolved': error.resolved
                })
            
            return error_list
            
        except Exception as e:
            self.logger.error(f"Error getting recent errors: {e}")
            return []
    
    def clear_old_errors(self, days: int = None):
        """Clear old errors to free memory"""
        try:
            days = days or self.error_retention_days
            cutoff_time = datetime.now() - timedelta(days=days)
            
            old_count = len(self.errors)
            self.errors = [e for e in self.errors if e.timestamp >= cutoff_time]
            cleared_count = old_count - len(self.errors)
            
            # Clear old component error timestamps
            for component in self.component_errors:
                old_timestamps = self.component_errors[component]
                self.component_errors[component] = [
                    ts for ts in old_timestamps if ts >= cutoff_time
                ]
            
            if cleared_count > 0:
                self.logger.info(f"Cleared {cleared_count} old error records")
            
        except Exception as e:
            self.logger.error(f"Error clearing old errors: {e}")
    
    def export_error_data(self) -> Dict[str, Any]:
        """Export comprehensive error data for analysis"""
        return {
            'timestamp': datetime.now().isoformat(),
            'statistics': self.get_error_statistics(),
            'recent_errors': self.get_recent_errors(hours=24, limit=100),
            'escalation_history': [
                {
                    'error_id': entry['error_id'],
                    'timestamp': entry['timestamp'].isoformat(),
                    'reason': entry['reason'],
                    'component': entry['component']
                }
                for entry in self.escalation_history[-50:]  # Last 50 escalations
            ],
            'manual_interventions': self.manual_intervention_requests[-20:],  # Last 20 requests
            'recovery_strategies': [
                {
                    'error_pattern': strategy.error_pattern,
                    'component': strategy.component,
                    'action': strategy.action.value,
                    'success_rate': strategy.success_rate,
                    'last_used': strategy.last_used.isoformat() if strategy.last_used else None
                }
                for strategy in self.recovery_strategies
            ],
            'circuit_breakers': self.circuit_breakers
        }