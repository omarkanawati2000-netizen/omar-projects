#!/usr/bin/env python3
"""
Master Trading Orchestrator - One-Click Deployment System
Production-ready deployment with comprehensive setup and validation
"""

import os
import sys
import subprocess
import json
import shutil
import platform
from pathlib import Path
from typing import Dict, List, Optional, Any
import argparse


class TradingOrchestratorDeployer:
    """
    One-click deployment system for the Master Trading Orchestrator.
    Handles environment setup, configuration, and system validation.
    """
    
    def __init__(self):
        self.project_root = Path(__file__).parent
        self.system_info = self._get_system_info()
        self.requirements_satisfied = False
        
    def _get_system_info(self) -> Dict[str, str]:
        """Get system information"""
        return {
            'platform': platform.system(),
            'architecture': platform.architecture()[0],
            'python_version': platform.python_version(),
            'machine': platform.machine()
        }
    
    def deploy(self, environment: str = "development", 
              config_preset: str = "moderate",
              install_deps: bool = True,
              setup_venv: bool = True) -> bool:
        """
        Main deployment function
        
        Args:
            environment: deployment environment (development/production)
            config_preset: risk preset (conservative/moderate/aggressive)
            install_deps: whether to install dependencies
            setup_venv: whether to set up virtual environment
            
        Returns:
            bool: True if deployment successful
        """
        try:
            print("🚀 Master Trading Orchestrator - Deployment System")
            print("=" * 60)
            
            # System checks
            print("📋 Running system checks...")
            if not self._system_checks():
                print("❌ System checks failed")
                return False
            
            # Setup virtual environment
            if setup_venv:
                print("🐍 Setting up Python virtual environment...")
                if not self._setup_virtual_environment():
                    print("❌ Virtual environment setup failed")
                    return False
            
            # Install dependencies
            if install_deps:
                print("📦 Installing dependencies...")
                if not self._install_dependencies():
                    print("❌ Dependency installation failed")
                    return False
            
            # Create directory structure
            print("📁 Creating directory structure...")
            self._create_directories()
            
            # Setup configuration
            print("⚙️  Setting up configuration...")
            self._setup_configuration(config_preset, environment)
            
            # Initialize database
            print("💾 Initializing database...")
            self._initialize_database()
            
            # Setup logging
            print("📝 Setting up logging...")
            self._setup_logging()
            
            # Create startup scripts
            print("🔧 Creating startup scripts...")
            self._create_startup_scripts(environment)
            
            # Validate deployment
            print("✅ Validating deployment...")
            if not self._validate_deployment():
                print("❌ Deployment validation failed")
                return False
            
            # Display success message
            self._display_success_message(environment)
            
            return True
            
        except Exception as e:
            print(f"❌ Deployment failed: {e}")
            return False
    
    def _system_checks(self) -> bool:
        """Run comprehensive system checks"""
        try:
            checks = {
                "Python 3.8+": self._check_python_version(),
                "Disk space (>1GB)": self._check_disk_space(),
                "Memory (>2GB)": self._check_memory(),
                "Network connectivity": self._check_network(),
                "Required ports available": self._check_ports()
            }
            
            all_passed = True
            for check_name, result in checks.items():
                status = "✅" if result else "❌"
                print(f"  {status} {check_name}")
                if not result:
                    all_passed = False
            
            return all_passed
            
        except Exception as e:
            print(f"Error during system checks: {e}")
            return False
    
    def _check_python_version(self) -> bool:
        """Check if Python version is 3.8 or higher"""
        version = sys.version_info
        return version.major >= 3 and version.minor >= 8
    
    def _check_disk_space(self) -> bool:
        """Check available disk space"""
        try:
            statvfs = os.statvfs('.')
            free_space_gb = (statvfs.f_frsize * statvfs.f_bavail) / (1024**3)
            return free_space_gb > 1.0
        except:
            return True  # Skip check on Windows
    
    def _check_memory(self) -> bool:
        """Check available memory"""
        try:
            import psutil
            memory = psutil.virtual_memory()
            return memory.total > 2 * 1024**3  # 2GB
        except ImportError:
            return True  # Skip if psutil not available
    
    def _check_network(self) -> bool:
        """Check network connectivity"""
        try:
            import urllib.request
            urllib.request.urlopen('https://www.google.com', timeout=5)
            return True
        except:
            return False
    
    def _check_ports(self) -> bool:
        """Check if required ports are available"""
        try:
            import socket
            
            # Check default web dashboard port
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('localhost', 8080))
            sock.close()
            
            # Port should be free (connection should fail)
            return result != 0
            
        except:
            return True
    
    def _setup_virtual_environment(self) -> bool:
        """Setup Python virtual environment"""
        try:
            venv_path = self.project_root / "venv"
            
            if venv_path.exists():
                print("  Virtual environment already exists")
                return True
            
            # Create virtual environment
            result = subprocess.run([
                sys.executable, '-m', 'venv', str(venv_path)
            ], capture_output=True, text=True)
            
            if result.returncode != 0:
                print(f"  Error creating virtual environment: {result.stderr}")
                return False
            
            print("  ✅ Virtual environment created successfully")
            return True
            
        except Exception as e:
            print(f"  Error setting up virtual environment: {e}")
            return False
    
    def _install_dependencies(self) -> bool:
        """Install Python dependencies"""
        try:
            requirements_file = self.project_root / "requirements.txt"
            
            if not requirements_file.exists():
                print("  ⚠️  requirements.txt not found, skipping dependency installation")
                return True
            
            # Determine pip command
            venv_path = self.project_root / "venv"
            if venv_path.exists():
                if self.system_info['platform'] == 'Windows':
                    pip_cmd = str(venv_path / "Scripts" / "pip.exe")
                else:
                    pip_cmd = str(venv_path / "bin" / "pip")
            else:
                pip_cmd = "pip"
            
            # Install dependencies
            result = subprocess.run([
                pip_cmd, 'install', '-r', str(requirements_file)
            ], capture_output=True, text=True)
            
            if result.returncode != 0:
                print(f"  Error installing dependencies: {result.stderr}")
                # Try with basic dependencies only
                print("  Trying with basic dependencies only...")
                return self._install_basic_dependencies(pip_cmd)
            
            print("  ✅ Dependencies installed successfully")
            return True
            
        except Exception as e:
            print(f"  Error installing dependencies: {e}")
            return False
    
    def _install_basic_dependencies(self, pip_cmd: str) -> bool:
        """Install only basic required dependencies"""
        basic_deps = [
            'numpy', 'pandas', 'asyncio', 'aiofiles',
            'fastapi', 'uvicorn', 'jinja2', 'psutil'
        ]
        
        try:
            for dep in basic_deps:
                result = subprocess.run([
                    pip_cmd, 'install', dep
                ], capture_output=True, text=True)
                
                if result.returncode == 0:
                    print(f"    ✅ {dep}")
                else:
                    print(f"    ⚠️  {dep} (skipped)")
            
            return True
            
        except Exception as e:
            print(f"  Error installing basic dependencies: {e}")
            return False
    
    def _create_directories(self):
        """Create required directory structure"""
        directories = [
            'logs',
            'data',
            'data/reports',
            'config/backups',
            'web_dashboard/templates',
            'web_dashboard/static',
            'web_dashboard/static/css',
            'web_dashboard/static/js',
            'tests'
        ]
        
        for directory in directories:
            dir_path = self.project_root / directory
            dir_path.mkdir(parents=True, exist_ok=True)
            print(f"  ✅ Created: {directory}")
    
    def _setup_configuration(self, config_preset: str, environment: str):
        """Setup configuration files"""
        try:
            config_path = self.project_root / "config" / "orchestrator_config.json"
            
            # Load default config if it exists
            if config_path.exists():
                with open(config_path, 'r') as f:
                    config = json.load(f)
            else:
                config = self._get_default_config()
            
            # Apply preset modifications
            config = self._apply_config_preset(config, config_preset)
            
            # Apply environment modifications
            config = self._apply_environment_config(config, environment)
            
            # Save configuration
            with open(config_path, 'w') as f:
                json.dump(config, f, indent=2)
            
            print(f"  ✅ Configuration set to {config_preset} preset for {environment} environment")
            
        except Exception as e:
            print(f"  Error setting up configuration: {e}")
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration"""
        return {
            "risk_management": {
                "preset": "moderate",
                "max_portfolio_risk": 0.05,
                "max_position_size": 0.01,
                "max_daily_loss": 1000.0,
                "max_weekly_loss": 4000.0
            },
            "execution": {
                "broker": "paper",
                "account_id": "DEMO_ACCOUNT",
                "slippage_tolerance": 0.001
            },
            "web_dashboard": {
                "enabled": True,
                "host": "localhost",
                "port": 8080
            }
        }
    
    def _apply_config_preset(self, config: Dict[str, Any], preset: str) -> Dict[str, Any]:
        """Apply configuration preset"""
        presets = {
            "conservative": {
                "risk_management": {
                    "preset": "conservative",
                    "max_portfolio_risk": 0.02,
                    "max_position_size": 0.005,
                    "max_daily_loss": 500.0,
                    "max_weekly_loss": 2000.0
                }
            },
            "moderate": {
                "risk_management": {
                    "preset": "moderate",
                    "max_portfolio_risk": 0.05,
                    "max_position_size": 0.01,
                    "max_daily_loss": 1000.0,
                    "max_weekly_loss": 4000.0
                }
            },
            "aggressive": {
                "risk_management": {
                    "preset": "aggressive",
                    "max_portfolio_risk": 0.10,
                    "max_position_size": 0.02,
                    "max_daily_loss": 2000.0,
                    "max_weekly_loss": 8000.0
                }
            }
        }
        
        if preset in presets:
            self._deep_update(config, presets[preset])
        
        return config
    
    def _apply_environment_config(self, config: Dict[str, Any], environment: str) -> Dict[str, Any]:
        """Apply environment-specific configuration"""
        if environment == "production":
            config["logging"] = {"level": "WARNING"}
            config["web_dashboard"]["host"] = "0.0.0.0"
            config["web_dashboard"]["auth_enabled"] = True
        elif environment == "development":
            config["logging"] = {"level": "DEBUG"}
            config["web_dashboard"]["host"] = "localhost"
            config["web_dashboard"]["auth_enabled"] = False
        
        return config
    
    def _deep_update(self, base_dict: Dict, update_dict: Dict) -> Dict:
        """Deep update dictionary"""
        for key, value in update_dict.items():
            if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value
        return base_dict
    
    def _initialize_database(self):
        """Initialize SQLite database"""
        try:
            db_path = self.project_root / "data" / "performance.db"
            db_path.parent.mkdir(exist_ok=True)
            
            # Create empty database file
            db_path.touch()
            
            print("  ✅ Database initialized")
            
        except Exception as e:
            print(f"  Error initializing database: {e}")
    
    def _setup_logging(self):
        """Setup logging configuration"""
        try:
            log_config = {
                "version": 1,
                "formatters": {
                    "default": {
                        "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
                    }
                },
                "handlers": {
                    "file": {
                        "class": "logging.FileHandler",
                        "filename": "logs/trading_system.log",
                        "formatter": "default"
                    },
                    "console": {
                        "class": "logging.StreamHandler",
                        "formatter": "default"
                    }
                },
                "root": {
                    "level": "INFO",
                    "handlers": ["file", "console"]
                }
            }
            
            config_path = self.project_root / "config" / "logging.json"
            with open(config_path, 'w') as f:
                json.dump(log_config, f, indent=2)
            
            print("  ✅ Logging configuration created")
            
        except Exception as e:
            print(f"  Error setting up logging: {e}")
    
    def _create_startup_scripts(self, environment: str):
        """Create startup scripts for different platforms"""
        try:
            scripts_dir = self.project_root / "scripts"
            scripts_dir.mkdir(exist_ok=True)
            
            # Create start script
            if self.system_info['platform'] == 'Windows':
                self._create_windows_scripts(scripts_dir, environment)
            else:
                self._create_unix_scripts(scripts_dir, environment)
            
            print("  ✅ Startup scripts created")
            
        except Exception as e:
            print(f"  Error creating startup scripts: {e}")
    
    def _create_windows_scripts(self, scripts_dir: Path, environment: str):
        """Create Windows batch scripts"""
        # Start script
        start_script = scripts_dir / "start.bat"
        with open(start_script, 'w') as f:
            f.write(f"""@echo off
