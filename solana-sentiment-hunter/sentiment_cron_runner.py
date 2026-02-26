#!/usr/bin/env python3
"""
Cron Runner for Solana Sentiment Hunter
Runs scans on schedule and delivers alerts via OpenClaw messaging
"""

import sys
import json
from solana_sentiment_hunter import SolanaTokenScanner, SentimentNotifier

def run_scheduled_scan():
    """
    Called by OpenClaw cron job.
    Outputs JSON to be captured and delivered via message tool.
    """
    scanner = SolanaTokenScanner()
    notifier = SentimentNotifier()
    
    try:
        result = scanner.run_scan()
        
        # Format for display
        output = {
            'status': 'success',
            'message': notifier.format_alert_message(result),
            'data': result,
            'monetization': {
                'option_1': 'Premium alert subscription ($50-150/month)',
                'option_2': 'API access for traders ($100-300/month)',
                'option_3': 'Copy trading bot integration',
                'option_4': 'Sell signals to trading groups'
            }
        }
        
        return output
        
    except Exception as e:
        return {
            'status': 'error',
            'message': f'Scan failed: {str(e)}'
        }


if __name__ == '__main__':
    result = run_scheduled_scan()
    print(json.dumps(result, indent=2))
