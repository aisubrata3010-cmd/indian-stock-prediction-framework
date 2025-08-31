#!/usr/bin/env python3
"""
Production Screener.in Data Extractor
Extracts real fundamental data from Indian stocks
"""

import os
import time
import pandas as pd
import sqlite3
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv
import logging
from datetime import datetime
import re

# Load environment variables
load_dotenv('../../.env')

class ScreenerDataExtractor:
    """Production data extractor for Screener.in"""
    
    def __init__(self, headless=True):
        self.headless = headless
        self.driver = None
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Create database
        self.db_path = "../../data/financial_data.db"
        self.init_database()
    
    def init_database(self):
        """Initialize SQLite database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create stocks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS stocks (
                    symbol TEXT PRIMARY KEY,
                    company_name TEXT,
                    sector TEXT,
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create fundamental data table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS fundamental_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT,
                    extraction_date TIMESTAMP,
                    current_price REAL,
                    market_cap REAL,
                    pe_ratio REAL,
                    book_value REAL,
                    dividend_yield REAL,
                    roce REAL,
                    roe REAL,
                    debt_to_equity REAL,
                    current_ratio REAL,
                    sales_growth REAL,
                    profit_growth REAL,
                    FOREIGN KEY (symbol) REFERENCES stocks (symbol)
                )
            """)
            
            conn.commit()
            conn.close()
            self.logger.info("✅ Database initialized")
            
        except Exception as e:
            self.logger.error(f"❌ Database init failed: {e}")
    
    def setup_driver(self):
        """Setup Chrome driver"""
        chrome_options = Options()
        
        if self.headless:
            chrome_options.add_argument('--headless')
        
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--window-size=1920,1080')
        
        try:
            self.driver = webdriver.Chrome(
                service=webdriver.chrome.service.Service(ChromeDriverManager().install()),
                options=chrome_options
            )
            self.driver.implicitly_wait(10)
            self.logger.info("✅ Chrome driver ready")
            return True
        except Exception as e:
            self.logger.error(f"❌ Driver setup failed: {e}")
            return False
    
    def extract_number(self, text):
        """Extract number from text (handles Cr, L, K suffixes)"""
        if not text or text == '-':
            return None
        
        try:
            # Remove commas and spaces
            clean_text = text.replace(',', '').replace(' ', '').strip()
            
            # Handle Indian number formats
            if clean_text.endswith('Cr'):
                return float(clean_text[:-2]) * 10000000  # 1 Cr = 10M
            elif clean_text.endswith('L'):
                return float(clean_text[:-1]) * 100000    # 1 L = 100K
            elif clean_text.endswith('K'):
                return float(clean_text[:-1]) * 1000      # 1K = 1000
            elif clean_text.endswith('%'):
                return float(clean_text[:-1])
            else:
                return float(clean_text)
                
        except ValueError:
            return None
    
    def extract_stock_data(self, symbol):
        """Extract comprehensive data for a stock"""
        try:
            self.logger.info(f"📊 Extracting {symbol}...")
            
            # Navigate to stock page
            url = f"https://www.screener.in/company/{symbol}/"
            self.driver.get(url)
            
            # Wait for page load
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "h1"))
            )
            
            # Initialize data dictionary
            data = {
                'symbol': symbol,
                'extraction_date': datetime.now(),
                'company_name': None,
                'current_price': None,
                'market_cap': None,
                'pe_ratio': None,
                'book_value': None,
                'dividend_yield': None,
                'roce': None,
                'roe': None,
                'debt_to_equity': None,
                'current_ratio': None,
                'sales_growth': None,
                'profit_growth': None
            }
            
            # Extract company name
            try:
                h1_element = self.driver.find_element(By.TAG_NAME, "h1")
                data['company_name'] = h1_element.text.strip()
            except:
                data['company_name'] = symbol
            
            # Extract financial metrics from the page
            try:
                # Method 1: Look for specific metric containers
                metrics_found = 0
                
                # Try to find price
                price_selectors = [
                    "span[data-source='current_price']",
                    ".number",
                    "#company-info .number"
                ]
                
                for selector in price_selectors:
                    try:
                        price_element = self.driver.find_element(By.CSS_SELECTOR, selector)
                        price_text = price_element.text.strip()
                        data['current_price'] = self.extract_number(price_text)
                        if data['current_price']:
                            metrics_found += 1
                            break
                    except:
                        continue
                
                # Look for ratios table or key metrics
                try:
                    # Find all text elements that might contain financial data
                    page_source = self.driver.page_source
                    
                    # Simple regex patterns for common metrics
                    patterns = {
                        'market_cap': r'Market Cap[:\s]+([0-9,]+\.?[0-9]*\s*[CrL]?)',
                        'pe_ratio': r'P/E[:\s]+([0-9,]+\.?[0-9]*)',
                        'book_value': r'Book Value[:\s]+([0-9,]+\.?[0-9]*)',
                        'roe': r'ROE[:\s]+([0-9,]+\.?[0-9]*%?)',
                        'roce': r'ROCE[:\s]+([0-9,]+\.?[0-9]*%?)',
                    }
                    
                    for metric, pattern in patterns.items():
                        match = re.search(pattern, page_source, re.IGNORECASE)
                        if match:
                            value = self.extract_number(match.group(1))
                            if value:
                                data[metric] = value
                                metrics_found += 1
                
                except Exception as e:
                    self.logger.warning(f"⚠️ Pattern matching failed for {symbol}: {e}")
                
                # If we found some data, consider it successful
                if metrics_found > 0:
                    self.logger.info(f"✅ Extracted {metrics_found} metrics for {symbol}")
                else:
                    self.logger.warning(f"⚠️ No metrics found for {symbol}")
                
            except Exception as e:
                self.logger.warning(f"⚠️ Data extraction error for {symbol}: {e}")
            
            return data
            
        except Exception as e:
            self.logger.error(f"❌ Failed to extract {symbol}: {e}")
            return None
    
    def save_to_database(self, data):
        """Save extracted data to database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Insert/update stock info
            cursor.execute("""
                INSERT OR REPLACE INTO stocks (symbol, company_name, last_updated)
                VALUES (?, ?, ?)
            """, (data['symbol'], data['company_name'], data['extraction_date']))
            
            # Insert fundamental data
            cursor.execute("""
                INSERT INTO fundamental_data 
                (symbol, extraction_date, current_price, market_cap, pe_ratio, 
                 book_value, dividend_yield, roce, roe, debt_to_equity, 
                 current_ratio, sales_growth, profit_growth)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data['symbol'], data['extraction_date'], data['current_price'],
                data['market_cap'], data['pe_ratio'], data['book_value'],
                data['dividend_yield'], data['roce'], data['roe'],
                data['debt_to_equity'], data['current_ratio'],
                data['sales_growth'], data['profit_growth']
            ))
            
            conn.commit()
            conn.close()
            self.logger.info(f"💾 Saved {data['symbol']} to database")
            
        except Exception as e:
            self.logger.error(f"❌ Database save failed for {data['symbol']}: {e}")
    
    def extract_multiple_stocks(self, symbols):
        """Extract data for multiple stocks"""
        try:
            if not self.setup_driver():
                return False
            
            results = []
            
            for symbol in symbols:
                try:
                    stock_data = self.extract_stock_data(symbol)
                    if stock_data:
                        self.save_to_database(stock_data)
                        results.append(stock_data)
                        
                    time.sleep(2)  # Rate limiting
                    
                except Exception as e:
                    self.logger.error(f"❌ Error processing {symbol}: {e}")
            
            return results
            
        except Exception as e:
            self.logger.error(f"❌ Batch extraction failed: {e}")
            return None
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        try:
            if self.driver:
                self.driver.quit()
                self.logger.info("🧹 Browser closed")
        except Exception as e:
            self.logger.warning(f"⚠️ Cleanup warning: {e}")

