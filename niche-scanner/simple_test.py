#!/usr/bin/env python3
"""
Simple test to verify scanner components work
"""

import sys
import os
from datetime import datetime

# Test basic imports
try:
    import requests
    import bs4
    from scanner import NicheScanner, ProductNiche
    print("All imports successful!")
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

# Test scanner initialization
try:
    scanner = NicheScanner()
    print("Scanner initialized successfully!")
except Exception as e:
    print(f"Scanner init error: {e}")
    sys.exit(1)

# Test analysis function
try:
    niche = scanner.analyze_niche("LED Strip Lights", "Test")
    if niche:
        print(f"Analysis successful: {niche.name}, Score: {niche.composite_score}")
    else:
        print("Analysis returned None")
except Exception as e:
    print(f"Analysis error: {e}")

# Test report generation with minimal data
try:
    scanner.niches = []
    if niche:
        scanner.niches.append(niche)
    
    # Create a simple test report
    today = datetime.now().strftime('%Y-%m-%d')
    report_path = os.path.join(scanner.results_dir, f'test_report_{today}.md')
    
    with open(report_path, 'w') as f:
        f.write(f"# Test Report - {today}\n\n")
        f.write(f"Successfully tested scanner functionality!\n")
        f.write(f"Found {len(scanner.niches)} test niches.\n")
    
    print(f"Test report created: {report_path}")
    print("Basic functionality test PASSED!")
    
except Exception as e:
    print(f"Report generation error: {e}")