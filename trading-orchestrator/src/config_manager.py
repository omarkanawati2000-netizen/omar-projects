"""
Configuration Manager - Unified configuration system for the trading orchestrator
Supports hot-reloading, validation, and multiple risk presets
"""

import json
import os
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
from pathlib import Path
import jsonschema
from jsonschema import validate


@dataclass
class RiskPreset:
    name: str
    max_portfolio_risk: float
    max_position_size: float
    max_daily_loss: float
    max_weekly_loss: float
    max_drawdown: float
    position_limit: int
    correlation_limit: float


@dataclass
class ExecutionConfig:
    slippage_tolerance: float
    timeout_seconds: int
    retry_attempts: int
    order_type_default: str
    close_positions_on_stop: bool


@dataclass
class MonitoringConfig:
    heartbeat_interval_seconds: int
    update_interval_seconds: int
    alert_thresholds: Dict[str, float]
    performance_window_days: int


class ConfigManager:
    """
    Manages all configuration for the trading orchestrator with validation,
    hot-reloading, and preset management capabilities.
    """
    
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.logger = logging.getLogger('ConfigManager')
        self.config_schema = self._load_schema()
        self.risk_presets = self._load_risk_presets()
        self._config_cache = None
        self._last_modified = None
        
    def _load_schema(self) -> Dict:
        """Load the configuration schema for validation"""
        return {
            "type": "object",
            "properties": {
                "risk_management": {
                    "type": "object",
                    "properties": {
                        "preset": {"type": "string"},
                        "max_portfolio_risk": {"type": "number", "minimum": 0, "maximum": 1},
                        "max_position_size": {"type": "number", "minimum": 0, "maximum": 1},
                        "max_daily_loss": {"type": "number", "minimum": 0},
                        "max_weekly_loss": {"type": "number", "minimum": 0},
                        "max_drawdown": {"type": "number", "minimum": 0, "maximum": 1},
                        "position_limit": {"type": "integer", "minimum": 1},
                        "correlation_limit": {"type": "number", "minimum": 0, "maximum": 1},
                        "leverage_limit": {"type": "number", "minimum": 1, "maximum": 10}
                    },
                    "required": ["preset"]
                },
                "execution": {
                    "type": "object",
                    "properties": {
                        "broker": {"type": "string"},
                        "account_id": {"type": "string"},
                        "slippage_tolerance": {"type": "number", "minimum": 0, "maximum": 0.1},
                        "timeout_seconds": {"type": "integer", "minimum": 1},
                        "retry_attempts": {"type": "integer", "minimum": 0, "maximum": 10},
                        "order_type_default": {"type": "string", "enum": ["market", "limit", "stop"]},
                        "close_positions_on_stop": {"type": "boolean"}
                    },
                    "required": ["broker", "account_id"]
                },
                "signal_processing": {
                    "type": "object",
                    "properties": {
                        "conflict_resolution": {"type": "string", "enum": ["priority", "average", "newest"]},
                        "signal_timeout_seconds": {"type": "integer", "minimum": 1},
                        "min_signal_strength": {"type": "number", "minimum": 0, "maximum": 1}
                    }
                },
                "monitoring": {
                    "type": "object",
                    "properties": {
                        "heartbeat_interval_seconds": {"type": "integer", "minimum": 1},
                        "update_interval_seconds": {"type": "integer", "minimum": 1},
                        "performance_window_days": {"type": "integer", "minimum": 1},
                        "alert_thresholds": {"type": "object"}
                    }
                },
                "strategies": {"type": "object"},
                "orchestration": {
                    "type": "object",
                    "properties": {
                        "loop_delay_seconds": {"type": "number", "minimum": 0.1}
                    }
                }
            },
            "required": ["risk_management", "execution", "signal_processing", "monitoring"]
        }
    
    def _load_risk_presets(self) -> Dict[str, RiskPreset]:
        """Load predefined risk management presets"""
        return {
            "conservative": RiskPreset(
                name="conservative",
                max_portfolio_risk=0.02,  # 2% max portfolio risk
                max_position_size=0.005,  # 0.5% max position size
                max_daily_loss=500.0,     # $500 max daily loss
                max_weekly_loss=2000.0,   # $2000 max weekly loss
                max_drawdown=0.05,        # 5% max drawdown
                position_limit=5,         # Max 5 positions
                correlation_limit=0.6     # Max 60% correlation between positions
            ),
            "moderate": RiskPreset(
                name="moderate",
                max_portfolio_risk=0.05,  # 5% max portfolio risk
                max_position_size=0.01,   # 1% max position size
                max_daily_loss=1000.0,    # $1000 max daily loss
                max_weekly_loss=4000.0,   # $4000 max weekly loss
                max_drawdown=0.10,        # 10% max drawdown
                position_limit=10,        # Max 10 positions
                correlation_limit=0.7     # Max 70% correlation between positions
            ),
            "aggressive": RiskPreset(
                name="aggressive",
                max_portfolio_risk=0.10,  # 10% max portfolio risk
                max_position_size=0.02,   # 2% max position size
                max_daily_loss=2000.0,    # $2000 max daily loss
                max_weekly_loss=8000.0,   # $8000 max weekly loss
                max_drawdown=0.20,        # 20% max drawdown
                position_limit=15,        # Max 15 positions
                correlation_limit=0.8     # Max 80% correlation between positions
            )
        }
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration with validation and hot-reload support"""
        try:
            # Check if config file exists
            if not self.config_path.exists():
                self.logger.info("Config file not found, creating default configuration")
                self._create_default_config()
            
            # Check for modifications
            current_modified = os.path.getmtime(self.config_path)
            if (self._config_cache is None or 
                self._last_modified is None or 
                current_modified > self._last_modified):
                
                # Load and validate config
                with open(self.config_path, 'r') as f:
                    config = json.load(f)
                
                # Apply risk preset if specified
                config = self._apply_risk_preset(config)
                
                # Validate against schema
                validate(instance=config, schema=self.config_schema)
                
                self._config_cache = config
                self._last_modified = current_modified
                
                self.logger.info("Configuration loaded and validated successfully")
            
            return self._config_cache.copy()
            
        except jsonschema.ValidationError as e:
            self.logger.error(f"Configuration validation error: {e.message}")
            raise ValueError(f"Invalid configuration: {e.message}")
        except Exception as e:
            self.logger.error(f"Failed to load configuration: {e}")
            raise
    
    def _apply_risk_preset(self, config: Dict) -> Dict:
        """Apply risk preset to configuration"""
        preset_name = config['risk_management'].get('preset')
        
        if preset_name and preset_name in self.risk_presets:
            preset = self.risk_presets[preset_name]
            
            # Apply preset values, but allow overrides
            risk_config = config['risk_management']
            
            # Set defaults from preset, but don't override explicit values
            preset_dict = asdict(preset)
            for key, value in preset_dict.items():
                if key != 'name' and key not in risk_config:
                    risk_config[key] = value
            
            self.logger.info(f"Applied risk preset: {preset_name}")
        
        return config
    
    def _create_default_config(self):
        """Create a default configuration file"""
        default_config = {
            "risk_management": {
                "preset": "moderate",
                "leverage_limit": 2.0
            },
            "execution": {
                "broker": "interactive_brokers",
                "account_id": "YOUR_ACCOUNT_ID",
                "slippage_tolerance": 0.001,
                "timeout_seconds": 30,
                "retry_attempts": 3,
                "order_type_default": "market",
                "close_positions_on_stop": True
            },
            "signal_processing": {
                "conflict_resolution": "priority",
                "signal_timeout_seconds": 300,
                "min_signal_strength": 0.6
            },
            "monitoring": {
                "heartbeat_interval_seconds": 30,
                "update_interval_seconds": 10,
                "performance_window_days": 30,
                "alert_thresholds": {
                    "daily_loss_pct": 0.02,
                    "drawdown_pct": 0.05,
                    "risk_utilization_pct": 0.8
                }
            },
            "orchestration": {
                "loop_delay_seconds": 1.0
            },
            "strategies": {
                "time_decay": {
                    "enabled": True,
                    "allocation_pct": 60,
                    "max_positions": 10,
                    "theta_threshold": -0.05,
                    "dte_min": 7,
                    "dte_max": 45
                },
                "momentum": {
                    "enabled": True,
                    "allocation_pct": 40,
                    "max_positions": 8,
                    "lookback_days": 20,
                    "momentum_threshold": 0.02
                }
            },
            "performance": {
                "benchmark_symbol": "SPY",
                "attribution_window_days": 7,
                "report_frequency": "daily"
            },
            "error_handling": {
                "auto_recovery": True,
                "max_recovery_attempts": 3,
                "escalation_thresholds": {
                    "error_rate_per_hour": 10,
                    "consecutive_failures": 5
                }
            },
            "logging": {
                "level": "INFO",
                "max_file_size_mb": 100,
                "backup_count": 5
            }
        }
        
        # Create config directory if it doesn't exist
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write default config
        with open(self.config_path, 'w') as f:
            json.dump(default_config, f, indent=2)
        
        self.logger.info(f"Created default configuration at {self.config_path}")
    
    def update_config(self, updates: Dict[str, Any]) -> bool:
        """Update configuration with validation"""
        try:
            current_config = self.load_config()
            
            # Apply updates recursively
            updated_config = self._deep_update(current_config, updates)
            
            # Validate updated config
            validate(instance=updated_config, schema=self.config_schema)
            
            # Write back to file
            with open(self.config_path, 'w') as f:
                json.dump(updated_config, f, indent=2)
            
            # Clear cache to force reload
            self._config_cache = None
            
            self.logger.info("Configuration updated successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update configuration: {e}")
            return False
    
    def _deep_update(self, base: Dict, updates: Dict) -> Dict:
        """Recursively update nested dictionary"""
        result = base.copy()
        
        for key, value in updates.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_update(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def get_risk_preset(self, preset_name: str) -> Optional[RiskPreset]:
        """Get a specific risk preset"""
        return self.risk_presets.get(preset_name)
    
    def list_risk_presets(self) -> List[str]:
        """List available risk presets"""
        return list(self.risk_presets.keys())
    
    def validate_config(self, config: Dict) -> Tuple[bool, Optional[str]]:
        """Validate a configuration dictionary"""
        try:
            validate(instance=config, schema=self.config_schema)
            return True, None
        except jsonschema.ValidationError as e:
            return False, e.message
        except Exception as e:
            return False, str(e)
    
    def backup_config(self) -> str:
        """Create a timestamped backup of current configuration"""
        if not self.config_path.exists():
            raise FileNotFoundError("Configuration file does not exist")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.config_path.parent / f"{self.config_path.stem}_backup_{timestamp}.json"
        
        # Copy current config to backup
        import shutil
        shutil.copy2(self.config_path, backup_path)
        
        self.logger.info(f"Configuration backed up to {backup_path}")
        return str(backup_path)
    
    def restore_config(self, backup_path: str) -> bool:
        """Restore configuration from backup"""
        try:
            backup_path = Path(backup_path)
            
            if not backup_path.exists():
                raise FileNotFoundError(f"Backup file not found: {backup_path}")
            
            # Validate backup config before restoring
            with open(backup_path, 'r') as f:
                backup_config = json.load(f)
            
            is_valid, error = self.validate_config(backup_config)
            if not is_valid:
                raise ValueError(f"Backup configuration is invalid: {error}")
            
            # Restore the backup
            import shutil
            shutil.copy2(backup_path, self.config_path)
            
            # Clear cache
            self._config_cache = None
            
            self.logger.info(f"Configuration restored from {backup_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to restore configuration: {e}")
            return False
    
    def export_config(self, output_path: str, include_sensitive: bool = False) -> bool:
        """Export configuration to a file, optionally excluding sensitive data"""
        try:
            config = self.load_config()
            
            if not include_sensitive:
                # Remove sensitive information
                config = self._sanitize_config(config)
            
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w') as f:
                json.dump(config, f, indent=2)
            
            self.logger.info(f"Configuration exported to {output_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to export configuration: {e}")
            return False
    
    def _sanitize_config(self, config: Dict) -> Dict:
        """Remove sensitive information from configuration"""
        sanitized = config.copy()
        
        # List of sensitive keys to remove or mask
        sensitive_keys = ['account_id', 'api_key', 'secret', 'password', 'token']
        
        def sanitize_recursive(obj, path=""):
            if isinstance(obj, dict):
                for key, value in list(obj.items()):
                    if any(sensitive in key.lower() for sensitive in sensitive_keys):
                        obj[key] = "***REDACTED***"
                    else:
                        sanitize_recursive(value, f"{path}.{key}" if path else key)
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    sanitize_recursive(item, f"{path}[{i}]")
        
        sanitize_recursive(sanitized)
        return sanitized
    
    def get_strategy_config(self, strategy_name: str) -> Dict[str, Any]:
        """Get configuration for a specific strategy"""
        config = self.load_config()
        return config.get('strategies', {}).get(strategy_name, {})
    
    def update_strategy_config(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Update configuration for a specific strategy"""
        return self.update_config({
            'strategies': {
                strategy_name: strategy_config
            }
        })
    
    def reload_config(self):
        """Force reload configuration from disk"""
        self._config_cache = None
        self._last_modified = None
        return self.load_config()