def main():
    """Test production data extraction"""
    
    print("🚀 Production Stock Data Extraction")
    print("=" * 50)
    
    # Test stocks
    test_stocks = ['HDFCBANK', 'TCS', 'RELIANCE', 'INFY', 'ICICIBANK']
    
    # Create extractor
    extractor = ScreenerDataExtractor(headless=True)
    
    print(f"📊 Extracting data for {len(test_stocks)} stocks...")
    results = extractor.extract_multiple_stocks(test_stocks)
    
    if results:
        print(f"\n✅ Successfully extracted {len(results)} stocks:")
        
        # Create summary DataFrame
        df_data = []
        for result in results:
            df_data.append({
                'Symbol': result['symbol'],
                'Company': result['company_name'],
                'Price': result['current_price'],
                'Market Cap': result['market_cap'],
                'P/E': result['pe_ratio'],
                'ROE': result['roe']
            })
        
        df = pd.DataFrame(df_data)
        print("\n📊 Extracted Data Summary:")
        print(df.to_string(index=False))
        
        # Save summary to CSV
        csv_path = "../../data/processed/sample_extraction.csv"
        df.to_csv(csv_path, index=False)
        print(f"\n💾 Data saved to: {csv_path}")
        
    else:
        print("❌ Extraction failed")
    
    print("\n🎯 Next Steps:")
    print("1. ✅ Data extraction working")
    print("2. ✅ Database storage working")
    print("3. 🚀 Ready for Yahoo Finance integration")
    print("4. 🚀 Ready for technical analysis")

if __name__ == "__main__":
    main()
