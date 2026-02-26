#!/usr/bin/env python3
"""
GAP SCANNER - Find Underserved Ecommerce Niches
Focus: Products that DON'T EXIST YET or have very few sellers
Strategy: Rising demand + Low competition = GOLD
"""

import requests
from bs4 import BeautifulSoup
import re
import json
import time
import random
from datetime import datetime, timedelta
from urllib.parse import quote_plus, urljoin, urlparse, parse_qs
import os
import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from collections import defaultdict

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class GapOpportunity:
    """Represents a market gap opportunity"""
    product_idea: str
    category: str
    sources: List[str] = field(default_factory=list)
    
    # Scoring factors
    competition_score: float = 0.0  # 0-10 (10 = lowest competition)
    demand_score: float = 0.0       # 0-10 (10 = highest demand)
    solo_friendly_score: float = 0.0  # 0-10 (10 = easiest for solo)
    margin_score: float = 0.0       # 0-10 (10 = highest margins)
    viral_score: float = 0.0        # 0-10 (10 = most viral potential)
    
    # Details
    gap_reason: str = ""
    recommended_platform: str = ""
    business_model: str = ""
    how_to_start: str = ""
    estimated_margin: str = ""
    startup_cost: str = ""
    specific_products: List[str] = field(default_factory=list)
    
    # Final score
    composite_score: float = 0.0
    
    def calculate_composite_score(self):
        """Calculate weighted final score"""
        self.composite_score = (
            self.competition_score * 0.30 +
            self.demand_score * 0.25 +
            self.solo_friendly_score * 0.20 +
            self.margin_score * 0.15 +
            self.viral_score * 0.10
        )
        return self.composite_score


