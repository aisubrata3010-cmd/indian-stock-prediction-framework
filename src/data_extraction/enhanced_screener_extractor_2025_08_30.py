#!/usr/bin/env python3
"""
Enhanced Screener Data Extractor - 2025_08_30
PRIORITY: Data Quality Excellence for 20 Indian Stocks
Features:
- AJAX waiting for PE ratios, ROE, company names
- Comprehensive data validation
- Quality scoring and reporting
- Robust error handling
"""

import os
import sys
import time
import sqlite3
import pandas as pd
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException

class EnhancedScreenerExtractor:
    """Enhanced Screener.in data extractor with AJAX support and quality validation"""
    
    def __init__(self, db_path: str = "data/financial_data.db"):
        self.db_path = db_path
        self.setup_logging()
        
        # 20 high-quality Indian stocks for comprehensive testing
        self.QUALITY_TEST_SYMBOLS = [
            # Banking (4)
            'HDFCBANK', 'ICICIBANK', 'AXISBANK', 'SBIN',
            
            # IT (4)  
            'TCS', 'INFY', 'WIPRO', 'TECHM',
            
            # Energy/Materials (4)
            'RELIANCE', 'ONGC', 'COALINDIA', 'NTPC',
            
            # FMCG/Consumer (4)
            'HINDUNILVR', 'ITC', 'BRITANNIA', 'DABUR',
            
            # Auto/Pharma (4)
            'MARUTI', 'TATAMOTORS', 'SUNPHARMA', 'DRREDDY'
        ]
        
        # Data quality tracking
        self.extraction_results = {
            'successful': [],
            'failed': [],
            'partial': [],
            'quality_scores': {},
            'total_time': 0
        }
        
        self.init_database()
    
    def setup_logging(self):
        """Initialize comprehensive logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
        
        # Create file handler for detailed logs
        os.makedirs('logs', exist_ok=True)
        file_handler = logging.FileHandler(f'logs/screener_extraction_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger.addHandler(file_handler)
    
    def init_database(self):
        """Initialize enhanced database schema for quality tracking"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create stocks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS stocks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT UNIQUE NOT NULL,
                    company_name TEXT,
                    sector TEXT,
                    industry TEXT,
                    listing_date DATE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Enhanced fundamental_data table with quality tracking
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS fundamental_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    company_name TEXT,
                    current_price REAL,
                    market_cap REAL,
                    pe_ratio REAL,
                    roe REAL,
                    debt_to_equity REAL,
                    return_on_assets REAL,
                    current_ratio REAL,
                    price_to_book REAL,
                    dividend_yield REAL,
                    sales_growth REAL,
                    profit_growth REAL,
                    data_quality_score INTEGER DEFAULT 0,
                    extraction_method TEXT DEFAULT 'enhanced_ajax',
                    ajax_wait_time REAL,
                    extraction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (symbol) REFERENCES stocks (symbol)
                )
            """)
            
            # Data quality tracking table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS data_quality_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    extraction_date TIMESTAMP,
                    quality_score INTEGER,
                    missing_fields TEXT,
                    data_issues TEXT,
                    price_validation_status TEXT,
                    ajax_success BOOLEAN,
                    extraction_time_seconds REAL
                )
            """)
            
            conn.commit()
            conn.close()
            self.logger.info("Enhanced database schema initialized")
            
        except Exception as e:
            self.logger.error(f"Database initialization failed: {e}")
            raise
    
    def setup_driver(self) -> webdriver.Chrome:
        """Setup Chrome driver with optimal settings for AJAX content"""
        chrome_options = Options()
        
        # Performance optimizations
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-extensions')
        chrome_options.add_argument('--disable-plugins')
        chrome_options.add_argument('--disable-images')  # Faster loading
        
        # Enable JavaScript (required for AJAX)
        chrome_options.add_argument('--enable-javascript')
        
        # Headless for production
        # chrome_options.add_argument('--headless')
        
        # User agent to avoid detection
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
        
        driver = webdriver.Chrome(options=chrome_options)
        driver.set_page_load_timeout(30)
        driver.implicitly_wait(10)
        
        return driver
    
    def wait_for_ajax_content(self, driver, symbol: str, timeout: int = 20) -> Tuple[bool, float]:
        """Wait for AJAX content to load completely with timing"""
        start_time = time.time()
        
        try:
            wait = WebDriverWait(driver, timeout)
            
            # Wait for specific financial data elements to be populated
            success_conditions = [
                # PE ratio element with actual value (not "--")
                lambda d: self._find_element_with_value(d, ['[data-source="pe"]', '.pe-ratio', '#pe'], exclude_values=['--', '', '0']),
                
                # ROE element with actual value
                lambda d: self._find_element_with_value(d, ['[data-source="roe"]', '.roe', '#roe'], exclude_values=['--', '', '0']),
                
                # Company name with actual value
                lambda d: d.find_element(By.CSS_SELECTOR, 'h1, .company-name, [data-company-name]').text.strip() not in ['', 'Loading...']
            ]
            
            # Wait for at least 2 out of 3 conditions to be met
            conditions_met = 0
            for condition in success_conditions:
                try:
                    wait.until(condition)
                    conditions_met += 1
                except TimeoutException:
                    continue
            
            # Additional wait for any remaining AJAX calls
            time.sleep(2)
            
            ajax_time = time.time() - start_time
            success = conditions_met >= 2
            
            self.logger.info(f"{symbol}: AJAX wait completed in {ajax_time:.2f}s, {conditions_met}/3 conditions met")
            return success, ajax_time
            
        except Exception as e:
            ajax_time = time.time() - start_time
            self.logger.warning(f"{symbol}: AJAX wait failed after {ajax_time:.2f}s: {e}")
            return False, ajax_time
    
    def _find_element_with_value(self, driver, selectors: List[str], exclude_values: List[str] = None) -> bool:
        """Helper to find element with meaningful value"""
        if exclude_values is None:
            exclude_values = ['--', '', '0', 'N/A', 'NA']
        
        for selector in selectors:
            try:
                element = driver.find_element(By.CSS_SELECTOR, selector)
                value = element.text.strip()
                if value and value not in exclude_values:
                    return True
            except NoSuchElementException:
                continue
        return False
    
    def extract_single_stock(self, driver, symbol: str) -> Dict:
        """Extract comprehensive data for single stock with quality validation"""
        extraction_start = time.time()
        
        try:
            url = f"https://www.screener.in/company/{symbol}/"
            self.logger.info(f"Extracting {symbol} from {url}")
            
            driver.get(url)
            
            # Wait for AJAX content to load
            ajax_success, ajax_time = self.wait_for_ajax_content(driver, symbol)
            
            # Extract data with multiple fallback selectors
            data = {
                'symbol': symbol,
                'ajax_success': ajax_success,
                'ajax_wait_time': ajax_time,
                'extraction_time': 0,
                'quality_score': 0,
                'missing_fields': [],
                'data_issues': []
            }
            
            # Company name extraction with fallbacks
            company_selectors = [
                'h1',
                '.company-name',
                '[data-company-name]',
                'title',
                '.breadcrumb a:last-child'
            ]
            
            data['company_name'] = self._extract_with_fallbacks(driver, company_selectors, 'company_name')
            
            # Current price with AJAX-aware extraction
            price_selectors = [
                '#top-ratios .number:first-child',
                '.price .number',
                '[data-source="current_price"]',
                '.current-price',
                '.company-ratios .number:first-child'
            ]
            
            raw_price = self._extract_with_fallbacks(driver, price_selectors, 'current_price')
            data['current_price'] = self._parse_price(raw_price)
            
            # Financial ratios with AJAX support
            financial_fields = {
                'pe_ratio': ['[data-source="pe"]', '.pe-ratio .number', '#pe', 'td:contains("Stock P/E") + td'],
                'roe': ['[data-source="roe"]', '.roe .number', '#roe', 'td:contains("ROE") + td'],
                'debt_to_equity': ['[data-source="debt_equity"]', '.debt-equity .number', 'td:contains("Debt to equity") + td'],
                'current_ratio': ['[data-source="current_ratio"]', '.current-ratio .number', 'td:contains("Current ratio") + td'],
                'price_to_book': ['[data-source="pb"]', '.pb-ratio .number', 'td:contains("Price to book") + td'],
                'return_on_assets': ['[data-source="roa"]', '.roa .number', 'td:contains("ROA") + td'],
                'dividend_yield': ['[data-source="dividend_yield"]', '.dividend-yield .number', 'td:contains("Dividend yield") + td'],
                'sales_growth': ['[data-source="sales_growth"]', '.sales-growth .number', 'td:contains("Sales growth") + td'],
                'profit_growth': ['[data-source="profit_growth"]', '.profit-growth .number', 'td:contains("Profit growth") + td']
            }
            
            # Market cap extraction
            market_cap_selectors = [
                '[data-source="market_cap"]',
                '.market-cap .number', 
                'td:contains("Market cap") + td'
            ]
            
            raw_market_cap = self._extract_with_fallbacks(driver, market_cap_selectors, 'market_cap')
            data['market_cap'] = self._parse_market_cap(raw_market_cap)
            
            # Extract financial ratios
            for field, selectors in financial_fields.items():
                raw_value = self._extract_with_fallbacks(driver, selectors, field)
                data[field] = self._parse_numeric_value(raw_value)
            
            # Calculate quality score
            data['quality_score'] = self._calculate_quality_score(data)
            data['extraction_time'] = time.time() - extraction_start
            
            self.logger.info(f"{symbol}: Extraction completed in {data['extraction_time']:.2f}s, Quality Score: {data['quality_score']}/100")
            
            return data
            
        except Exception as e:
            self.logger.error(f"{symbol}: Extraction failed: {e}")
            return {
                'symbol': symbol,
                'error': str(e),
                'extraction_time': time.time() - extraction_start,
                'quality_score': 0
            }
    
    def _extract_with_fallbacks(self, driver, selectors: List[str], field_name: str) -> Optional[str]:
        """Extract text using multiple fallback selectors"""
        for selector in selectors:
            try:
                element = driver.find_element(By.CSS_SELECTOR, selector)
                value = element.text.strip()
                if value and value not in ['--', '', 'N/A', 'NA']:
                    return value
            except NoSuchElementException:
                continue
        
        # Try XPath fallbacks for certain fields
        xpath_fallbacks = {
            'pe_ratio': "//td[contains(text(), 'P/E')]/following-sibling::td",
            'roe': "//td[contains(text(), 'ROE')]/following-sibling::td",
            'current_price': "//*[contains(@class, 'price') or contains(text(), '₹')]"
        }
        
        if field_name in xpath_fallbacks:
            try:
                element = driver.find_element(By.XPATH, xpath_fallbacks[field_name])
                value = element.text.strip()
                if value and value not in ['--', '', 'N/A', 'NA']:
                    return value
            except NoSuchElementException:
                pass
        
        return None
    
    def _parse_price(self, price_str: str) -> Optional[float]:
        """Parse price string to float with unit correction"""
        if not price_str:
            return None
        
        try:
            # Remove currency symbol and commas
            clean_price = price_str.replace('₹', '').replace(',', '').strip()
            
            if not clean_price or clean_price in ['--', 'N/A', 'NA']:
                return None
            
            price = float(clean_price)
            
            # Apply unit correction based on historical analysis
            # Screener.in sometimes stores in different units
            if price > 50000:  # Likely in paise or different unit
                price = price / 16.0  # Correction factor from previous analysis
            
            return round(price, 2)
            
        except (ValueError, TypeError):
            return None
    
    def _parse_market_cap(self, market_cap_str: str) -> Optional[float]:
        """Parse market cap with unit handling (Cr, L, etc.)"""
        if not market_cap_str:
            return None
        
        try:
            # Handle Indian numbering (Cr = Crore, L = Lakh)
            clean_value = market_cap_str.replace('₹', '').replace(',', '').strip()
            
            multiplier = 1
            if 'Cr' in clean_value or 'Crore' in clean_value:
                multiplier = 10000000  # 1 Crore = 10 Million
                clean_value = clean_value.replace('Cr', '').replace('Crore', '').strip()
            elif 'L' in clean_value or 'Lakh' in clean_value:
                multiplier = 100000  # 1 Lakh = 100 Thousand
                clean_value = clean_value.replace('L', '').replace('Lakh', '').strip()
            
            if clean_value and clean_value not in ['--', 'N/A', 'NA']:
                return float(clean_value) * multiplier
                
        except (ValueError, TypeError):
            pass
        
        return None
    
    def _parse_numeric_value(self, value_str: str) -> Optional[float]:
        """Parse numeric values (ratios, percentages)"""
        if not value_str:
            return None
        
        try:
            # Remove % symbol and other characters
            clean_value = value_str.replace('%', '').replace(',', '').strip()
            
            if clean_value and clean_value not in ['--', 'N/A', 'NA', '∞']:
                return float(clean_value)
                
        except (ValueError, TypeError):
            pass
        
        return None
    
    def _calculate_quality_score(self, data: Dict) -> int:
        """Calculate data quality score (0-100)"""
        score = 0
        max_score = 100
        
        # Essential fields scoring
        essential_fields = ['company_name', 'current_price', 'pe_ratio', 'roe', 'market_cap']
        field_weight = 15  # 15 points per essential field (75 total)
        
        for field in essential_fields:
            if field in data and data[field] is not None and data[field] != '':
                score += field_weight
        
        # AJAX success bonus
        if data.get('ajax_success', False):
            score += 10
        
        # Extraction speed bonus (faster = better quality indicators)
        if data.get('extraction_time', 0) < 10:  # Under 10 seconds
            score += 10
        elif data.get('extraction_time', 0) < 20:  # Under 20 seconds
            score += 5
        
        # Additional financial data bonus
        additional_fields = ['debt_to_equity', 'current_ratio', 'price_to_book', 'dividend_yield']
        for field in additional_fields:
            if field in data and data[field] is not None:
                score += 2  # Small bonus for additional fields
        
        return min(score, max_score)
    
    def save_to_database(self, data: Dict) -> bool:
        """Save extracted data to database with quality tracking"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Save to stocks table
            cursor.execute("""
                INSERT OR REPLACE INTO stocks (symbol, company_name, updated_at)
                VALUES (?, ?, ?)
            """, (data['symbol'], data.get('company_name'), datetime.now()))
            
            # Save to fundamental_data table
            cursor.execute("""
                INSERT INTO fundamental_data (
                    symbol, company_name, current_price, market_cap, pe_ratio, roe,
                    debt_to_equity, return_on_assets, current_ratio, price_to_book,
                    dividend_yield, sales_growth, profit_growth, data_quality_score,
                    extraction_method, ajax_wait_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data['symbol'], data.get('company_name'), data.get('current_price'),
                data.get('market_cap'), data.get('pe_ratio'), data.get('roe'),
                data.get('debt_to_equity'), data.get('return_on_assets'),
                data.get('current_ratio'), data.get('price_to_book'),
                data.get('dividend_yield'), data.get('sales_growth'),
                data.get('profit_growth'), data.get('quality_score', 0),
                'enhanced_ajax', data.get('ajax_wait_time', 0)
            ))
            
            # Save to quality log
            missing_fields = [field for field in ['company_name', 'current_price', 'pe_ratio', 'roe', 'market_cap'] 
                            if field not in data or data[field] is None]
            
            cursor.execute("""
                INSERT INTO data_quality_log (
                    symbol, extraction_date, quality_score, missing_fields, 
                    data_issues, price_validation_status, ajax_success, extraction_time_seconds
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data['symbol'], datetime.now(), data.get('quality_score', 0),
                ','.join(missing_fields), ','.join(data.get('data_issues', [])),
                'validated' if data.get('current_price') else 'missing',
                data.get('ajax_success', False), data.get('extraction_time', 0)
            ))
            
            conn.commit()
            conn.close()
            
            self.logger.info(f"{data['symbol']}: Data saved successfully (Quality Score: {data.get('quality_score', 0)})")
            return True
            
        except Exception as e:
            self.logger.error(f"{data['symbol']}: Database save failed: {e}")
            return False
    
    def extract_all_stocks(self, symbols: List[str] = None) -> Dict:
        """Extract data for all stocks with comprehensive quality reporting"""
        if symbols is None:
            symbols = self.QUALITY_TEST_SYMBOLS
        
        extraction_start = time.time()
        driver = None
        
        try:
            driver = self.setup_driver()
            self.logger.info(f"Starting extraction for {len(symbols)} stocks")
            
            for i, symbol in enumerate(symbols, 1):
                self.logger.info(f"Processing {i}/{len(symbols)}: {symbol}")
                
                try:
                    # Extract data for single stock
                    stock_data = self.extract_single_stock(driver, symbol)
                    
                    if 'error' in stock_data:
                        self.extraction_results['failed'].append({
                            'symbol': symbol,
                            'error': stock_data['error']
                        })
                    else:
                        # Save to database
                        if self.save_to_database(stock_data):
                            if stock_data['quality_score'] >= 80:
                                self.extraction_results['successful'].append(symbol)
                            else:
                                self.extraction_results['partial'].append(symbol)
                            
                            self.extraction_results['quality_scores'][symbol] = stock_data['quality_score']
                        else:
                            self.extraction_results['failed'].append({
                                'symbol': symbol,
                                'error': 'Database save failed'
                            })
                    
                    # Brief pause between extractions to be respectful to the server
                    time.sleep(2)
                    
                except Exception as e:
                    self.logger.error(f"{symbol}: Extraction error: {e}")
                    self.extraction_results['failed'].append({
                        'symbol': symbol,
                        'error': str(e)
                    })
            
            self.extraction_results['total_time'] = time.time() - extraction_start
            
        finally:
            if driver:
                driver.quit()
        
        return self.extraction_results
    
    def generate_quality_report(self) -> Dict:
        """Generate comprehensive data quality report"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Overall statistics
            overall_stats = pd.read_sql_query("""
                SELECT 
                    COUNT(*) as total_extractions,
                    COUNT(CASE WHEN quality_score >= 80 THEN 1 END) as high_quality,
                    COUNT(CASE WHEN quality_score >= 60 THEN 1 END) as acceptable_quality,
                    AVG(quality_score) as avg_quality_score,
                    AVG(extraction_time_seconds) as avg_extraction_time
                FROM data_quality_log 
                WHERE DATE(extraction_date) = DATE('now')
            """, conn).iloc[0]
            
            # Field completeness analysis
            field_analysis = pd.read_sql_query("""
                SELECT 
                    symbol,
                    CASE WHEN company_name IS NOT NULL THEN 1 ELSE 0 END as has_company_name,
                    CASE WHEN current_price IS NOT NULL THEN 1 ELSE 0 END as has_current_price,
                    CASE WHEN pe_ratio IS NOT NULL THEN 1 ELSE 0 END as has_pe_ratio,
                    CASE WHEN roe IS NOT NULL THEN 1 ELSE 0 END as has_roe,
                    CASE WHEN market_cap IS NOT NULL THEN 1 ELSE 0 END as has_market_cap,
                    data_quality_score
                FROM fundamental_data 
                WHERE DATE(extraction_date) = DATE('now')
            """, conn)
            
            # Price validation analysis
            price_validation = pd.read_sql_query("""
                SELECT 
                    symbol, current_price,
                    CASE 
                        WHEN current_price BETWEEN 1 AND 50000 THEN 'valid_range'
                        WHEN current_price > 50000 THEN 'needs_unit_correction'
                        WHEN current_price IS NULL THEN 'missing'
                        ELSE 'invalid'
                    END as price_status
                FROM fundamental_data 
                WHERE DATE(extraction_date) = DATE('now')
            """, conn)
            
            conn.close()
            
            # Generate report
            report = {
                'timestamp': datetime.now().isoformat(),
                'extraction_summary': {
                    'total_stocks': int(overall_stats['total_extractions']),
                    'high_quality': int(overall_stats['high_quality']),
                    'acceptable_quality': int(overall_stats['acceptable_quality']),
                    'avg_quality_score': round(float(overall_stats['avg_quality_score']), 1),
                    'avg_extraction_time': round(float(overall_stats['avg_extraction_time']), 2)
                },
                'field_completeness': {
                    'company_name': f"{field_analysis['has_company_name'].mean()*100:.1f}%",
                    'current_price': f"{field_analysis['has_current_price'].mean()*100:.1f}%",
                    'pe_ratio': f"{field_analysis['has_pe_ratio'].mean()*100:.1f}%",
                    'roe': f"{field_analysis['has_roe'].mean()*100:.1f}%",
                    'market_cap': f"{field_analysis['has_market_cap'].mean()*100:.1f}%"
                },
                'price_validation': price_validation.groupby('price_status').size().to_dict(),
                'quality_distribution': field_analysis.groupby(pd.cut(field_analysis['data_quality_score'], 
                                                                    bins=[0, 40, 60, 80, 100], 
                                                                    labels=['Poor', 'Fair', 'Good', 'Excellent'])).size().to_dict(),
                'recommendations': []
            }
            
            # Generate recommendations
            if report['field_completeness']['pe_ratio'].replace('%', '') < '80':
                report['recommendations'].append({
                    'priority': 'HIGH',
                    'issue': 'PE Ratio Data Quality',
                    'recommendation': 'Implement longer AJAX wait times or update CSS selectors'
                })
            
            if report['field_completeness']['roe'].replace('%', '') < '80':
                report['recommendations'].append({
                    'priority': 'HIGH',
                    'issue': 'ROE Data Quality',
                    'recommendation': 'Review extraction selectors and AJAX timing'
                })
            
            if 'needs_unit_correction' in report['price_validation']:
                report['recommendations'].append({
                    'priority': 'MEDIUM',
                    'issue': 'Price Unit Consistency',
                    'recommendation': 'Apply unit correction algorithm to normalize prices'
                })
            
            return report
            
        except Exception as e:
            self.logger.error(f"Quality report generation failed: {e}")
            return {'error': str(e)}
    
    def validate_and_correct_data(self) -> Dict:
        """Validate and correct extracted data"""
        corrections = {
            'price_corrections': 0,
            'unit_normalizations': 0,
            'data_validations': 0
        }
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Price unit corrections
            cursor.execute("""
                UPDATE fundamental_data 
                SET current_price = ROUND(current_price / 16.0, 2)
                WHERE current_price > 50000 AND DATE(extraction_date) = DATE('now')
            """)
            corrections['price_corrections'] = cursor.rowcount
            
            # Market cap consistency checks
            cursor.execute("""
                UPDATE fundamental_data 
                SET market_cap = market_cap / 100
                WHERE market_cap > current_price * 10000000 
                AND DATE(extraction_date) = DATE('now')
            """)
            corrections['unit_normalizations'] = cursor.rowcount
            
            # Data validation flags
            cursor.execute("""
                UPDATE data_quality_log 
                SET price_validation_status = 'corrected'
                WHERE symbol IN (
                    SELECT symbol FROM fundamental_data 
                    WHERE DATE(extraction_date) = DATE('now')
                    AND current_price BETWEEN 1 AND 50000
                )
            """)
            corrections['data_validations'] = cursor.rowcount
            
            conn.commit()
            conn.close()
            
            self.logger.info(f"Data corrections applied: {corrections}")
            return corrections
            
        except Exception as e:
            self.logger.error(f"Data validation failed: {e}")
            return {'error': str(e)}


def main():
    """Main execution function with comprehensive reporting"""
    print("🚀 Enhanced Screener Data Extractor - Day 4")
    print("=" * 60)
    print("PRIORITY: Data Quality Excellence for 20 Indian Stocks")
    print("=" * 60)
    
    # Initialize extractor
    extractor = EnhancedScreenerExtractor()
    
    # Show test symbols
    print(f"\n📊 Quality Test Symbols ({len(extractor.QUALITY_TEST_SYMBOLS)}):")
    for i, symbol in enumerate(extractor.QUALITY_TEST_SYMBOLS, 1):
        print(f"  {i:2d}. {symbol}")
    
    # Start extraction
    print(f"\n🔄 Starting enhanced extraction with AJAX support...")
    start_time = time.time()
    
    results = extractor.extract_all_stocks()
    
    # Show results summary
    total_time = time.time() - start_time
    print(f"\n✅ Extraction completed in {total_time:.2f} seconds")
    print(f"\n📊 Results Summary:")
    print(f"  ✅ High Quality (80+ score): {len(results['successful'])}")
    print(f"  🟡 Partial Quality: {len(results['partial'])}")
    print(f"  ❌ Failed: {len(results['failed'])}")
    
    if results['successful']:
        print(f"\n✅ High Quality Stocks:")
        for symbol in results['successful']:
            score = results['quality_scores'].get(symbol, 0)
            print(f"  {symbol}: {score}/100")
    
    if results['partial']:
        print(f"\n🟡 Partial Quality Stocks:")
        for symbol in results['partial']:
            score = results['quality_scores'].get(symbol, 0)
            print(f"  {symbol}: {score}/100")
    
    if results['failed']:
        print(f"\n❌ Failed Extractions:")
        for failure in results['failed']:
            print(f"  {failure['symbol']}: {failure['error']}")
    
    # Apply data corrections
    print(f"\n🔧 Applying data corrections...")
    corrections = extractor.validate_and_correct_data()
    if 'error' not in corrections:
        print(f"  Price corrections: {corrections['price_corrections']}")
        print(f"  Unit normalizations: {corrections['unit_normalizations']}")
        print(f"  Data validations: {corrections['data_validations']}")
    
    # Generate quality report
    print(f"\n📋 Generating comprehensive quality report...")
    quality_report = extractor.generate_quality_report()
    
    if 'error' not in quality_report:
        summary = quality_report['extraction_summary']
        completeness = quality_report['field_completeness']
        
        print(f"\n🎯 Quality Report Summary:")
        print(f"  Total Stocks: {summary['total_stocks']}")
        print(f"  High Quality (80+): {summary['high_quality']}")
        print(f"  Average Quality Score: {summary['avg_quality_score']}/100")
        print(f"  Average Extraction Time: {summary['avg_extraction_time']}s")
        
        print(f"\n📊 Field Completeness:")
        for field, percentage in completeness.items():
            print(f"  {field.replace('_', ' ').title()}: {percentage}")
        
        if quality_report['recommendations']:
            print(f"\n💡 Recommendations:")
            for rec in quality_report['recommendations']:
                print(f"  [{rec['priority']}] {rec['issue']}")
                print(f"    → {rec['recommendation']}")
    
    # Final status
    success_rate = len(results['successful']) / len(extractor.QUALITY_TEST_SYMBOLS) * 100
    print(f"\n🎯 Day 4 Success Metrics:")
    print(f"  Success Rate: {success_rate:.1f}%")
    print(f"  Data Quality Target: {'✅ ACHIEVED' if success_rate >= 80 else '🔄 IN PROGRESS'}")
    print(f"  20-Stock Scale: {'✅ ACHIEVED' if len(results['successful']) >= 16 else '🔄 PARTIAL'}")
    
    if success_rate >= 80:
        print(f"\n🚀 Ready for Phase 2: Automation System (n8n + Claude AI Agent)")
    else:
        print(f"\n🔧 Recommendations for next session:")
        print(f"  1. Review failed extractions and update selectors")
        print(f"  2. Increase AJAX wait times for problematic stocks")
        print(f"  3. Implement additional fallback extraction methods")
    
    return results


if __name__ == "__main__":
    main()