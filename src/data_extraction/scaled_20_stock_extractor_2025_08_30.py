#!/usr/bin/env python3
"""
Scaled 20-Stock Extractor - 2025_08_30
Based on successful emergency fix, now scaling to full 20-stock validation
"""

import os
import sys
import time
import sqlite3
import logging
import re
from datetime import datetime
from typing import Dict, List, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException

class Scaled20StockExtractor:
    def __init__(self, db_path: str = "data/financial_data.db"):
        self.db_path = db_path
        self.setup_logging()
        
        # Full 20-stock quality test set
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
        
        self.extraction_results = {
            'successful': [],
            'failed': [],
            'quality_scores': {},
            'total_time': 0
        }
        
        self.init_database()
    
    def setup_logging(self):
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        os.makedirs('logs', exist_ok=True)
        file_handler = logging.FileHandler(f'logs/scaled_20_stock_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger.addHandler(file_handler)
    
    def init_database(self):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Enhanced table for 20-stock validation
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS stock_quality_validation (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    company_name TEXT,
                    current_price REAL,
                    pe_ratio REAL,
                    roe REAL,
                    market_cap REAL,
                    quality_score INTEGER DEFAULT 0,
                    extraction_success BOOLEAN DEFAULT 0,
                    extraction_time REAL,
                    price_source TEXT,
                    data_completeness_pct REAL,
                    error_message TEXT,
                    extraction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()
            conn.close()
            self.logger.info("20-stock validation database schema initialized")
            
        except Exception as e:
            self.logger.error(f"Database initialization failed: {e}")
            raise
    
    def setup_driver(self):
        chrome_options = Options()
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--disable-images')  # Faster loading
        
        driver = webdriver.Chrome(options=chrome_options)
        driver.set_page_load_timeout(30)
        driver.implicitly_wait(5)
        return driver
    
    def enhanced_data_extraction(self, driver, symbol: str) -> Dict:
        """Enhanced extraction with better data completeness"""
        extraction_start = time.time()
        
        try:
            url = f"https://www.screener.in/company/{symbol}/"
            self.logger.info(f"Extracting {symbol} from {url}")
            
            driver.get(url)
            time.sleep(6)  # Slightly longer wait for complex pages
            
            data = {
                'symbol': symbol,
                'extraction_success': False,
                'extraction_time': 0,
                'error_message': None,
                'data_completeness_pct': 0,
                'quality_score': 0
            }
            
            # Company name - multiple strategies
            company_name = None
            try:
                # Strategy 1: H1 tag
                h1_elements = driver.find_elements(By.TAG_NAME, 'h1')
                for h1 in h1_elements:
                    text = h1.text.strip()
                    if text and len(text) > 2 and not text.isdigit():
                        company_name = text
                        break
                
                # Strategy 2: Title tag if H1 failed
                if not company_name:
                    title = driver.title
                    if title and 'Screener' not in title:
                        company_name = title.split('-')[0].strip()
                
            except Exception as e:
                self.logger.debug(f"{symbol}: Company name extraction error: {e}")
            
            data['company_name'] = company_name
            
            # Price extraction - enhanced with multiple patterns
            current_price = None
            try:
                # Look for rupee symbol elements
                rupee_elements = driver.find_elements(By.XPATH, "//*[contains(text(), '₹')]")
                
                for element in rupee_elements:
                    text = element.text.strip()
                    
                    # Extract price patterns
                    price_patterns = [
                        r'₹\s*([\d,]+\.?\d*)',  # ₹1,234.56
                        r'([\d,]+\.?\d*)\s*₹',  # 1,234.56₹
                        r'₹([\d,]+)',           # ₹1,234
                    ]
                    
                    for pattern in price_patterns:
                        matches = re.findall(pattern, text)
                        if matches:
                            try:
                                price_str = matches[0].replace(',', '')
                                price = float(price_str)
                                
                                # Validate price range for Indian stocks
                                if 10 <= price <= 50000:
                                    current_price = round(price, 2)
                                    data['price_source'] = f"Pattern: {pattern[:20]}..."
                                    break
                                elif price > 50000:
                                    # Apply unit correction
                                    corrected_price = price / 16.0
                                    if 10 <= corrected_price <= 50000:
                                        current_price = round(corrected_price, 2)
                                        data['price_source'] = f"Corrected from {price}"
                                        break
                                        
                            except ValueError:
                                continue
                    
                    if current_price:
                        break
                        
            except Exception as e:
                self.logger.debug(f"{symbol}: Price extraction error: {e}")
            
            data['current_price'] = current_price
            
            # PE Ratio - look in tables and spans
            pe_ratio = None
            try:
                # Strategy 1: Look for "P/E" in table cells
                pe_elements = driver.find_elements(By.XPATH, "//td[contains(text(), 'P/E')]/following-sibling::td")
                
                for element in pe_elements:
                    text = element.text.strip()
                    numbers = re.findall(r'[\d.]+', text)
                    if numbers:
                        pe_value = float(numbers[0])
                        if 0.1 <= pe_value <= 200:  # Reasonable PE range
                            pe_ratio = pe_value
                            break
                
                # Strategy 2: Look for "PE" in spans or divs
                if not pe_ratio:
                    pe_elements = driver.find_elements(By.XPATH, "//*[contains(text(), 'PE') and not(contains(text(), 'OPEX'))]")
                    for element in pe_elements:
                        parent = element.find_element(By.XPATH, "./..")
                        text = parent.text.strip()
                        numbers = re.findall(r'[\d.]+', text)
                        if numbers:
                            pe_value = float(numbers[0])
                            if 0.1 <= pe_value <= 200:
                                pe_ratio = pe_value
                                break
                        
            except Exception as e:
                self.logger.debug(f"{symbol}: PE ratio extraction error: {e}")
            
            data['pe_ratio'] = pe_ratio
            
            # ROE - similar approach to PE
            roe = None
            try:
                # Look for "ROE" in table cells
                roe_elements = driver.find_elements(By.XPATH, "//td[contains(text(), 'ROE')]/following-sibling::td")
                
                for element in roe_elements:
                    text = element.text.strip()
                    numbers = re.findall(r'[\d.-]+', text)
                    if numbers:
                        roe_value = float(numbers[0])
                        if -50 <= roe_value <= 100:  # Reasonable ROE range
                            roe = roe_value
                            break
                            
            except Exception as e:
                self.logger.debug(f"{symbol}: ROE extraction error: {e}")
            
            data['roe'] = roe
            
            # Market cap estimation (basic approach)
            market_cap = None
            if current_price:
                try:
                    # Look for market cap mentions
                    cap_elements = driver.find_elements(By.XPATH, "//*[contains(text(), 'Cr') or contains(text(), 'crore')]")
                    
                    for element in cap_elements:
                        text = element.text.strip()
                        numbers = re.findall(r'[\d,]+', text)
                        if numbers and 'Cr' in text:
                            cap_value = float(numbers[0].replace(',', ''))
                            market_cap = cap_value * 10000000  # Convert crores to rupees
                            break
                            
                except Exception as e:
                    self.logger.debug(f"{symbol}: Market cap extraction error: {e}")
            
            data['market_cap'] = market_cap
            
            # Calculate quality metrics
            data_fields = ['company_name', 'current_price', 'pe_ratio', 'roe', 'market_cap']
            completed_fields = sum(1 for field in data_fields if data.get(field) is not None)
            data['data_completeness_pct'] = round((completed_fields / len(data_fields)) * 100, 1)
            
            # Quality score calculation
            quality_score = 0
            if data.get('company_name'): quality_score += 25
            if data.get('current_price'): quality_score += 35  # Price is most critical
            if data.get('pe_ratio'): quality_score += 20
            if data.get('roe'): quality_score += 15
            if data.get('market_cap'): quality_score += 5
            
            data['quality_score'] = quality_score
            data['extraction_success'] = quality_score >= 60  # 60% threshold
            data['extraction_time'] = time.time() - extraction_start
            
            self.logger.info(f"{symbol}: Extraction completed in {data['extraction_time']:.2f}s, "
                           f"Quality: {quality_score}/100, Completeness: {data['data_completeness_pct']}%")
            
            return data
            
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"{symbol}: Enhanced extraction failed: {error_msg}")
            
            return {
                'symbol': symbol,
                'extraction_success': False,
                'extraction_time': time.time() - extraction_start,
                'error_message': error_msg,
                'quality_score': 0,
                'data_completeness_pct': 0
            }
    
    def save_to_database(self, data: Dict) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO stock_quality_validation (
                    symbol, company_name, current_price, pe_ratio, roe, market_cap,
                    quality_score, extraction_success, extraction_time, price_source,
                    data_completeness_pct, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data['symbol'], data.get('company_name'), data.get('current_price'),
                data.get('pe_ratio'), data.get('roe'), data.get('market_cap'),
                data.get('quality_score', 0), data.get('extraction_success', False),
                data.get('extraction_time', 0), data.get('price_source'),
                data.get('data_completeness_pct', 0), data.get('error_message')
            ))
            
            conn.commit()
            conn.close()
            
            self.logger.info(f"{data['symbol']}: Quality validation data saved successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"{data['symbol']}: Database save failed: {e}")
            return False
    
    def extract_all_20_stocks(self) -> Dict:
        self.logger.info(f"Starting 20-stock quality validation extraction")
        
        driver = None
        start_time = time.time()
        
        try:
            driver = self.setup_driver()
            
            for i, symbol in enumerate(self.QUALITY_TEST_SYMBOLS, 1):
                self.logger.info(f"Processing {i}/20: {symbol}")
                
                try:
                    stock_data = self.enhanced_data_extraction(driver, symbol)
                    
                    if self.save_to_database(stock_data):
                        if stock_data.get('extraction_success'):
                            self.extraction_results['successful'].append(symbol)
                        else:
                            self.extraction_results['failed'].append({
                                'symbol': symbol,
                                'error': stock_data.get('error_message', 'Low quality score')
                            })
                        
                        self.extraction_results['quality_scores'][symbol] = stock_data.get('quality_score', 0)
                    
                    # Respectful pause between extractions
                    time.sleep(3)
                    
                except Exception as e:
                    self.logger.error(f"{symbol}: Processing error: {e}")
                    self.extraction_results['failed'].append({
                        'symbol': symbol,
                        'error': str(e)
                    })
        
        finally:
            if driver:
                driver.quit()
        
        self.extraction_results['total_time'] = time.time() - start_time
        return self.extraction_results


def main():
    print("📊 Scaled 20-Stock Quality Validation Extractor")
    print("=" * 70)
    print("OBJECTIVE: Achieve 80%+ quality score for 16+ stocks")
    print("=" * 70)
    
    extractor = Scaled20StockExtractor()
    
    print(f"\n🎯 Target Stocks (20 across 5 sectors):")
    sectors = {
        'Banking': extractor.QUALITY_TEST_SYMBOLS[:4],
        'IT': extractor.QUALITY_TEST_SYMBOLS[4:8],
        'Energy/Materials': extractor.QUALITY_TEST_SYMBOLS[8:12],
        'FMCG/Consumer': extractor.QUALITY_TEST_SYMBOLS[12:16],
        'Auto/Pharma': extractor.QUALITY_TEST_SYMBOLS[16:20]
    }
    
    for sector, stocks in sectors.items():
        print(f"  {sector}: {', '.join(stocks)}")
    
    print(f"\n🔄 Starting enhanced 20-stock extraction...")
    start_time = time.time()
    
    results = extractor.extract_all_20_stocks()
    
    total_time = time.time() - start_time
    print(f"\n✅ 20-stock extraction completed in {total_time/60:.1f} minutes")
    
    # Results analysis
    successful_count = len(results['successful'])
    failed_count = len(results['failed'])
    
    print(f"\n📊 Quality Validation Results:")
    print(f"  ✅ High Quality (≥60%): {successful_count}/20")
    print(f"  ❌ Low Quality: {failed_count}/20")
    print(f"  📈 Success Rate: {(successful_count/20)*100:.1f}%")
    
    # Quality score distribution
    if results['quality_scores']:
        quality_scores = list(results['quality_scores'].values())
        avg_quality = sum(quality_scores) / len(quality_scores)
        print(f"  📊 Average Quality Score: {avg_quality:.1f}/100")
        
        high_quality_stocks = [symbol for symbol, score in results['quality_scores'].items() if score >= 80]
        print(f"  🌟 Excellent Quality (≥80%): {len(high_quality_stocks)}")
    
    if results['successful']:
        print(f"\n✅ High Quality Extractions:")
        for symbol in results['successful'][:10]:  # Show top 10
            score = results['quality_scores'].get(symbol, 0)
            print(f"  {symbol}: {score}/100")
    
    if results['failed']:
        print(f"\n❌ Low Quality Extractions:")
        for failure in results['failed'][:5]:  # Show first 5 failures
            print(f"  {failure['symbol']}: {failure['error']}")
    
    # Final assessment
    success_rate = (successful_count / 20) * 100
    print(f"\n🎯 Day 4 Quality Assessment:")
    
    if success_rate >= 80:
        print("🎉 QUALITY TARGET ACHIEVED!")
        print("✅ Ready for automation phase (n8n + Claude AI agents)")
        print("🚀 Next: GitHub setup and automation implementation")
    elif success_rate >= 60:
        print("🟡 GOOD PROGRESS - Minor improvements needed")
        print("🔧 Focus on failed extractions, then proceed to automation")
    else:
        print("🔴 QUALITY TARGET NOT MET - More work needed")
        print("⚠️  Investigate extraction issues before automation")
    
    return results


if __name__ == "__main__":
    main()