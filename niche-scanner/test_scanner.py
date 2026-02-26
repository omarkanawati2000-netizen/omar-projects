#!/usr/bin/env python3
"""
Quick test of the Niche Scanner functionality
Tests the core analysis without external scraping
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from scanner import NicheScanner, ProductNiche

def test_scanner():
    """Test the scanner with sample data"""
    print("Testing Niche Scanner...")
    
    scanner = NicheScanner()
    
    # Test with sample products
    test_products = [
        ("LED Strip Lights", "Test"),
        ("Wireless Phone Charger", "Test"),
        ("Custom Pet Portrait", "Test"),
        ("Fidget Stress Toy", "Test"),
        ("Magnetic Car Mount", "Test")
    ]
    
    print(f"Analyzing {len(test_products)} test products...\n")
    
    for product, source in test_products:
        niche = scanner.analyze_niche(product, source)
        if niche:
            scanner.niches.append(niche)
            try:
                print(f"✓ {product}: Score {niche.composite_score}, {niche.platform_recommendation}")
            except UnicodeEncodeError:
                print(f"+ {product}: Score {niche.composite_score}, {niche.platform_recommendation}")
    
    # Sort and generate report
    scanner.niches.sort(key=lambda x: x.composite_score, reverse=True)
    scanner.generate_report()
    
    try:
        print(f"\n✅ Test complete! Generated report with {len(scanner.niches)} niches.")
    except UnicodeEncodeError:
        print(f"\nTest complete! Generated report with {len(scanner.niches)} niches.")
    print("Check results/ directory for the test report.")

if __name__ == "__main__":
    test_scanner()