echo Starting Master Trading Orchestrator ({environment})...

cd /d "{self.project_root}"

if exist venv\\Scripts\\activate.bat (
    call venv\\Scripts\\activate.bat
    echo Virtual environment activated
)

python main.py
pause
""")
        
        # Stop script
        stop_script = scripts_dir / "stop.bat"
        with open(stop_script, 'w') as f:
            f.write("""@echo off
echo Stopping Master Trading Orchestrator...

tasklist /FI "IMAGENAME eq python.exe" /FO TABLE | findstr main.py >nul
if %ERRORLEVEL% equ 0 (
    taskkill /F /IM python.exe /FI "WINDOWTITLE eq Master Trading Orchestrator*"
    echo Trading system stopped
) else (
    echo No running trading system found
)
pause
""")
    
    def _create_unix_scripts(self, scripts_dir: Path, environment: str):
        """Create Unix shell scripts"""
        # Start script
        start_script = scripts_dir / "start.sh"
        with open(start_script, 'w') as f:
            f.write(f"""#!/bin/bash
echo "Starting Master Trading Orchestrator ({environment})..."

cd "{self.project_root}"

if [ -d "venv" ]; then
    source venv/bin/activate
    echo "Virtual environment activated"
fi

python main.py
""")
        
        # Make executable
        os.chmod(start_script, 0o755)
        
        # Stop script
        stop_script = scripts_dir / "stop.sh"
        with open(stop_script, 'w') as f:
            f.write("""#!/bin/bash