class GapScanner:
    """Finds underserved market opportunities"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        self.opportunities = []
        self.results_dir = os.path.join(os.path.dirname(__file__), 'results')
        os.makedirs(self.results_dir, exist_ok=True)
    
    def safe_request(self, url: str, max_retries: int = 3, headers: dict = None) -> Optional[requests.Response]:
        """Make safe HTTP request with retries"""
        for attempt in range(max_retries):
            try:
                time.sleep(random.uniform(1, 3))
                req_headers = self.session.headers.copy()
                if headers:
                    req_headers.update(headers)
                
                response = self.session.get(url, headers=req_headers, timeout=15)
                response.raise_for_status()
                return response
            except Exception as e:
                logger.warning(f"Request failed (attempt {attempt + 1}/{max_retries}): {url[:60]} - {e}")
                if attempt == max_retries - 1:
                    return None
                time.sleep(random.uniform(3, 6))
        return None
    
    # ========== GOOGLE TRENDS - RISING QUERIES ==========
    
    def scan_google_trends_rising(self) -> List[Dict]:
        """Find breakout/rising search terms on Google Trends"""
        logger.info("Scanning Google Trends for rising queries...")
        rising_terms = []
        
        # Focus on ecommerce-relevant categories
        categories = [
            ('shopping', 'Shopping'),
            ('home', 'Home & Garden'),
            ('beauty', 'Beauty'),
            ('health', 'Health'),
            ('hobbies', 'Hobbies & Leisure')
        ]
        
        # Alternative: scrape "trending searches" pages
        trending_urls = [
            'https://trends.google.com/trends/trendingsearches/daily',
            'https://trends.google.com/trends/hottrends/visualize'
        ]
        
        # Try to get trending from Google Trends Explore (rising related queries)
        # Note: Google Trends API is unofficial/restricted, we'll scrape what we can
        
        search_queries = [
            'buy online 2026',
            'gift ideas trending',
            'new product 2026',
            'bestseller amazon',
            'etsy bestseller'
        ]
        
        for query in search_queries:
            # Use Google autocomplete to find rising searches
            autocomplete_terms = self.get_google_autocomplete(query)
            for term in autocomplete_terms:
                if len(term.split()) >= 2:  # Multi-word only
                    rising_terms.append({
                        'term': term,
                        'source': 'google_autocomplete',
                        'category': 'general'
                    })
        
        logger.info(f"Found {len(rising_terms)} rising terms from Google")
        return rising_terms[:20]
    
    def get_google_autocomplete(self, query: str) -> List[str]:
        """Get Google search autocomplete suggestions"""
        try:
            url = f"http://suggestqueries.google.com/complete/search?client=firefox&q={quote_plus(query)}"
            response = self.safe_request(url)
            if response:
                data = response.json()
                if len(data) > 1:
                    return [s for s in data[1] if isinstance(s, str)][:10]
        except Exception as e:
            logger.warning(f"Autocomplete failed for '{query}': {e}")
        return []
    
    # ========== ETSY GAP ANALYSIS ==========
    
    def scan_etsy_gaps(self) -> List[Dict]:
        """Find Etsy categories with high search volume but low listings"""
        logger.info("Scanning Etsy for market gaps...")
        gaps = []
        
        # High-potential search terms for Etsy (POD, digital, handmade)
        etsy_search_terms = [
            'digital planner',
            'printable wall art',
            'custom pet portrait',
            'wedding template',
            'affirmation cards',
            'budget planner',
            'meal prep labels',
            'baby milestone cards',
            'teacher resources',
            'social media templates',
            'logo template',
            'resume template',
            'invitation template',
            'sticker pack',
            'cross stitch pattern'
        ]
        
        for term in etsy_search_terms:
            try:
                # Search Etsy
                url = f"https://www.etsy.com/search?q={quote_plus(term)}"
                response = self.safe_request(url)
                
                if response:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Try to extract result count
                    result_count = self.extract_etsy_result_count(soup)
                    
                    # Low competition threshold: <500 listings
                    if result_count and result_count < 500:
                        gaps.append({
                            'term': term,
                            'source': 'etsy_gap',
                            'listing_count': result_count,
                            'category': self.categorize_etsy_term(term),
                            'gap_reason': f'Only {result_count} listings - HUGE GAP'
                        })
                        logger.info(f"GAP FOUND: '{term}' - only {result_count} listings!")
                    
                    elif result_count is None:
                        # Couldn't extract count, but check for "no results" or very few
                        no_results = soup.find(string=re.compile(r'no results|0 results', re.I))
                        if no_results:
                            gaps.append({
                                'term': term,
                                'source': 'etsy_gap',
                                'listing_count': 0,
                                'category': self.categorize_etsy_term(term),
                                'gap_reason': 'ZERO listings - UNTAPPED NICHE'
                            })
                            logger.info(f"MASSIVE GAP: '{term}' - NO LISTINGS!")
                    
                time.sleep(random.uniform(2, 4))
                
            except Exception as e:
                logger.warning(f"Etsy scan failed for '{term}': {e}")
        
        return gaps
    
    def extract_etsy_result_count(self, soup: BeautifulSoup) -> Optional[int]:
        """Extract listing count from Etsy search results"""
        try:
            # Look for result count indicators
            patterns = [
                (r'(\d{1,3}(?:,\d{3})*)\s*results?', 1),
                (r'showing.*?of\s*(\d{1,3}(?:,\d{3})*)', 1),
            ]
            
            text = soup.get_text()
            for pattern, group in patterns:
                match = re.search(pattern, text, re.I)
                if match:
                    count_str = match.group(group).replace(',', '')
                    return int(count_str)
            
            # Try structured data
            scripts = soup.find_all('script', type='application/ld+json')
            for script in scripts:
                try:
                    data = json.loads(script.string)
                    if 'numberOfItems' in data:
                        return int(data['numberOfItems'])
                except:
                    pass
        
        except Exception as e:
            logger.debug(f"Count extraction failed: {e}")
        
        return None
    
    def categorize_etsy_term(self, term: str) -> str:
        """Categorize Etsy search term"""
        term_lower = term.lower()
        
        if any(w in term_lower for w in ['planner', 'template', 'printable', 'digital']):
            return 'Digital Downloads'
        elif any(w in term_lower for w in ['art', 'print', 'poster', 'wall']):
            return 'Wall Art & Prints'
        elif any(w in term_lower for w in ['wedding', 'invitation', 'card']):
            return 'Wedding & Events'
        elif any(w in term_lower for w in ['sticker', 'decal']):
            return 'Stickers & Decals'
        else:
            return 'Handmade & Custom'
    
    # ========== REDDIT SIGNAL MINING ==========
    
    def scan_reddit_signals(self) -> List[Dict]:
        """Mine Reddit for product requests people can't find"""
        logger.info("Mining Reddit for unmet product needs...")
        signals = []
        
        subreddits = [
            'shutupandtakemymoney',
            'BuyItForLife',
            'Entrepreneur',
            'sidehustle',
            'EtsySellers',
            'Flipping',
            'ProductPorn'
        ]
        
        # Keywords that indicate GAP/NEED
        gap_keywords = [
            'can\'t find',
            'doesn\'t exist',
            'wish there was',
            'looking for',
            'need a',
            'where can i buy',
            'alternative to',
            'better than',
            'similar to'
        ]
        
        for subreddit in subreddits:
            try:
                url = f"https://www.reddit.com/r/{subreddit}/hot.json?limit=30"
                response = self.safe_request(url, headers={'User-Agent': 'Mozilla/5.0'})
                
                if response and response.status_code == 200:
                    data = response.json()
                    
                    for post in data.get('data', {}).get('children', []):
                        post_data = post.get('data', {})
                        title = post_data.get('title', '').lower()
                        selftext = post_data.get('selftext', '').lower()
                        
                        # Check if post indicates a gap/need
                        if any(keyword in title or keyword in selftext for keyword in gap_keywords):
                            # Extract the product/need
                            product_idea = self.extract_product_from_reddit_gap(title, selftext)
                            
                            if product_idea:
                                signals.append({
                                    'term': product_idea,
                                    'source': f'reddit_r/{subreddit}',
                                    'category': 'user_request',
                                    'gap_reason': f'Requested on Reddit - people actively looking',
                                    'reddit_url': post_data.get('url', '')
                                })
                                logger.info(f"Reddit signal: '{product_idea}' from r/{subreddit}")
                
                time.sleep(random.uniform(3, 5))  # Be nice to Reddit
                
            except Exception as e:
                logger.warning(f"Reddit scan failed for r/{subreddit}: {e}")
        
        return signals[:15]
    
    def extract_product_from_reddit_gap(self, title: str, selftext: str) -> Optional[str]:
        """Extract product idea from Reddit post indicating gap"""
        text = f"{title} {selftext}".lower()
        
        # Patterns to extract product ideas
        patterns = [
            r'looking for (?:a |an )?([a-z0-9\s]{5,50}?)(?:\.|,|that|which|$)',
            r'need (?:a |an )?([a-z0-9\s]{5,50}?)(?:\.|,|that|which|to|$)',
            r'can\'t find (?:a |an )?([a-z0-9\s]{5,50}?)(?:\.|,|that|which|$)',
            r'wish there was (?:a |an )?([a-z0-9\s]{5,50}?)(?:\.|,|that|which|$)',
            r'where (?:can i|to) (?:buy|find|get) (?:a |an )?([a-z0-9\s]{5,50}?)(?:\?|\.|,|$)',
            r'alternative to ([a-z0-9\s]{5,50}?)(?:\?|\.|,|$)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                product = match.group(1).strip()
                # Clean and validate
                product = re.sub(r'\s+', ' ', product)
                if 3 <= len(product.split()) <= 8 and len(product) >= 10:
                    return product.title()
        
        return None
    
    # ========== TIKTOK TRENDING ==========
    
    def scan_tiktok_trending(self) -> List[Dict]:
        """Find TikTok trending products (via search/scraping)"""
        logger.info("Scanning for TikTok trending products...")
        trending = []
        
        # Search for "TikTok made me buy it" products via Google
        search_queries = [
            'tiktok made me buy it 2026',
            'tiktok viral products february 2026',
            'tiktok shop trending now',
            'tiktok trending gadgets 2026'
        ]
        
        for query in search_queries:
            # Use Google to find TikTok trends
            google_url = f"https://www.google.com/search?q={quote_plus(query)}"
            response = self.safe_request(google_url)
            
            if response:
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Extract product mentions from search results
                for h3 in soup.select('h3')[:5]:
                    text = h3.get_text()
                    # Extract products from titles
                    products = self.extract_products_from_text(text)
                    for product in products:
                        trending.append({
                            'term': product,
                            'source': 'tiktok_trend',
                            'category': 'viral',
                            'gap_reason': 'Trending on TikTok but not yet saturated'
                        })
                
                # Also check snippets
                for snippet in soup.select('.VwiC3b, .s')[:5]:
                    text = snippet.get_text()
                    products = self.extract_products_from_text(text)
                    for product in products:
                        trending.append({
                            'term': product,
                            'source': 'tiktok_trend',
                            'category': 'viral',
                            'gap_reason': 'Viral on TikTok - ride the wave early'
                        })
            
            time.sleep(random.uniform(2, 4))
        
        # Deduplicate
        seen = set()
        unique_trending = []
        for item in trending:
            term_lower = item['term'].lower()
            if term_lower not in seen:
                seen.add(term_lower)
                unique_trending.append(item)
        
        return unique_trending[:12]
    
    def extract_products_from_text(self, text: str) -> List[str]:
        """Extract product-like phrases from text"""
        products = []
        
        # Product patterns
        patterns = [
            r'\b((?:wireless|bluetooth|smart|portable|magnetic|led|rgb|foldable)\s+(?:\w+\s+)?(?:holder|stand|light|charger|speaker|organizer|rack))\b',
            r'\b((?:mini|micro|nano|ultra)\s+(?:\w+\s+)?(?:device|gadget|tool|kit))\b',
            r'\b(\w+\s+(?:planner|journal|template|tracker|guide))\b',
            r'\b(\w+\s+(?:organizer|storage|holder|rack|stand))\b'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.I)
            for match in matches:
                cleaned = match.strip().title()
                if 2 <= len(cleaned.split()) <= 6 and len(cleaned) >= 8:
                    products.append(cleaned)
        
        return products
    
    # ========== AMAZON KEYWORD GAP ==========
    
    def scan_amazon_keyword_gaps(self) -> List[Dict]:
        """Find Amazon search terms with <100 listings (underserved)"""
        logger.info("Scanning Amazon for keyword gaps...")
        gaps = []
        
        # Generate search term variations
        base_terms = [
            'wireless charger',
            'led light strip',
            'phone stand',
            'desk organizer',
            'portable speaker',
            'cable holder',
            'book light',
            'plant pot',
            'wall mount',
            'storage box'
        ]
        
        modifiers = [
            'magnetic',
            'foldable',
            'adjustable',
            'automatic',
            'smart',
            'bamboo',
            'minimalist',
            'rotating'
        ]
        
        # Create variations
        search_terms = []
        for base in base_terms:
            for modifier in modifiers:
                search_terms.append(f"{modifier} {base}")
        
        # Also get autocomplete suggestions
        for base in base_terms[:5]:
            autocomplete = self.get_amazon_autocomplete(base)
            search_terms.extend(autocomplete)
        
        # Check each term for result count
        for term in search_terms[:25]:  # Limit to avoid rate limits
            try:
                url = f"https://www.amazon.com/s?k={quote_plus(term)}"
                response = self.safe_request(url)
                
                if response:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Extract result count
                    result_count = self.extract_amazon_result_count(soup)
                    
                    # GAP = <100 results (very underserved)
                    if result_count and result_count < 100:
                        gaps.append({
                            'term': term,
                            'source': 'amazon_gap',
                            'listing_count': result_count,
                            'category': 'low_competition',
                            'gap_reason': f'Only {result_count} Amazon listings - wide open'
                        })
                        logger.info(f"Amazon GAP: '{term}' - only {result_count} listings!")
                    
                    # Also check if search returns "no results"
                    no_results = soup.find(string=re.compile(r'no results|did you mean', re.I))
                    if no_results and result_count is None:
                        gaps.append({
                            'term': term,
                            'source': 'amazon_gap',
                            'listing_count': 0,
                            'category': 'untapped',
                            'gap_reason': 'Amazon has NO listings - create the category!'
                        })
                        logger.info(f"Amazon VOID: '{term}' - NO listings!")
                
                time.sleep(random.uniform(2, 4))
                
            except Exception as e:
                logger.warning(f"Amazon gap scan failed for '{term}': {e}")
        
        return gaps
    
    def get_amazon_autocomplete(self, query: str) -> List[str]:
        """Get Amazon search autocomplete suggestions"""
        try:
            url = f"https://completion.amazon.com/api/2017/suggestions?mid=ATVPDKIKX0DER&alias=aps&prefix={quote_plus(query)}"
            response = self.safe_request(url)
            if response:
                data = response.json()
                suggestions = data.get('suggestions', [])
                return [s.get('value', '') for s in suggestions if s.get('value')][:8]
        except Exception as e:
            logger.warning(f"Amazon autocomplete failed: {e}")
        return []
    
    def extract_amazon_result_count(self, soup: BeautifulSoup) -> Optional[int]:
        """Extract result count from Amazon search"""
        try:
            # Look for result count
            patterns = [
                r'(\d{1,3}(?:,\d{3})*)\s*results?',
                r'of\s*(\d{1,3}(?:,\d{3})*)\s*results?'
            ]
            
            text = soup.get_text()
            for pattern in patterns:
                match = re.search(pattern, text, re.I)
                if match:
                    count_str = match.group(1).replace(',', '')
                    return int(count_str)
            
            # Try data attributes
            result_span = soup.find('span', class_=re.compile(r'result', re.I))
            if result_span:
                result_text = result_span.get_text()
                match = re.search(r'(\d{1,3}(?:,\d{3})*)', result_text)
                if match:
                    return int(match.group(1).replace(',', ''))
        
        except Exception as e:
            logger.debug(f"Amazon count extraction failed: {e}")
        
        return None
    
    # ========== ANALYSIS & SCORING ==========
    
    def analyze_opportunity(self, raw_data: Dict) -> Optional[GapOpportunity]:
        """Convert raw data into analyzed opportunity"""
        try:
            term = raw_data.get('term', '')
            if not term or len(term) < 5:
                return None
            
            opp = GapOpportunity(
                product_idea=term.title(),
                category=raw_data.get('category', 'General'),
                sources=[raw_data.get('source', 'unknown')],
                gap_reason=raw_data.get('gap_reason', '')
            )
            
            # Score each factor
            opp.competition_score = self.score_competition(raw_data)
            opp.demand_score = self.score_demand(raw_data)
            opp.solo_friendly_score = self.score_solo_friendly(term, raw_data)
            opp.margin_score = self.score_margin_potential(term, raw_data)
            opp.viral_score = self.score_viral_potential(term, raw_data)
            
            # Determine business model
            opp.business_model = self.determine_business_model(term, opp.category)
            opp.recommended_platform = self.recommend_platform(opp.business_model, raw_data.get('source'))
            opp.estimated_margin = self.estimate_margin(opp.business_model)
            opp.startup_cost = self.estimate_startup_cost(opp.business_model)
            
            # Generate actionable content
            opp.how_to_start = self.generate_how_to_start(opp)
            opp.specific_products = self.generate_specific_products(term, opp.category)
            
            # Calculate final score
            opp.calculate_composite_score()
            
            return opp
        
        except Exception as e:
            logger.error(f"Failed to analyze '{raw_data.get('term')}': {e}")
            return None
    
    def score_competition(self, data: Dict) -> float:
        """Score competition (10 = lowest competition)"""
        listing_count = data.get('listing_count')
        source = data.get('source', '')
        
        if listing_count is not None:
            if listing_count == 0:
                return 10.0
            elif listing_count < 50:
                return 9.0
            elif listing_count < 100:
                return 8.0
            elif listing_count < 500:
                return 7.0
            elif listing_count < 1000:
                return 5.0
            else:
                return 3.0
        
        # Source-based estimates
        if 'gap' in source:
            return 8.0  # Gap sources = low competition by definition
        elif 'reddit' in source:
            return 7.0  # User requests = likely underserved
        elif 'tiktok' in source:
            return 6.0  # Trending but may get competitive
        else:
            return 5.0
    
    def score_demand(self, data: Dict) -> float:
        """Score demand (10 = highest demand)"""
        source = data.get('source', '')
        listing_count = data.get('listing_count', 0)
        
        # Rising/trending sources
        if 'google' in source or 'autocomplete' in source:
            return 8.0  # Google suggests it = people searching
        elif 'tiktok' in source:
            return 9.0  # TikTok trend = high current demand
        elif 'reddit' in source:
            return 7.5  # Reddit request = active demand
        elif 'etsy' in source:
            # Etsy: if low listings but in search results, implies demand
            if listing_count and listing_count < 500:
                return 7.0
            return 6.0
        else:
            return 6.0
    
    def score_solo_friendly(self, term: str, data: Dict) -> float:
        """Score solo entrepreneur suitability (10 = easiest)"""
        term_lower = term.lower()
        
        # Digital/POD = perfect for solo
        if any(w in term_lower for w in ['template', 'printable', 'digital', 'planner', 'guide', 'ebook']):
            return 10.0
        
        # Simple physical products
        if any(w in term_lower for w in ['sticker', 'poster', 'art', 'print', 'card']):
            return 9.0
        
        # Dropship-friendly
        if any(w in term_lower for w in ['holder', 'organizer', 'stand', 'light', 'charger']):
            return 7.0
        
        # Complex products
        if any(w in term_lower for w in ['machine', 'appliance', 'furniture']):
            return 4.0
        
        return 7.0  # Default: reasonably solo-friendly
    
    def score_margin_potential(self, term: str, data: Dict) -> float:
        """Score margin potential (10 = >50% margins)"""
        term_lower = term.lower()
        category = data.get('category', '').lower()
        
        # Digital = infinite margins
        if 'digital' in category or any(w in term_lower for w in ['digital', 'template', 'ebook', 'printable']):
            return 10.0
        
        # POD = good margins (40-60%)
        if any(w in term_lower for w in ['shirt', 'poster', 'print', 'mug', 'sticker', 'art']):
            return 8.5
        
        # Beauty/wellness = good margins
        if any(w in term_lower for w in ['beauty', 'skincare', 'cosmetic', 'wellness']):
            return 8.0
        
        # Home goods = moderate
        if any(w in term_lower for w in ['organizer', 'storage', 'holder', 'decor']):
            return 7.0
        
        # Electronics = lower margins
        if any(w in term_lower for w in ['charger', 'cable', 'speaker', 'bluetooth', 'led']):
            return 5.0
        
        return 6.5  # Default
    
    def score_viral_potential(self, term: str, data: Dict) -> float:
        """Score viral/social media potential (10 = highest)"""
        term_lower = term.lower()
        source = data.get('source', '')
        
        # Already trending on TikTok
        if 'tiktok' in source:
            return 9.0
        
        # Visual/aesthetic products
        if any(w in term_lower for w in ['led', 'light', 'glow', 'rgb', 'color', 'aesthetic', 'cute']):
            return 8.0
        
        # Before/after potential
        if any(w in term_lower for w in ['organizer', 'storage', 'transformation', 'planner']):
            return 7.0
        
        # Novelty/unique
        if any(w in term_lower for w in ['unique', 'innovative', 'smart', 'automatic', 'magnetic']):
            return 7.5
        
        # Pet products (always viral)
        if any(w in term_lower for w in ['pet', 'dog', 'cat']):
            return 8.5
        
        return 5.0  # Default
    
    def determine_business_model(self, term: str, category: str) -> str:
        """Determine best business model"""
        term_lower = term.lower()
        category_lower = category.lower()
        
        # Digital products
        if 'digital' in category_lower or any(w in term_lower for w in ['template', 'printable', 'ebook', 'pdf', 'guide', 'course']):
            return 'Digital Downloads'
        
        # POD
        if any(w in term_lower for w in ['shirt', 'poster', 'print', 'mug', 'sticker', 'tote', 'pillow', 'art']):
            return 'Print on Demand'
        
        # Handmade (if Etsy category)
        if 'handmade' in category_lower or 'custom' in term_lower:
            return 'Handmade/Custom'
        
        # Default: Dropship
        return 'Dropshipping'
    
    def recommend_platform(self, business_model: str, source: str = '') -> str:
        """Recommend selling platform"""
        if business_model == 'Digital Downloads':
            return 'Etsy + Gumroad'
        elif business_model == 'Print on Demand':
            return 'Etsy or Printful + Shopify'
        elif business_model == 'Handmade/Custom':
            return 'Etsy'
        elif 'tiktok' in source:
            return 'TikTok Shop + Shopify'
        else:
            return 'Amazon or Shopify'
    
    def estimate_margin(self, business_model: str) -> str:
        """Estimate profit margin"""
        margin_map = {
            'Digital Downloads': '90-100%',
            'Print on Demand': '40-60%',
            'Handmade/Custom': '50-80%',
            'Dropshipping': '20-40%'
        }
        return margin_map.get(business_model, '30-50%')
    
    def estimate_startup_cost(self, business_model: str) -> str:
        """Estimate startup capital needed"""
        cost_map = {
            'Digital Downloads': '$0-50',
            'Print on Demand': '$0-100',
            'Handmade/Custom': '$50-300',
            'Dropshipping': '$100-500'
        }
        return cost_map.get(business_model, '$50-200')
    
    def generate_how_to_start(self, opp: GapOpportunity) -> str:
        """Generate step-by-step how to start"""
        if opp.business_model == 'Digital Downloads':
            return "1) Create product with Canva/ChatGPT, 2) List on Etsy ($0.20/listing), 3) Market via Pinterest pins, 4) Scale with email list"
        elif opp.business_model == 'Print on Demand':
            return "1) Design in Canva/Photoshop, 2) Connect Printful to Etsy, 3) List 5-10 variations, 4) Run Pinterest/Instagram ads ($5/day test)"
        elif opp.business_model == 'Handmade/Custom':
            return "1) Create sample product, 2) Photograph well (natural light), 3) List on Etsy with SEO keywords, 4) Offer customization for higher prices"
        else:  # Dropshipping
            return "1) Find supplier on AliExpress/Spocket, 2) Build Shopify store, 3) Create TikTok content, 4) Test with $10/day TikTok ads"
    
    def generate_specific_products(self, term: str, category: str) -> List[str]:
        """Generate 3-5 specific product variations"""
        base = term.title()
        
        products = [
            f"{base} Starter Kit",
            f"Custom {base} Bundle",
            f"Premium {base} Set"
        ]
        
        # Add category-specific variations
        if 'digital' in category.lower():
            products.extend([
                f"{base} Template Pack (Editable)",
                f"{base} Printable Collection (50+ Pages)"
            ])
        else:
            products.extend([
                f"Personalized {base}",
                f"{base} with Free Shipping"
            ])
        
        return products[:4]
    
    # ========== MAIN SCAN ==========
    
    def scan_all_sources(self):
        """Run all gap-finding scans"""
        logger.info("=" * 60)
        logger.info("GAP SCANNER - Finding Underserved Niches")
        logger.info("=" * 60)
        
        all_raw_data = []
        
        # 1. Google Trends rising
        try:
            rising = self.scan_google_trends_rising()
            all_raw_data.extend(rising)
            logger.info(f"✓ Google Trends: {len(rising)} rising terms")
        except Exception as e:
            logger.error(f"✗ Google Trends failed: {e}")
        
        # 2. Etsy gaps
        try:
            etsy_gaps = self.scan_etsy_gaps()
            all_raw_data.extend(etsy_gaps)
            logger.info(f"✓ Etsy Gap Analysis: {len(etsy_gaps)} gaps found")
        except Exception as e:
            logger.error(f"✗ Etsy gap scan failed: {e}")
        
        # 3. Reddit signals
        try:
            reddit = self.scan_reddit_signals()
            all_raw_data.extend(reddit)
            logger.info(f"✓ Reddit Signal Mining: {len(reddit)} requests")
        except Exception as e:
            logger.error(f"✗ Reddit scan failed: {e}")
        
        # 4. TikTok trending
        try:
            tiktok = self.scan_tiktok_trending()
            all_raw_data.extend(tiktok)
            logger.info(f"✓ TikTok Trends: {len(tiktok)} trending")
        except Exception as e:
            logger.error(f"✗ TikTok scan failed: {e}")
        
        # 5. Amazon keyword gaps
        try:
            amazon_gaps = self.scan_amazon_keyword_gaps()
            all_raw_data.extend(amazon_gaps)
            logger.info(f"✓ Amazon Keyword Gaps: {len(amazon_gaps)} gaps")
        except Exception as e:
            logger.error(f"✗ Amazon gap scan failed: {e}")
        
        logger.info(f"\nTotal raw opportunities: {len(all_raw_data)}")
        
        # Analyze and score
        logger.info("\nAnalyzing opportunities...")
        
        for raw in all_raw_data:
            opp = self.analyze_opportunity(raw)
            if opp and opp.composite_score > 0:
                # Merge duplicates
                existing = next((o for o in self.opportunities if o.product_idea.lower() == opp.product_idea.lower()), None)
                if existing:
                    # Merge sources and take higher score
                    existing.sources.extend(opp.sources)
                    existing.sources = list(set(existing.sources))
                    if opp.composite_score > existing.composite_score:
                        existing.composite_score = opp.composite_score
                        existing.gap_reason += f" + {opp.gap_reason}"
                else:
                    self.opportunities.append(opp)
        
        # Sort by score
        self.opportunities.sort(key=lambda x: x.composite_score, reverse=True)
        
        logger.info(f"✓ Analysis complete: {len(self.opportunities)} unique opportunities")
        logger.info("=" * 60)
    
    # ========== REPORT GENERATION ==========
    
    def generate_report(self, filename: str = None):
        """Generate detailed markdown report"""
        if not filename:
            today = datetime.now().strftime('%Y-%m-%d')
            filename = f'report_{today}_v3.md'
        
        report_path = os.path.join(self.results_dir, filename)
        
        # Top opportunities
        top_15 = self.opportunities[:15]
        
        report = f"""# 🔍 GAP SCANNER REPORT
**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} MST
**Focus:** Underserved market opportunities for solo entrepreneurs

---

## 📈 EXECUTIVE SUMMARY

**Total Opportunities Analyzed:** {len(self.opportunities)}
**Top 15 GAP Opportunities Selected**

### Key Findings:
- ✅ **{sum(1 for o in top_15 if o.competition_score >= 8)} Ultra-Low Competition** (score ≥8/10)
- 📊 **{sum(1 for o in top_15 if o.demand_score >= 7)} High Demand** (score ≥7/10)
- 💰 **{sum(1 for o in top_15 if o.business_model in ['Digital Downloads', 'Print on Demand'])} Zero/Low Inventory** (Digital/POD)
- 🚀 **{sum(1 for o in top_15 if o.startup_cost.startswith('$0'))} Can Start for Free**

**Strategy:** These are NOT bestsellers. These are GAPS — products with rising demand but few/no sellers yet.

---

## 🏆 TOP 15 GAP OPPORTUNITIES

"""
        
        # Detailed breakdown for each opportunity
        for i, opp in enumerate(top_15, 1):
            score_bar = "█" * int(opp.composite_score) + "░" * (10 - int(opp.composite_score))
            
            report += f"""### {i}. {opp.product_idea}

**Overall Score:** {opp.composite_score:.1f}/10 `{score_bar}`

#### 📊 Gap Analysis
| Factor | Score | Details |
|--------|-------|---------|
| **Competition** | {opp.competition_score:.1f}/10 | {self.get_competition_label(opp.competition_score)} |
| **Demand** | {opp.demand_score:.1f}/10 | {self.get_demand_label(opp.demand_score)} |
| **Solo-Friendly** | {opp.solo_friendly_score:.1f}/10 | {self.get_solo_label(opp.solo_friendly_score)} |
| **Margin Potential** | {opp.margin_score:.1f}/10 | Est. {opp.estimated_margin} profit |
| **Viral Potential** | {opp.viral_score:.1f}/10 | {self.get_viral_label(opp.viral_score)} |

#### 💡 Why This is a GAP
{opp.gap_reason}

**Sources:** {', '.join(set(opp.sources))}

#### 🎯 Business Model
- **Type:** {opp.business_model}
- **Platform:** {opp.recommended_platform}
- **Startup Cost:** {opp.startup_cost}
- **Expected Margin:** {opp.estimated_margin}

#### 🚀 How to Start
{opp.how_to_start}

#### 🛍️ Specific Product Ideas
{chr(10).join([f'{j}. {p}' for j, p in enumerate(opp.specific_products, 1)])}

---

"""
        
        # Business model breakdown
        model_breakdown = defaultdict(list)
        for opp in top_15:
            model_breakdown[opp.business_model].append(opp)
        
        report += """## 💼 Business Model Breakdown

"""
        for model, opps in sorted(model_breakdown.items(), key=lambda x: len(x[1]), reverse=True):
            avg_score = sum(o.composite_score for o in opps) / len(opps)
            report += f"""### {model} ({len(opps)} opportunities)
- **Average Score:** {avg_score:.1f}/10
- **Startup Cost:** {opps[0].startup_cost}
- **Margins:** {opps[0].estimated_margin}
- **Top Pick:** {opps[0].product_idea} ({opps[0].composite_score:.1f}/10)

"""
        
        # Quick start guide
        report += """## 🚀 QUICK START GUIDE

### Phase 1: Validate (Week 1)
1. **Pick 2-3 opportunities** from the top 15
   - Prioritize: High competition score + Your skills match
   - Start with Digital/POD for lowest risk
2. **Create MVP** (Minimum Viable Product)
   - Digital: Use Canva + ChatGPT (free)
   - POD: Design 3-5 variations in Canva
3. **List on recommended platform**
   - Etsy: $0.20 per listing
   - Gumroad: Free tier
   - Printful: Free to connect

### Phase 2: Market Test (Week 2-3)
1. **Create 10-15 pieces of content**
   - Pinterest pins (high converting for Etsy)
   - Instagram Reels (for POD/physical)
   - TikTok videos (for viral products)
2. **Run micro-ads** ($5-10/day)
   - Pinterest ads for digital/POD
   - TikTok ads for viral products
3. **Track metrics**
   - Click-through rate (CTR)
   - Conversion rate
   - Customer acquisition cost (CAC)

### Phase 3: Scale Winners (Week 4+)
1. **Double down on what converts**
   - 2%+ conversion = winner, scale up
   - <1% conversion = pivot or kill
2. **Expand product line**
   - Create variations
   - Upsell bundles
   - Cross-sell related products
3. **Build audience**
   - Capture emails
   - Build social following
   - Create content consistently

---

## 🛠️ TOOLS FOR SOLO ENTREPRENEURS

### Product Creation
- **Canva:** Design templates, POD products, social media
- **ChatGPT:** Product descriptions, marketing copy, guides
- **Figma:** Advanced digital product design (free tier)
- **Photopea:** Free Photoshop alternative

### Selling Platforms
- **Etsy:** Best for digital + POD + handmade
- **Gumroad:** Simple for digital products
- **Shopify:** Full store (14-day free trial)
- **TikTok Shop:** For viral products (high commission)

### Manufacturing/Fulfillment
- **Printful:** POD integration with Etsy/Shopify
- **Printify:** More POD options, often cheaper
- **Spocket:** US/EU dropship suppliers (faster shipping)
- **AliExpress:** Cheap products (slow shipping)

### Marketing
- **Pinterest:** Organic reach for Etsy sellers
- **TikTok:** Viral potential for products
- **Instagram Reels:** Product demos and lifestyle
- **Email:** Kit (free up to 1k subscribers)

---

## 📊 SCORING METHODOLOGY

Each opportunity is scored on 5 factors:

1. **Competition (30%)** - How few sellers exist
   - 10 = Zero sellers (virgin territory)
   - 8-9 = <100 sellers (wide open)
   - 6-7 = <1000 sellers (opportunity exists)
   - <6 = Crowded market

2. **Demand (25%)** - How many people want it
   - Based on: Search trends, Reddit requests, TikTok virality
   - 9-10 = Actively trending/high search volume
   - 7-8 = Growing interest
   - <7 = Niche/specific audience

3. **Solo-Friendly (20%)** - Can one person do this?
   - 10 = Digital (zero inventory)
   - 9 = POD (automated fulfillment)
   - 7-8 = Dropship (some management needed)
   - <7 = Requires significant operation

4. **Margin Potential (15%)** - Profit per sale
   - 10 = 90%+ margins (digital)
   - 8-9 = 50-80% margins (POD/handmade)
   - 6-7 = 30-50% margins (dropship)
   - <6 = <30% margins (commodity)

5. **Viral Potential (10%)** - Social media shareability
   - Visual appeal, uniqueness, emotional hook
   - 8-10 = High viral potential
   - 5-7 = Moderate shareability
   - <5 = Utility-focused (not viral)

**Composite Score** = Weighted average of all factors (max 10/10)

---

## 🎯 WHY THIS APPROACH WORKS

### Old Approach (BROKEN)
❌ Scraped bestseller lists
❌ Found established brands (Dove, HP, Canon)
❌ High competition, impossible to enter
❌ Required huge capital

### New Approach (GAP-FOCUSED)
✅ Finds UNMET needs
✅ Low/zero competition
✅ Rising demand before saturation
✅ Perfect for solo entrepreneurs
✅ $0-500 startup costs

**The secret:** Enter BEFORE it becomes a bestseller. Ride the wave up.

---

## 📝 NOTES

- **Data Sources:** Google Trends, Etsy, Reddit, TikTok, Amazon
- **Update Frequency:** Run weekly to catch new gaps
- **False Positives:** Some gaps exist for a reason (no demand). Test small first.
- **Speed Matters:** Gaps close fast. Move quickly on high-scoring opportunities.

---

*Report generated by Gap Scanner v3.0*
*Focus: Underserved niches for solo entrepreneurs*
"""
        
        # Write report
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        
        logger.info(f"\n{'='*60}")
        logger.info(f"✓ REPORT GENERATED: {report_path}")
        logger.info(f"{'='*60}")
        
        # Console summary
        print(f"\n{'='*60}")
        print("🎯 GAP SCAN COMPLETE")
        print(f"{'='*60}\n")
        print(f"Total Opportunities: {len(self.opportunities)}")
        print(f"Top 15 Selected\n")
        print("TOP 5 GAPS:\n")
        
        for i, opp in enumerate(top_15[:5], 1):
            print(f"{i}. {opp.product_idea}")
            print(f"   Score: {opp.composite_score:.1f}/10 | {opp.business_model}")
            print(f"   Competition: {opp.competition_score:.1f}/10 | Demand: {opp.demand_score:.1f}/10")
            print(f"   WHY: {opp.gap_reason[:80]}...")
            print()
        
        print(f"Full report: {report_path}\n")
    
    def get_competition_label(self, score: float) -> str:
        if score >= 9: return "WIDE OPEN 🟢"
        elif score >= 7: return "Low competition 🟡"
        elif score >= 5: return "Moderate 🟠"
        else: return "Crowded 🔴"
    
    def get_demand_label(self, score: float) -> str:
        if score >= 8: return "HIGH demand 🔥"
        elif score >= 6: return "Growing 📈"
        else: return "Niche 🎯"
    
    def get_solo_label(self, score: float) -> str:
        if score >= 9: return "Perfect for solo 👍"
        elif score >= 7: return "Solo-friendly ✅"
        else: return "Needs help ⚠️"
    
    def get_viral_label(self, score: float) -> str:
        if score >= 8: return "High viral potential 🚀"
        elif score >= 6: return "Shareable 📱"
        else: return "Utility-focused 🔧"


def main():
    print("\n" + "="*60)
    print("🔍 GAP SCANNER v3.0")
    print("Finding UNDERSERVED market opportunities")
    print("="*60 + "\n")
    
    scanner = GapScanner()
    
    try:
        scanner.scan_all_sources()
        scanner.generate_report()
        
    except KeyboardInterrupt:
        print("\n[X] Scan interrupted by user")
    except Exception as e:
        print(f"\n[X] Error: {e}")
        logger.error(f"Scan failed: {e}", exc_info=True)


if __name__ == "__main__":
    main()
