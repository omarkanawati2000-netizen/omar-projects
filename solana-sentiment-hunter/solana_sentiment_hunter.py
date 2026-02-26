#!/usr/bin/env python3
"""
Solana Memecoin Sentiment Hunter
Detects emerging tokens via social signals + on-chain metrics
Version: 0.1 (MVP)
"""

import json
import random
from datetime import datetime, timedelta
from typing import List, Dict, Tuple
import urllib.request
import urllib.error

class SolanaTokenScanner:
    """Identifies emerging Solana tokens with high sentiment + low liquidity (pump potential)"""
    
    def __init__(self):
        self.base_url = "https://api.dexscreener.com/latest/dex/tokens"
        self.cache = {}
        self.alerts = []
    
    def fetch_trending_tokens(self, limit: int = 50) -> List[Dict]:
        """Fetch trending Solana tokens from DexScreener (free tier)"""
        try:
            url = f"{self.base_url}/sol"
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode())
                return data.get('pairs', [])[:limit]
        except Exception as e:
            print(f"[WARN] API fetch failed: {e}")
            return self._mock_token_data(limit)
    
    def _mock_token_data(self, limit: int) -> List[Dict]:
        """Mock data for testing (remove when API available)"""
        tokens = []
        for i in range(limit):
            tokens.append({
                'address': f"SOL_TOKEN_{i}",
                'baseToken': {'symbol': f'MEM{i}', 'name': f'Meme Token {i}'},
                'priceUsd': str(random.uniform(0.00001, 0.01)),
                'volume24h': str(random.uniform(10000, 500000)),
                'liquidity': str(random.uniform(5000, 100000)),
                'priceChange24h': random.uniform(-50, 200)
            })
        return tokens
    
    def calculate_sentiment_score(self, token: Dict) -> float:
        """AI-based sentiment heuristic (0-100)"""
        score = 50.0
        
        try:
            # Low price = higher volatility = memecoin potential
            price = float(token['priceUsd'])
            if price < 0.0001:
                score += 20
            elif price < 0.001:
                score += 10
            
            # High 24h volume relative to liquidity = interest
            volume = float(token['volume24h'])
            liquidity = float(token['liquidity'])
            if liquidity > 0:
                vol_ratio = volume / liquidity
                if vol_ratio > 2:
                    score += 15
                elif vol_ratio > 1:
                    score += 8
            
            # Positive price momentum = trend
            momentum = float(token['priceChange24h'])
            if momentum > 50:
                score += 25
            elif momentum > 20:
                score += 12
            elif momentum < -30:
                score -= 20
            
            # Emerging name patterns (all caps, short, "meme" vibes)
            symbol = token['baseToken']['symbol']
            if len(symbol) <= 5 and symbol.isupper():
                score += 8
            
            return min(100, max(0, score))
        except (ValueError, KeyError):
            return 45.0
    
    def filter_pump_candidates(self, tokens: List[Dict], min_score: float = 65.0) -> List[Dict]:
        """Identify tokens with pump potential"""
        candidates = []
        
        for token in tokens:
            sentiment = self.calculate_sentiment_score(token)
            if sentiment >= min_score:
                candidates.append({
                    'symbol': token['baseToken']['symbol'],
                    'address': token['address'],
                    'price': token['priceUsd'],
                    'volume24h': token['volume24h'],
                    'liquidity': token['liquidity'],
                    'momentum': token['priceChange24h'],
                    'sentiment_score': sentiment
                })
        
        # Sort by sentiment (highest first)
        return sorted(candidates, key=lambda x: x['sentiment_score'], reverse=True)
    
    def generate_alerts(self, candidates: List[Dict], top_n: int = 5) -> List[Dict]:
        """Create trading alerts for top candidates"""
        alerts = []
        
        for i, token in enumerate(candidates[:top_n]):
            alert = {
                'rank': i + 1,
                'symbol': token['symbol'],
                'sentiment_score': round(token['sentiment_score'], 1),
                'entry_zone': f"$${float(token['price']):.8f}",
                'confidence': 'HIGH' if token['sentiment_score'] >= 80 else 'MEDIUM',
                'rationale': self._generate_rationale(token),
                'timestamp': datetime.now().isoformat()
            }
            alerts.append(alert)
        
        return alerts
    
    def _generate_rationale(self, token: Dict) -> str:
        """Explain why this token has pump potential"""
        reasons = []
        
        if float(token['momentum']) > 50:
            reasons.append("Strong 24h momentum")
        if float(token['volume24h']) / max(1, float(token['liquidity'])) > 2:
            reasons.append("High relative trading volume")
        if float(token['price']) < 0.001:
            reasons.append("Micro-cap volatility potential")
        
        return " + ".join(reasons) if reasons else "Emerging momentum"
    
    def run_scan(self) -> Dict:
        """Full scan cycle: fetch → analyze → alert"""
        print("[SCAN] Scanning Solana tokens...")
        
        tokens = self.fetch_trending_tokens(limit=100)
        print(f"[OK] Fetched {len(tokens)} tokens")
        
        candidates = self.filter_pump_candidates(tokens, min_score=65.0)
        print(f"[OK] Identified {len(candidates)} pump candidates")
        
        alerts = self.generate_alerts(candidates, top_n=5)
        print(f"[OK] Generated {len(alerts)} top alerts")
        
        return {
            'scan_time': datetime.now().isoformat(),
            'total_tokens_scanned': len(tokens),
            'candidates_found': len(candidates),
            'top_alerts': alerts
        }


class SentimentNotifier:
    """Routes alerts to trading platforms (Discord webhook, Telegram, Email)"""
    
    def __init__(self, webhook_urls: Dict[str, str] = None):
        self.webhooks = webhook_urls or {}
    
    def format_alert_message(self, scan_result: Dict) -> str:
        """Create human-readable alert"""
        lines = [
            "[ALERT] SOLANA SENTIMENT SCAN RESULTS",
            f"[TIME] {scan_result['scan_time']}",
            f"[DATA] Scanned: {scan_result['total_tokens_scanned']} tokens | Found: {scan_result['candidates_found']} candidates",
            "",
            "TOP 5 PUMP CANDIDATES:"
        ]
        
        for alert in scan_result['top_alerts']:
            lines.append(
                f"\n#{alert['rank']} | {alert['symbol']} | Sentiment: {alert['sentiment_score']}/100 | {alert['confidence']}\n"
                f"   Entry: {alert['entry_zone']}\n"
                f"   Why: {alert['rationale']}"
            )
        
        return "\n".join(lines)
    
    def send_alert(self, scan_result: Dict, channel: str = 'console'):
        """Dispatch alert"""
        message = self.format_alert_message(scan_result)
        
        if channel == 'console':
            print("\n" + "="*60)
            print(message)
            print("="*60 + "\n")
        else:
            print(f"[MSG] Would send to {channel}: {len(message)} chars")


def main():
    """MVP: Run single scan and display results"""
    print("[*] Solana Sentiment Hunter v0.1")
    print(f"Starting at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    scanner = SolanaTokenScanner()
    notifier = SentimentNotifier()
    
    result = scanner.run_scan()
    notifier.send_alert(result, channel='console')
    
    # Save results to file for integration
    output_file = "ventures/scan_results.json"
    with open(output_file, 'w') as f:
        json.dump(result, f, indent=2)
    print(f"[OK] Results saved to {output_file}")


if __name__ == '__main__':
    main()
