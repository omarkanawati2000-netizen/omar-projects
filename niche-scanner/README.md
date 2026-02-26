# 🔍 Niche Product Research Scanner

A Python-based tool that discovers low-competition, high-demand product niches perfect for solo entrepreneurs selling on Amazon, Shopify, and TikTok Shop.

## What It Does

The scanner automatically:

1. **🌐 Scrapes trending products** from multiple sources:
   - Amazon Movers & Shakers
   - Etsy Trending searches  
   - Reddit product communities (r/shutupandtakemymoney, r/BuyItForLife)
   - TikTok trending product hashtags

2. **📊 Analyzes each niche** for:
   - Search volume potential
   - Competition level
   - Profit margin estimates
   - Best platform recommendation
   - Viral potential score
   - Startup cost estimates

3. **📋 Generates ranked reports** with:
   - Top 10 opportunities with composite scores
   - Quick wins under $50 startup cost
   - Platform-specific breakdowns
   - Specific product suggestions

## Perfect For

- Solo entrepreneurs with AI skills
- Colorado Springs location (or anywhere!)
- Looking to generate revenue quickly
- Want data-driven niche selection
- Minimal startup capital ($50-1000)

## Installation

1. **Clone/Download** this repository to your local machine

2. **Install Python dependencies:**
   ```bash
   pip install requests beautifulsoup4 lxml
   ```
   
   Or create a virtual environment:
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Mac/Linux:
   source venv/bin/activate
   
   pip install requests beautifulsoup4 lxml
   ```

## Usage

### Basic Scan
```bash
cd niche-scanner
python scanner.py
```

### Demo Mode (Recommended First Run)
```bash
python demo_scanner.py
```
*Uses sample data to show full functionality without web scraping delays*

### Quick Test
```bash
python simple_test.py
```
*Verifies installation and basic functionality*

The scanner will:
- Take 5-15 minutes to complete
- Show progress in real-time
- Handle errors gracefully (if one source fails, others continue)
- Save results to `results/report_YYYY-MM-DD.md`

### What You Get

**Console Output:**
```
🔍 Starting Niche Product Research Scanner...
Finding low-competition, high-demand product niches...

Scraping Amazon Movers & Shakers...
Found 28 products from Amazon M&S
Scraping Etsy trending...
Found 15 products from Etsy Trending
...
🎯 TOP 5 OPPORTUNITIES:
1. LED Strip Lights (Score: 2.8, TikTok Shop)
2. Magnetic Phone Mount (Score: 2.7, Amazon)
3. Custom Pet Portrait (Score: 2.6, Shopify)
4. Fidget Stress Toy (Score: 2.5, Amazon)
5. Wireless Car Charger (Score: 2.4, TikTok Shop)

✅ Scan complete! Found 45 niches.
```

**Report File:** `results/report_2026-02-21.md`
- Detailed analysis of each opportunity
- Why each niche is promising
- Specific product suggestions
- Startup cost estimates
- Quick wins section

## Sample Report Output

```markdown
### 1. LED Strip Lights
**Score:** 2.8/3.0 | **Source:** Amazon M&S

- **Search Volume:** high
- **Competition:** medium  
- **Margin Potential:** 40-60%
- **Best Platform:** TikTok Shop
- **Viral Potential:** 8/10
- **Startup Cost:** $50-200

**Why It's Promising:** High search volume with visual appeal perfect for social media; AI tools can create compelling product videos and descriptions

**Suggested Products:**
- LED Strip Lights starter kit
- Premium LED Strip Lights  
- LED Strip Lights accessories
```

## Key Features

### 🤖 AI-Entrepreneur Focused
- Identifies niches where AI tools provide competitive advantage
- Considers digital/content opportunities (90%+ margins)
- Flags automation-friendly businesses

### 💰 Profit-First Analysis
- Margin estimates: Digital (90%+), Print-on-Demand (40-60%), Physical (20-40%)
- Startup cost categories: <$50, $50-200, $200-1000
- Platform recommendations based on fees and audience

### 📈 Data-Driven Scoring
Each niche gets a composite score based on:
- Search Volume (30% weight)
- Competition Level (30% weight)  
- Margin Potential (20% weight)
- Viral Potential (20% weight)

### 🛡️ Error Handling
- Continues if one source fails
- Respects rate limits with delays
- User-agent rotation to avoid blocks
- Graceful degradation

## Files Structure

```
niche-scanner/
├── scanner.py          # Main scanner script
├── README.md          # This file
└── results/           # Generated reports
    └── report_YYYY-MM-DD.md
```

## Customization

### Add New Sources
Extend the `sources` list in `scan_all_sources()`:

```python
sources = [
    ('Amazon M&S', self.scrape_amazon_movers_shakers),
    ('Your Source', self.your_scraper_function),
    # ...
]
```

### Adjust Scoring Weights
Modify `calculate_composite_score()` to change how niches are ranked:

```python
score += volume_scores.get(niche.search_volume, 1) * 0.3  # Volume weight
score += comp_scores.get(niche.competition_level, 1) * 0.3  # Competition weight
```

### Filter for Specific Platforms
Add platform filtering in the main loop or modify `recommend_platform()`.

## Troubleshooting

### Common Issues

**"No module named 'requests'"**
```bash
pip install requests beautifulsoup4
```

**"SSL Certificate Error"**
```bash
pip install --trusted-host pypi.org --trusted-host pypi.python.org requests beautifulsoup4
```

**Rate Limited/Blocked**
- The scanner includes delays and user-agent rotation
- If consistently blocked, increase delays in `safe_request()`
- Some sites may require more sophisticated techniques

**No Results Found**
- Web scraping can be fragile as sites change
- Check the log output for specific errors
- The scanner will continue with other sources

### Debugging

Enable verbose logging:
```python
logging.basicConfig(level=logging.DEBUG)
```

## Legal & Ethics

- Respects robots.txt and rate limits
- For research purposes only
- Don't overload servers with requests
- Check terms of service for each site
- Use data responsibly

## Next Steps

1. **Run the scanner** and review your first report
2. **Pick 2-3 top niches** that align with your skills
3. **Research deeper** on the suggested platforms
4. **Test with minimal investment** using Quick Wins
5. **Scale what works** and iterate

## Support

This is a research tool. For specific business advice:
- Join entrepreneur communities on Reddit/Discord
- Consult with e-commerce experts
- Test small before investing big

---

**Happy niche hunting! 🎯**

*Built for entrepreneurs who want data-driven opportunities without the guesswork.*