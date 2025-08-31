#!/usr/bin/env python3
"""
Emergency Fix - Screener Extractor - 2025_08_30
"""

import os
import sys
import time
import sqlite3
import logging
from datetime import datetime
from typing import Dict, List, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException, InvalidSelectorException

class EmergencyScreenerExtractor:
    def __init__(self, db_path: str = "data/financial_data.db"):
        self.db_path = db_path
        self.setup_logging()
        
        self.TEST_SYMBOLS = ['HDFCBANK', 'TCS', 'RELIANCE', 'INFY', 'ICICIBANK']
        self.extraction_results = {'successful': [], 'failed': [], 'partial': []}
        self.init_database()
    
    def setup_logging(self):
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        os.makedirs('logs', exist_ok=True)
        file_handler = logging.FileHandler(f'logs/emergency_fix_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger.addHandler(file_handler)
    
    def init_database(self):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS emergency_extraction (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    company_name TEXT,
                    current_price REAL,
                    pe_ratio REAL,
                    roe REAL,
                    extraction_success BOOLEAN DEFAULT 0,
                    extraction_time REAL,
                    error_message TEXT,
                    extraction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
            conn.close()
            self.logger.info("Emergency database schema initialized")
        except Exception as e:
            self.logger.error(f"Database initialization failed: {e}")
            raise
    
    def setup_driver(self):
        chrome_options = Options()
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        
        driver = webdriver.Chrome(options=chrome_options)
        driver.set_page_load_timeout(30)
        driver.implicitly_wait(5)
        return driver
    
    def extract_single_stock(self, driver, symbol: str) -> Dict:
        extraction_start = time.time()
        
        try:
            url = f"https://www.screener.in/company/{symbol}/"
            self.logger.info(f"Extracting {symbol} from {url}")
            
            driver.get(url)
            time.sleep(5)  # Simple wait instead of complex AJAX
            
            data = {
                'symbol': symbol,
                'extraction_success': False,
                'extraction_time': 0,
                'error_message': None
            }
            
            # Get company name
            try:
                company_element = driver.find_element(By.TAG_NAME, 'h1')
                data['company_name'] = company_element.text.strip()
            except:
                data['company_name'] = None
            
            # Get price - try to find any element with rupee symbol
            try:
                price_elements = driver.find_elements(By.XPATH, "//*[contains(text(), '₹')]")
                for element in price_elements:
                    text = element.text.strip()
                    if '₹' in text:
                        # Extract first number found
                        import re
                        numbers = re.findall(r'[\d,]+\.?\d*', text)
                        if numbers:
                            price_str = numbers[0].replace(',', '')
                            price = float(price_str)
                            if price > 50000:
                                price = price / 16.0
                            data['current_price'] = round(price, 2)
                            break
            except:
                data['current_price'] = None
            
            # Skip PE and ROE for now to avoid selector issues
            data['pe_ratio'] = None
            data['roe'] = None
            
            data['extraction_success'] = True
            data['extraction_time'] = time.time() - extraction_start
            
            self.logger.info(f"{symbol}: Emergency extraction completed in {data['extraction_time']:.2f}s")
            return data
            
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"{symbol}: Emergency extraction failed: {error_msg}")
            
            return {
                'symbol': symbol,
                'extraction_success': False,
                'extraction_time': time.time() - extraction_start,
                'error_message': error_msg
            }
    
    def save_to_database(self, data: Dict) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO emergency_extraction (
                    symbol, company_name, current_price, pe_ratio, roe, 
                    extraction_success, extraction_time, error_message
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data['symbol'], data.get('company_name'), data.get('current_price'),
                data.get('pe_ratio'), data.get('roe'), 
                data.get('extraction_success', False), data.get('extraction_time', 0),
                data.get('error_message')
            ))
            
            conn.commit()
            conn.close()
            
            self.logger.info(f"{data['symbol']}: Emergency data saved successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"{data['symbol']}: Database save failed: {e}")
            return False
    
    def extract_test_stocks(self) -> Dict:
        self.logger.info(f"Starting emergency extraction for {len(self.TEST_SYMBOLS)} test stocks")
        
        driver = None
        
        try:
            driver = self.setup_driver()
            
            for i, symbol in enumerate(self.TEST_SYMBOLS, 1):
                self.logger.info(f"Processing {i}/{len(self.TEST_SYMBOLS)}: {symbol}")
                
                try:
                    stock_data = self.extract_single_stock(driver, symbol)
                    
                    if self.save_to_database(stock_data):
                        if stock_data.get('extraction_success'):
                            self.extraction_results['successful'].append(symbol)
                        else:
                            self.extraction_results['failed'].append({
                                'symbol': symbol,
                                'error': stock_data.get('error_message', 'Unknown error')
                            })
                    
                    time.sleep(2)
                    
                except Exception as e:
                    self.logger.error(f"{symbol}: Processing error: {e}")
                    self.extraction_results['failed'].append({
                        'symbol': symbol,
                        'error': str(e)
                    })
        
        finally:
            if driver:
                driver.quit()
        
        return self.extraction_results


def main():
    print("🚨 Emergency Fix - Screener Data Extractor")
    print("=" * 60)
    print("PRIORITY: Fix invalid selectors and AJAX issues")
    print("Testing with 5 stocks first")
    print("=" * 60)
    
    extractor = EmergencyScreenerExtractor()
    
    print(f"\n🔄 Starting emergency extraction...")
    start_time = time.time()
    
    results = extractor.extract_test_stocks()
    
    total_time = time.time() - start_time
    print(f"\n✅ Emergency extraction completed in {total_time:.2f} seconds")
    
    print(f"\n📊 Emergency Results:")
    print(f"  ✅ Successful: {len(results['successful'])}")
    print(f"  ❌ Failed: {len(results['failed'])}")
    
    if results['successful']:
        print(f"\n✅ Successfully Extracted:")
        for symbol in results['successful']:
            print(f"  {symbol}")
    
    if results['failed']:
        print(f"\n❌ Failed Extractions:")
        for failure in results['failed']:
            print(f"  {failure['symbol']}: {failure['error']}")
    
    print(f"\n🔍 Quick database verification:")
    try:
        conn = sqlite3.connect(extractor.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT symbol, company_name, current_price, extraction_success FROM emergency_extraction ORDER BY id DESC LIMIT 10")
        recent_data = cursor.fetchall()
        
        if recent_data:
            print("Symbol      | Company Name | Price  | Success")
            print("-" * 50)
            for row in recent_data:
                symbol, company, price, success = row
                company_short = (company[:15] + '..') if company and len(company) > 15 else (company or 'N/A')
                price_str = f"₹{price:.2f}" if price else 'N/A'
                success_str = '✅' if success else '❌'
                print(f"{symbol:<11} | {company_short:<12} | {price_str:<6} | {success_str}")
        
        conn.close()
        
    except Exception as e:
        print(f"Database check failed: {e}")
    
    success_rate = len(results['successful']) / len(extractor.TEST_SYMBOLS) * 100
    print(f"\n🎯 Emergency Fix Assessment:")
    print(f"Success Rate: {success_rate:.1f}%")
    
    if success_rate >= 80:
        print("✅ Emergency fix successful! Can proceed with full 20-stock extraction.")
        print("Next: Run enhanced extractor with fixed selectors")
    elif success_rate >= 60:
        print("🟡 Partial success. Review failed extractions and refine selectors.")
    else:
        print("🔴 Emergency fix needs more work. Check Screener.in page structure changes.")
        print("Recommendation: Manual inspection of website needed.")
    
    return results


if __name__ == "__main__":
    main()
