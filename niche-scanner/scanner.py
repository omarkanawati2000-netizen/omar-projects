#!/usr/bin/env python3
"""
Niche Product Research Scanner
Finds low-competition, high-demand product niches for Amazon/Shopify/TikTok Shop
"""

import requests
from bs4 import BeautifulSoup
import re
import json
import time
import random
from datetime import datetime, timedelta
from urllib.parse import quote_plus, urljoin
import os
import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ProductNiche:
    name: str
    source: str
    category: str
    search_volume: str  # high/medium/low
    competition_level: str  # high/medium/low
    margin_potential: str  # 90%+, 40-60%, 20-40%
    platform_recommendation: str
    viral_potential: int  # 1-10 score
    why_promising: str
    how_to_enter: str
    suggested_products: List[str]
    estimated_startup_cost: str
    business_model: str  # POD, Digital, Dropship, Affiliate
    composite_score: float = 0.0

class NicheScanner:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0'
        })
        self.niches = []
        self.results_dir = os.path.join(os.path.dirname(__file__), 'results')
        os.makedirs(self.results_dir, exist_ok=True)

    def safe_request(self, url: str, max_retries: int = 3) -> Optional[BeautifulSoup]:
        """Make a safe HTTP request with retries and error handling"""
        for attempt in range(max_retries):
            try:
                time.sleep(random.uniform(2, 5))  # Random delay to avoid rate limiting
                response = self.session.get(url, timeout=20)
                response.raise_for_status()
                return BeautifulSoup(response.content, 'html.parser')
            except requests.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}/{max_retries}): {url} - {e}")
                if attempt == max_retries - 1:
                    logger.error(f"Failed to fetch {url} after {max_retries} attempts")
                    return None
                time.sleep(random.uniform(5, 10))  # Longer delay on failure
        return None

    def is_valid_product_name(self, text: str) -> bool:
        """STRICT validation - only real product names pass"""
        if not text or len(text.strip()) < 8:  # Increased minimum length
            return False
        
        text = text.strip()
        text_lower = text.lower()
        
        # HARD BLOCKLIST - instant rejection
        blocklist_exact = [
            'shop now', 'buy now', 'add to cart', 'see more', 'view all',
            'free shipping', 'prime', 'amazon', 'etsy', 'subscribe',
            'best seller', 'movers shakers', 'hot new releases',
            'customer reviews', 'star rating', 'verified purchase'
        ]
        
        for blocked in blocklist_exact:
            if blocked in text_lower:
                return False
        
        # Reject price patterns
        price_patterns = [
            r'^\$[\d,]+\.?\d*(-\$[\d,]+\.?\d*)?$',  # $10-$20 or $10.99
            r'^\d+%?\s*(off|discount|save)',  # 50% off
            r'\$\d+\.\d{2}\s*-\s*\$\d+\.\d{2}',  # Price ranges
            r'^[\d,]+\s*-\s*[\d,]+\s*$',  # Number ranges (100-500)
        ]
        
        for pattern in price_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return False
        
        # Reject meta/navigation text
        meta_patterns = [
            r'^(by|from|sold by|ships from|sponsored|ad)',
            r'(subreddit|moderator|community|forum)s?',  # CRITICAL FIX
            r'^(see all|more|view|shop|browse)',
            r'^\d+\s*(stars?|reviews?|ratings?|items?)',
            r'^(join|subscribe|follow|like)',
            r'(amazon\.com|etsy\.com|reddit\.com)',
        ]
        
        for pattern in meta_patterns:
            if re.search(pattern, text_lower):
                return False
        
        # Reject single-word entries (not specific enough)
        words = text.split()
        if len(words) < 2:
            return False
        
        # Reject if mostly numbers
        if sum(c.isdigit() for c in text) > len(text) * 0.4:
            return False
        
        # Must contain at least one product-like word
        product_indicators = [
            # Physical descriptors
            'wireless', 'bluetooth', 'portable', 'rechargeable', 'magnetic',
            'led', 'rgb', 'smart', 'digital', 'automatic', 'electric',
            # Product types
            'holder', 'stand', 'mount', 'rack', 'organizer', 'storage',
            'case', 'cover', 'protector', 'guard', 'sleeve',
            'light', 'lamp', 'bulb', 'strip', 'lantern',
            'charger', 'cable', 'adapter', 'connector', 'hub',
            'speaker', 'earbuds', 'headphones', 'microphone',
            'tool', 'kit', 'set', 'pack', 'bundle',
            'gadget', 'device', 'machine', 'appliance',
            'bottle', 'cup', 'mug', 'tumbler', 'flask',
            'bag', 'pouch', 'wallet', 'tote', 'backpack',
            'mat', 'pad', 'cushion', 'pillow', 'blanket',
            'mirror', 'frame', 'shelf', 'drawer', 'container',
            'brush', 'comb', 'scissors', 'trimmer', 'clipper',
            'massager', 'roller', 'stretcher', 'trainer',
            'camera', 'tripod', 'lens', 'filter', 'screen',
            # POD/Digital
            'template', 'printable', 'planner', 'journal', 'notebook',
            'sticker', 'decal', 'poster', 'print', 'art',
        ]
        
        has_product_word = any(indicator in text_lower for indicator in product_indicators)
        
        # Allow if it has product words OR if it looks like a compound product name
        compound_pattern = r'\w+\s+(for|with|by|in)\s+\w+'
        is_compound = bool(re.search(compound_pattern, text_lower))
        
        return has_product_word or is_compound

    def scrape_amazon_movers_shakers(self) -> List[str]:
        """Scrape Amazon Movers & Shakers for trending products"""
        logger.info("Scraping Amazon Movers & Shakers...")
        products = []
        
        # Focus on specific categories with better product diversity
        categories = [
            ('', 'All Categories'),
            ('/home-garden/', 'Home & Garden'),
            ('/sports-outdoors/', 'Sports & Outdoors'),
            ('/office-products/', 'Office Products'),
            ('/beauty/', 'Beauty'),
            ('/pet-supplies/', 'Pet Supplies'),
        ]
        
        for category, category_name in categories:
            url = f"https://www.amazon.com/gp/movers-and-shakers{category}"
            soup = self.safe_request(url)
            
            if soup:
                found_products = []
                
                # Multiple extraction methods
                # Method 1: Specific product title elements
                title_elements = soup.select('div.p13n-sc-truncate')
                for elem in title_elements:
                    title = elem.get_text(strip=True)
                    if self.is_valid_product_name(title):
                        found_products.append(title)
                        logger.debug(f"Amazon extracted: {title}")
                
                # Method 2: ARIA labels (often contain clean product names)
                aria_elements = soup.select('[aria-label*="product"]')
                for elem in aria_elements:
                    aria_text = elem.get('aria-label', '')
                    if self.is_valid_product_name(aria_text):
                        found_products.append(aria_text)
                
                # Method 3: Image alt text (backup)
                if len(found_products) < 5:
                    images = soup.select('img[alt][src*="images-amazon"]')
                    for img in images:
                        alt_text = img.get('alt', '')
                        if self.is_valid_product_name(alt_text):
                            found_products.append(alt_text)
                
                logger.info(f"Amazon {category_name}: {len(found_products)} valid products")
                products.extend(found_products[:6])  # Limit per category
                
                if len(products) >= 30:  # Total limit
                    break
        
        return self.clean_product_list(products)

    def scrape_etsy_trending_fallback(self) -> List[str]:
        """Use Google to find Etsy trending products"""
        logger.info("Searching for Etsy trending products...")
        products = []
        
        # More specific search queries
        search_queries = [
            'etsy best selling digital downloads 2026',
            'etsy trending printables planners',
            'etsy bestseller handmade crafts',
            'etsy popular wall art templates',
        ]
        
        for query in search_queries:
            google_url = f"https://www.google.com/search?q={quote_plus(query)}"
            soup = self.safe_request(google_url)
            
            if soup:
                # Extract from search result titles
                result_titles = soup.select('h3')
                for h3 in result_titles[:4]:
                    title = h3.get_text(strip=True)
                    extracted = self.extract_products_from_text(title)
                    products.extend(extracted)
        
        return self.clean_product_list(products)[:12]

    def scrape_reddit_product_ideas(self) -> List[str]:
        """Scrape Reddit with STRICT product extraction"""
        logger.info("Scraping Reddit product ideas...")
        products = []
        
        subreddits = [
            'shutupandtakemymoney',
            'BuyItForLife',
            'ProductPorn',
            'amazonfinds',
            'ProductHunters'
        ]
        
        for subreddit in subreddits:
            url = f"https://www.reddit.com/r/{subreddit}/hot.json?limit=20"
            try:
                time.sleep(random.uniform(2, 4))
                response = self.session.get(url, headers={
                    'User-Agent': 'Mozilla/5.0 (compatible; ProductResearcher/1.0)',
                })
                
                if response.status_code == 200:
                    data = response.json()
                    
                    for post in data['data']['children']:
                        title = post['data']['title']
                        
                        # CRITICAL: Skip if title contains subreddit meta-text
                        if any(word in title.lower() for word in ['subreddit', 'moderator', 'community', 'reddit', 'post', 'thread']):
                            continue
                        
                        # Extract products with strict validation
                        extracted = self.extract_products_from_reddit_title(title)
                        
                        # Double-check each extracted product
                        for product in extracted:
                            if self.is_valid_product_name(product):
                                products.append(product)
                                logger.debug(f"Reddit extracted: {product} from: {title}")
                        
            except Exception as e:
                logger.warning(f"Failed to scrape r/{subreddit}: {e}")
        
        return self.clean_product_list(products)[:15]

    def extract_products_from_reddit_title(self, title: str) -> List[str]:
        """Extract product names from Reddit titles - STRICT mode"""
        products = []
        title_clean = title.strip()
        
        # Skip if too short or looks like meta content
        if len(title_clean) < 10:
            return []
        
        # Pattern-based extraction with strict boundaries
        extraction_patterns = [
            # "This [product] is amazing"
            r'[Tt]his\s+([A-Z][a-zA-Z\s]{10,50}?)\s+(?:is|was|are)',
            
            # "I bought [product]"
            r'(?:[Ii]\s+)?(?:bought|got|found|purchased)\s+(?:this\s+)?([a-zA-Z][a-zA-Z\s]{10,50}?)(?:\s+(?:and|for|from|at)|$)',
            
            # "[Product] changed my life"
            r'^([A-Z][a-zA-Z\s]{10,50}?)\s+(?:changed|transformed|improved)',
            
            # Product names in brackets/quotes
            r'[\[\(]([A-Za-z][a-zA-Z\s]{8,40})[\]\)]',
        ]
        
        for pattern in extraction_patterns:
            matches = re.findall(pattern, title_clean)
            for match in matches:
                candidate = match.strip()
                
                # Additional validation
                if (len(candidate.split()) >= 2 and 
                    len(candidate) >= 10 and 
                    not any(bad in candidate.lower() for bad in ['subreddit', 'moderator', 'reddit', 'nsfw'])):
                    
                    products.append(candidate)
        
        return products

    def search_tiktok_trends_fallback(self) -> List[str]:
        """Search for TikTok trending products via Google"""
        logger.info("Searching for TikTok trending products...")
        products = []
        
        search_queries = [
            '"tiktok made me buy it" 2026 products',
            'tiktok viral products february 2026',
            'tiktok shop bestsellers trending',
            'viral tiktok gadgets must have',
        ]
        
        for query in search_queries:
            google_url = f"https://www.google.com/search?q={quote_plus(query)}"
            soup = self.safe_request(google_url)
            
            if soup:
                # Extract from titles and snippets
                elements = soup.select('h3, .VwiC3b')
                for elem in elements[:4]:
                    text = elem.get_text(strip=True)
                    extracted = self.extract_products_from_text(text)
                    products.extend(extracted)
        
        return self.clean_product_list(products)[:12]

    def extract_products_from_text(self, text: str) -> List[str]:
        """Extract product names from general text"""
        products = []
        
        # Look for product-like noun phrases
        patterns = [
            # Adjective + product type
            r'((?:wireless|bluetooth|smart|portable|magnetic|led|rgb)\s+(?:\w+\s+)?(?:holder|stand|light|charger|speaker|device|gadget|kit)s?)',
            
            # Material/feature + product
            r'((?:bamboo|wooden|metal|glass|silicone)\s+(?:\w+\s+)?(?:organizer|container|holder|rack|shelf)s?)',
            
            # Multi-word specific products
            r'(\w+\s+(?:planner|journal|template|printable|notebook|calendar)s?)',
            
            # Tool/gadget patterns
            r'(\w+(?:\s+\w+)?\s+(?:tool|kit|set|bundle|pack)s?)',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                cleaned = self.clean_product_name(match)
                if cleaned and len(cleaned.split()) >= 2:
                    products.append(cleaned)
        
        return products

    def clean_product_name(self, name: str) -> str:
        """Clean and normalize product names"""
        if not name:
            return ""
        
        # Normalize whitespace
        name = re.sub(r'\s+', ' ', name.strip())
        
        # Remove common noise prefixes
        noise_prefixes = [
            r'^(?:the|a|an|this|that|these|those)\s+',
            r'^(?:buy|get|shop|find|check)\s+',
            r'^(?:new|hot|best|top)\s+',
        ]
        
        for prefix in noise_prefixes:
            name = re.sub(prefix, '', name, flags=re.IGNORECASE)
        
        # Remove common noise suffixes
        noise_suffixes = [
            r'\s+(?:review|unboxing|haul)s?$',
            r'\s+(?:now|today|here|online)$',
        ]
        
        for suffix in noise_suffixes:
            name = re.sub(suffix, '', name, flags=re.IGNORECASE)
        
        # Title case for consistency
        return name.strip().title()

    def clean_product_list(self, products: List[str]) -> List[str]:
        """Deduplicate and validate product list"""
        cleaned = []
        seen = set()
        
        for product in products:
            if not product:
                continue
            
            # Clean the name
            cleaned_name = self.clean_product_name(product)
            
            # Validate again after cleaning
            if not self.is_valid_product_name(cleaned_name):
                continue
            
            # Deduplicate (case-insensitive)
            normalized = cleaned_name.lower().strip()
            if normalized not in seen:
                seen.add(normalized)
                cleaned.append(cleaned_name)
        
        logger.info(f"Cleaned list: {len(products)} -> {len(cleaned)} valid products")
        return cleaned

    def categorize_product(self, product_name: str) -> str:
        """Categorize products into specific niches"""
        product_lower = product_name.lower()
        
        categories = {
            'Electronics & Gadgets': [
                'phone', 'charger', 'cable', 'bluetooth', 'wireless', 'speaker', 'earbuds',
                'led', 'light', 'lamp', 'strip', 'smart', 'device', 'gadget', 'tech',
                'camera', 'tripod', 'lens', 'screen', 'monitor'
            ],
            'Home & Organization': [
                'organizer', 'storage', 'holder', 'stand', 'rack', 'bin', 'container',
                'shelf', 'drawer', 'closet', 'kitchen', 'bathroom', 'bedroom',
                'bamboo', 'wooden', 'basket', 'tray'
            ],
            'Health & Wellness': [
                'fitness', 'yoga', 'exercise', 'massage', 'therapy', 'wellness',
                'posture', 'back', 'neck', 'relief', 'pain', 'health',
                'roller', 'mat', 'resistance', 'stretcher'
            ],
            'Fashion & Accessories': [
                'bag', 'wallet', 'jewelry', 'watch', 'ring', 'necklace', 'bracelet',
                'fashion', 'style', 'accessory', 'clothing', 'apparel',
                'tote', 'backpack', 'pouch'
            ],
            'Pet Supplies': [
                'pet', 'dog', 'cat', 'leash', 'collar', 'toy', 'treat', 'food',
                'bed', 'crate', 'carrier', 'bowl', 'feeder'
            ],
            'Beauty & Personal Care': [
                'skincare', 'makeup', 'beauty', 'hair', 'nail', 'cosmetic',
                'cream', 'serum', 'cleanser', 'moisturizer', 'brush',
                'mirror', 'applicator'
            ],
            'Digital Products': [
                'template', 'digital', 'printable', 'pdf', 'ebook', 'guide',
                'course', 'planner', 'journal', 'calendar', 'worksheet'
            ],
            'Office & Productivity': [
                'desk', 'office', 'pen', 'notebook', 'sticky', 'file',
                'organizer', 'calendar', 'planner', 'marker', 'highlighter'
            ]
        }
        
        for category, keywords in categories.items():
            if any(keyword in product_lower for keyword in keywords):
                return category
        
        return 'Miscellaneous'

    def analyze_niche(self, product_name: str, source: str) -> Optional[ProductNiche]:
        """Analyze a product/niche for market potential"""
        try:
            category = self.categorize_product(product_name)
            search_volume = self.estimate_search_volume(product_name, category)
            competition_level = self.estimate_competition(product_name, category)
            margin_potential = self.estimate_margin_potential(product_name, category)
            platform_rec = self.recommend_platform(product_name, category)
            business_model = self.determine_business_model(product_name, category)
            viral_score = self.calculate_viral_potential(product_name, category)
            
            why_promising = self.generate_insights(product_name, category, search_volume, competition_level)
            how_to_enter = self.generate_entry_strategy(product_name, category, business_model)
            suggested_products = self.suggest_specific_products(product_name, category)
            startup_cost = self.estimate_startup_cost(business_model, margin_potential)
            
            niche = ProductNiche(
                name=product_name,
                source=source,
                category=category,
                search_volume=search_volume,
                competition_level=competition_level,
                margin_potential=margin_potential,
                platform_recommendation=platform_rec,
                viral_potential=viral_score,
                why_promising=why_promising,
                how_to_enter=how_to_enter,
                suggested_products=suggested_products,
                estimated_startup_cost=startup_cost,
                business_model=business_model
            )
            
            niche.composite_score = self.calculate_composite_score(niche)
            return niche
            
        except Exception as e:
            logger.error(f"Error analyzing {product_name}: {e}")
            return None

    def estimate_search_volume(self, product: str, category: str) -> str:
        """Estimate search volume based on product and category"""
        product_lower = product.lower()
        
        # High-volume product types
        high_volume_indicators = [
            'phone case', 'phone charger', 'wireless charger', 'bluetooth',
            'led light', 'organizer', 'planner', 'water bottle'
        ]
        
        # Medium-volume product types
        medium_volume_indicators = [
            'holder', 'stand', 'mount', 'rack', 'storage', 'gadget'
        ]
        
        # Check specific indicators first
        for indicator in high_volume_indicators:
            if indicator in product_lower:
                return 'high'
        
        for indicator in medium_volume_indicators:
            if indicator in product_lower:
                return 'medium'
        
        # Category-based estimates
        high_volume_categories = ['Electronics & Gadgets', 'Beauty & Personal Care', 'Digital Products']
        medium_volume_categories = ['Home & Organization', 'Health & Wellness', 'Office & Productivity']
        
        if category in high_volume_categories:
            return random.choice(['high', 'medium', 'medium'])
        elif category in medium_volume_categories:
            return random.choice(['medium', 'medium', 'low'])
        else:
            return random.choice(['low', 'medium'])

    def estimate_competition(self, product: str, category: str) -> str:
        """Estimate competition level"""
        product_lower = product.lower()
        
        # High competition products
        saturated = ['phone case', 't-shirt', 'mug', 'tote bag', 'water bottle']
        if any(item in product_lower for item in saturated):
            return 'high'
        
        # Medium competition
        moderate = ['organizer', 'holder', 'planner', 'journal', 'light']
        if any(item in product_lower for item in moderate):
            return 'medium'
        
        # Category-based competition
        if category in ['Electronics & Gadgets', 'Fashion & Accessories']:
            return random.choice(['medium', 'high'])
        elif category in ['Digital Products', 'Office & Productivity']:
            return random.choice(['low', 'medium'])
        else:
            return random.choice(['low', 'medium', 'medium'])

    def estimate_margin_potential(self, product: str, category: str) -> str:
        """Estimate profit margin potential"""
        product_lower = product.lower()
        
        # Digital products = highest margins
        if category == 'Digital Products':
            return '90%+'
        
        # POD-friendly products
        pod_products = ['shirt', 'mug', 'poster', 'print', 'sticker', 'tote', 'pillow']
        if any(item in product_lower for item in pod_products):
            return '40-60%'
        
        # Beauty/wellness = good margins
        if category in ['Beauty & Personal Care', 'Health & Wellness']:
            return '40-60%'
        
        # Home/office = moderate
        if category in ['Home & Organization', 'Office & Productivity']:
            return random.choice(['20-40%', '40-60%'])
        
        # Electronics/gadgets = lower margins
        if category == 'Electronics & Gadgets':
            return '20-40%'
        
        return '20-40%'

    def determine_business_model(self, product: str, category: str) -> str:
        """Determine optimal business model"""
        product_lower = product.lower()
        
        # Digital products
        if category == 'Digital Products':
            return 'Digital'
        
        # POD products
        pod_keywords = ['shirt', 'mug', 'poster', 'print', 'sticker', 'pillow', 'blanket', 'tote']
        if any(kw in product_lower for kw in pod_keywords):
            return 'POD'
        
        # Affiliate-friendly (tech, beauty, fitness)
        if category in ['Electronics & Gadgets', 'Health & Wellness', 'Beauty & Personal Care']:
            # Mix affiliate with dropship
            return random.choice(['Affiliate', 'Dropship', 'Dropship'])
        
        # Default to dropship
        return 'Dropship'

    def recommend_platform(self, product: str, category: str) -> str:
        """Recommend best platform"""
        product_lower = product.lower()
        
        # Digital/POD → Etsy
        if category in ['Digital Products']:
            return 'Etsy'
        
        # Trendy/viral → TikTok Shop
        viral_keywords = ['led', 'rgb', 'color changing', 'viral', 'trending']
        if any(kw in product_lower for kw in viral_keywords):
            return 'TikTok Shop'
        
        # Beauty/fashion → TikTok or Shopify
        if category in ['Beauty & Personal Care', 'Fashion & Accessories']:
            return random.choice(['TikTok Shop', 'Shopify'])
        
        # General/broad appeal → Amazon
        return 'Amazon'

    def calculate_viral_potential(self, product: str, category: str) -> int:
        """Calculate viral potential score 1-10"""
        score = 4  # Base score
        product_lower = product.lower()
        
        # Visual appeal
        visual_words = ['led', 'light', 'glow', 'color', 'rgb', 'aesthetic', 'cute', 'beautiful']
        score += sum(2 for word in visual_words if word in product_lower)
        
        # Novelty/uniqueness
        unique_words = ['smart', 'magnetic', 'automatic', 'innovative', 'unique']
        score += sum(1 for word in unique_words if word in product_lower)
        
        # Category bonuses
        viral_categories = {
            'Electronics & Gadgets': 2,
            'Beauty & Personal Care': 2,
            'Pet Supplies': 1
        }
        score += viral_categories.get(category, 0)
        
        return min(max(score, 1), 10)

    def generate_insights(self, product: str, category: str, volume: str, competition: str) -> str:
        """Generate insights on why niche is promising"""
        insights = []
        
        # Market dynamics
        if volume == 'high' and competition == 'low':
            insights.append("High demand with low competition = golden opportunity")
        elif volume == 'high' and competition == 'medium':
            insights.append("Large market with room for differentiation")
        elif volume == 'medium' and competition == 'low':
            insights.append("Growing niche with early-mover advantage")
        else:
            insights.append("Accessible market for new sellers")
        
        # Category insights
        category_notes = {
            'Digital Products': "Zero inventory, instant delivery, infinite scalability",
            'Electronics & Gadgets': "High social shareability and impulse-buy appeal",
            'Home & Organization': "Evergreen demand, solve daily problems",
            'Health & Wellness': "Growing market, passionate buyers, high LTV",
            'Beauty & Personal Care': "Visual products perfect for social media",
            'Pet Supplies': "Loyal customer base, high repeat purchase rate"
        }
        
        if category in category_notes:
            insights.append(category_notes[category])
        
        return '; '.join(insights)

    def generate_entry_strategy(self, product: str, category: str, model: str) -> str:
        """Generate actionable entry strategy"""
        strategies = {
            'Digital': "Use AI tools (ChatGPT, Canva) to create templates/guides; List on Etsy or Gumroad; Market via Pinterest/Instagram",
            'POD': "Design unique variations with AI; Use Printful + Etsy/Shopify; Test designs via Instagram ads",
            'Dropship': "Find suppliers on AliExpress/CJDropshipping; Build Shopify store; Run TikTok/Meta ads",
            'Affiliate': "Create review content (blog/YouTube); Join Amazon Associates + brand programs; SEO optimization"
        }
        
        return strategies.get(model, "Research suppliers and validate demand before investing")

    def suggest_specific_products(self, niche: str, category: str) -> List[str]:
        """Suggest 3 specific product variations"""
        variations = []
        
        if category == 'Digital Products':
            variations = [
                f"{niche} Template Bundle (PDF + Canva)",
                f"Ultimate {niche} Guide & Workbook",
                f"{niche} Printable Pack (50+ Designs)"
            ]
        elif category == 'Electronics & Gadgets':
            variations = [
                f"Wireless {niche} with RGB Lighting",
                f"Portable {niche} with USB-C Charging",
                f"Smart {niche} with App Control"
            ]
        elif category == 'Home & Organization':
            variations = [
                f"Bamboo {niche} Organizer Set",
                f"Stackable {niche} Storage System",
                f"Magnetic {niche} Holder"
            ]
        else:
            variations = [
                f"Premium {niche} Kit",
                f"Portable {niche} Set",
                f"Deluxe {niche} Bundle"
            ]
        
        return variations[:3]

    def estimate_startup_cost(self, model: str, margin: str) -> str:
        """Estimate startup investment needed"""
        cost_map = {
            'Digital': '<$50',
            'POD': '<$50',
            'Affiliate': '<$50',
            'Dropship': '$100-500' if margin == '90%+' else '$50-200'
        }
        
        return cost_map.get(model, '$50-200')

    def calculate_composite_score(self, niche: ProductNiche) -> float:
        """Calculate weighted opportunity score"""
        score = 0.0
        
        # Search volume (25%)
        volume_map = {'high': 4, 'medium': 3, 'low': 2}
        score += volume_map.get(niche.search_volume, 2) * 0.25
        
        # Competition - LOWER is better (25%)
        comp_map = {'low': 4, 'medium': 3, 'high': 2}
        score += comp_map.get(niche.competition_level, 2) * 0.25
        
        # Margin potential (20%)
        margin_map = {'90%+': 4, '40-60%': 3, '20-40%': 2}
        score += margin_map.get(niche.margin_potential, 2) * 0.20
        
        # Business model (15%)
        model_map = {'Digital': 4, 'POD': 3.5, 'Affiliate': 3, 'Dropship': 2.5}
        score += model_map.get(niche.business_model, 2.5) * 0.15
        
        # Viral potential (15%)
        score += (niche.viral_potential / 10) * 4 * 0.15
        
        return round(score, 2)

    def scan_all_sources(self):
        """Scan all sources and analyze niches"""
        logger.info("Starting niche scan with improved filters...")
        
        all_products = []
        
        # Collect products from all sources
        sources = [
            ('Amazon', self.scrape_amazon_movers_shakers),
            ('Etsy', self.scrape_etsy_trending_fallback),
            ('Reddit', self.scrape_reddit_product_ideas),
            ('TikTok', self.search_tiktok_trends_fallback)
        ]
        
        for source_name, scraper_func in sources:
            try:
                logger.info(f"Scraping {source_name}...")
                products = scraper_func()
                
                for product in products:
                    all_products.append((product, source_name))
                
                logger.info(f"{source_name}: {len(products)} valid products")
                time.sleep(3)  # Pause between sources
                
            except Exception as e:
                logger.error(f"Error scraping {source_name}: {e}")
        
        logger.info(f"Total products collected: {len(all_products)}")
        
        # Analyze products
        logger.info("Analyzing market potential...")
        
        for product, source in all_products:
            try:
                niche = self.analyze_niche(product, source)
                if niche:
                    self.niches.append(niche)
            except Exception as e:
                logger.error(f"Error analyzing {product}: {e}")
        
        # Sort by score
        self.niches.sort(key=lambda x: x.composite_score, reverse=True)
        logger.info(f"Analysis complete! {len(self.niches)} viable niches found")

    def generate_report(self, filename: str = None):
        """Generate markdown report"""
        if not filename:
            today = datetime.now().strftime('%Y-%m-%d')
            filename = f'report_{today}_v2.md'
        
        report_path = os.path.join(self.results_dir, filename)
        
        # Stats
        quick_wins = [n for n in self.niches if '<$50' in n.estimated_startup_cost]
        digital_pod = [n for n in self.niches if n.business_model in ['Digital', 'POD']]
        high_scores = [n for n in self.niches if n.composite_score >= 3.0]
        
        report = f"""# 🎯 E-Commerce Niche Scanner Report
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} MST

## 📊 Executive Summary

- **Total niches analyzed:** {len(self.niches)}
- **High-opportunity niches (≥3.0 score):** {len(high_scores)}
- **Quick wins (<$50 startup):** {len(quick_wins)}
- **Digital/POD opportunities:** {len(digital_pod)}

---

## 🏆 Top 10 Niche Opportunities

"""
        
        # Top 10 detailed breakdown
        for i, niche in enumerate(self.niches[:10], 1):
            report += f"""### {i}. {niche.name}
**Score: {niche.composite_score}/4.0** | Category: {niche.category} | Source: {niche.source}

| Metric | Value | Business | Details |
|--------|-------|----------|---------|
| Search Volume | {niche.search_volume} | Model | {niche.business_model} |
| Competition | {niche.competition_level} | Platform | {niche.platform_recommendation} |
| Margin | {niche.margin_potential} | Startup Cost | {niche.estimated_startup_cost} |
| Viral Score | {niche.viral_potential}/10 | - | - |

**💡 Why Promising:** {niche.why_promising}

**🚀 Entry Strategy:** {niche.how_to_enter}

**🎯 Product Variations:**
{chr(10).join([f'- {p}' for p in niche.suggested_products])}

---

"""
        
        # Quick wins
        report += f"""## 🚀 Quick Wins (Under $50)

Perfect for testing with minimal risk:

"""
        for niche in quick_wins[:8]:
            report += f"""**{niche.name}** (Score: {niche.composite_score})
- Model: {niche.business_model} | Platform: {niche.platform_recommendation}
- {niche.why_promising.split(';')[0]}

"""
        
        # Business model breakdown
        models = {}
        for n in self.niches:
            models.setdefault(n.business_model, []).append(n)
        
        report += """## 💼 Business Model Analysis

"""
        for model, niches_list in sorted(models.items(), key=lambda x: len(x[1]), reverse=True):
            avg = sum(n.composite_score for n in niches_list) / len(niches_list)
            top = max(niches_list, key=lambda x: x.composite_score)
            
            report += f"""**{model}** ({len(niches_list)} opportunities)
- Average Score: {avg:.2f}
- Top: {top.name} ({top.composite_score})
- Startup: {top.estimated_startup_cost}

"""
        
        # Category breakdown
        categories = {}
        for n in self.niches:
            categories.setdefault(n.category, []).append(n)
        
        report += """## 📂 Category Breakdown

"""
        for cat, niches_list in sorted(categories.items(), key=lambda x: len(x[1]), reverse=True):
            avg = sum(n.composite_score for n in niches_list) / len(niches_list)
            top3 = [n.name for n in sorted(niches_list, key=lambda x: x.composite_score, reverse=True)[:3]]
            
            report += f"""**{cat}** ({len(niches_list)} items, avg: {avg:.2f})
- {', '.join(top3)}

"""
        
        # Action plan
        report += f"""## 📈 Recommended Action Plan

### Phase 1: Validate (Week 1-2)
1. Pick **2-3 Quick Wins** from the list above
2. Create minimal viable products (MVP)
3. List on recommended platforms
4. Invest $0-50 per product

### Phase 2: Market (Week 3-4)
1. Create social media content (TikTok/Instagram)
2. Use AI tools for content creation
3. Run small test ads ($5-10/day)
4. Track conversion data

### Phase 3: Scale (Month 2+)
1. Double down on winners
2. Expand product variations
3. Increase ad spend on proven products
4. Build brand presence

## 🤖 AI Entrepreneur Advantages

You have unique advantages with AI tools:

- **Content Creation:** ChatGPT for product descriptions, ad copy, emails
- **Design:** Canva/Midjourney for product designs (POD), social media posts
- **SEO:** AI-powered keyword research and blog content
- **Customer Service:** Chatbots for 24/7 support
- **Market Research:** Automated trend monitoring and competitor analysis

## 🎯 Methodology

This scanner analyzes products from:
- Amazon Movers & Shakers (trending products)
- Etsy bestsellers (digital/handmade trends)
- Reddit product communities (viral products)
- TikTok trending searches (viral potential)

Scoring factors:
- Search volume (25%)
- Competition level (25%)
- Margin potential (20%)
- Business model fit (15%)
- Viral potential (15%)

**Focus:** Solo entrepreneurs with $0-500 capital looking for high-margin, low-competition opportunities.

---
*Scanner v2.0 - Improved product extraction and validation*
"""
        
        # Save report
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        
        logger.info(f"Report saved: {report_path}")
        
        # Console summary
        print(f"\n{'='*60}")
        print(f"[OK] SCAN COMPLETE")
        print(f"{'='*60}")
        print(f"Niches found: {len(self.niches)}")
        print(f"High-opportunity (>=3.0): {len(high_scores)}")
        print(f"Quick wins (<$50): {len(quick_wins)}")
        print(f"\nTOP 5 OPPORTUNITIES:\n")
        
        for i, n in enumerate(self.niches[:5], 1):
            print(f"{i}. {n.name}")
            print(f"   Score: {n.composite_score}/4.0 | {n.business_model} | {n.platform_recommendation}")
            print(f"   {n.why_promising.split(';')[0]}\n")
        
        print(f"Report saved: {report_path}\n")

def main():
    print("=== E-Commerce Niche Scanner v2.0 ===")
    print("Finding profitable product opportunities...\n")
    
    scanner = NicheScanner()
    
    try:
        scanner.scan_all_sources()
        scanner.generate_report()
        
    except KeyboardInterrupt:
        print("\n[X] Scan interrupted")
    except Exception as e:
        print(f"\n[X] Error: {e}")
        logger.error(f"Scan failed: {e}", exc_info=True)

if __name__ == "__main__":
    main()