echo "Stopping Master Trading Orchestrator..."

pkill -f "python.*main.py" && echo "Trading system stopped" || echo "No running trading system found"
""")
        
        # Make executable
        os.chmod(stop_script, 0o755)
    
    def _validate_deployment(self) -> bool:
        """Validate the deployment"""
        try:
            validations = {
                "Configuration file": (self.project_root / "config" / "orchestrator_config.json").exists(),
                "Main script": (self.project_root / "main.py").exists(),
                "Source directory": (self.project_root / "src").exists(),
                "Logs directory": (self.project_root / "logs").exists(),
                "Data directory": (self.project_root / "data").exists(),
                "Startup scripts": (self.project_root / "scripts").exists()
            }
            
            all_valid = True
            for validation_name, result in validations.items():
                status = "✅" if result else "❌"
                print(f"  {status} {validation_name}")
                if not result:
                    all_valid = False
            
            return all_valid
            
        except Exception as e:
            print(f"Error during deployment validation: {e}")
            return False
    
    def _display_success_message(self, environment: str):
        """Display deployment success message"""
        print("\n" + "=" * 60)
        print("🎉 DEPLOYMENT SUCCESSFUL!")
        print("=" * 60)
        print(f"Environment: {environment.upper()}")
        print(f"Platform: {self.system_info['platform']} ({self.system_info['architecture']})")
        print(f"Python: {self.system_info['python_version']}")
        print("\n📋 NEXT STEPS:")
        print("1. Review configuration in config/orchestrator_config.json")
        print("2. Start the system:")
        
        if self.system_info['platform'] == 'Windows':
            print("   • Double-click scripts/start.bat")
            print("   • Or run: python main.py")
        else:
            print("   • Run: ./scripts/start.sh")
            print("   • Or run: python main.py")
        
        print("3. Access web dashboard at: http://localhost:8080")
        print("4. Monitor logs in: logs/trading_system.log")
        print("\n⚠️  IMPORTANT:")
        print("• This is a demo system with simulated trading")
        print("• Configure real broker credentials before live trading")
        print("• Test thoroughly in paper trading mode first")
        print("• Review risk management settings")
        print("=" * 60)


def main():
    """Main deployment script"""
    parser = argparse.ArgumentParser(description="Deploy Master Trading Orchestrator")
    parser.add_argument(
        "--environment", 
        choices=["development", "production"], 
        default="development",
        help="Deployment environment"
    )
    parser.add_argument(
        "--config-preset", 
        choices=["conservative", "moderate", "aggressive"], 
        default="moderate",
        help="Risk management preset"
    )
    parser.add_argument(
        "--no-deps", 
        action="store_true", 
        help="Skip dependency installation"
    )
    parser.add_argument(
        "--no-venv", 
        action="store_true", 
        help="Skip virtual environment setup"
    )
    
    args = parser.parse_args()
    
    deployer = TradingOrchestratorDeployer()
    
    success = deployer.deploy(
        environment=args.environment,
        config_preset=args.config_preset,
        install_deps=not args.no_deps,
        setup_venv=not args.no_venv
    )
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()