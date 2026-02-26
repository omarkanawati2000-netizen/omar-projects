#!/usr/bin/env python3
"""
Demo Niche Scanner with Sample Data
Shows full functionality without relying on external scraping
"""

import sys
import os
from datetime import datetime
sys.path.append(os.path.dirname(__file__))

from scanner import NicheScanner, ProductNiche

def demo_scanner():
    """Run the scanner with realistic sample data"""
    print("Demo Niche Product Research Scanner")
    print("Analyzing realistic sample niches...\n")
    
    scanner = NicheScanner()
    
    # Realistic sample products from various categories
    sample_products = [
        ("LED Strip Lights", "Amazon M&S"),
        ("Wireless Phone Charger", "TikTok Trends"), 
        ("Custom Pet Portrait", "Etsy Trending"),
        ("Fidget Stress Toy", "Amazon M&S"),
        ("Magnetic Car Mount", "Reddit"),
        ("Essential Oil Diffuser", "Amazon M&S"),
        ("Resistance Bands Set", "Amazon M&S"),
        ("Coffee Subscription Box", "Reddit"),
        ("Personalized Jewelry", "Etsy Trending"),
        ("Blue Light Glasses", "TikTok Trends"),
        ("Yoga Mat", "Amazon M&S"),
        ("Portable Projector", "Amazon M&S"),
        ("Custom T-Shirt Design", "Etsy Trending"),
        ("Phone Camera Lens", "TikTok Trends"),
        ("Digital Art Prints", "Etsy Trending"),
        ("Smart Plant Sensor", "Reddit"),
        ("Memory Foam Pillow", "Amazon M&S"),
        ("Portable Bluetooth Speaker", "Amazon M&S"),
        ("Meal Prep Containers", "Amazon M&S"),
        ("Custom Phone Cases", "Etsy Trending")
    ]
    
    print(f"Analyzing {len(sample_products)} sample products...")
    
    # Analyze each product
    for product, source in sample_products:
        try:
            niche = scanner.analyze_niche(product, source)
            if niche:
                scanner.niches.append(niche)
                print(f"+ {product}: Score {niche.composite_score:.1f}, {niche.platform_recommendation}")
        except Exception as e:
            print(f"Error analyzing {product}: {e}")
    
    print(f"\nCompleted analysis of {len(scanner.niches)} niches")
    
    # Sort and generate report
    scanner.niches.sort(key=lambda x: x.composite_score, reverse=True)
    scanner.generate_report()
    
    # Show top results
    print(f"\nTOP 5 OPPORTUNITIES:")
    for i, niche in enumerate(scanner.niches[:5], 1):
        print(f"{i}. {niche.name} (Score: {niche.composite_score:.1f}, {niche.platform_recommendation})")
    
    try:
        print(f"\nDemo complete! Generated report with {len(scanner.niches)} niches.")
    except UnicodeEncodeError:
        print(f"\nDemo complete! Generated report with {len(scanner.niches)} niches.")
    
    print("Check results/ directory for the full report.")

if __name__ == "__main__":
    demo_scanner()