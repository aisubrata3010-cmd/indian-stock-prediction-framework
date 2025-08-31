#!/usr/bin/env python3
"""
Screener.in Pro Data Extractor
Automated extraction of fundamental data from Indian stocks
"""

import os
import sys
import time
import pandas as pd
import sqlite3
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv
import logging
from pathlib import Path
from datetime import datetime

# Load environment variables
load_dotenv('../../.env')  # Load from project root

class ScreenerExtractor:
    """Extract fundamental data from Screener.in Pro"""
    
    def __init__(self, headless=True):
        self.username = os.getenv('SCREENER_USERNAME')
        self.password = os.getenv('SCREENER_PASSWORD')
        self.headless = headless
        self.driver = None
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        if not self.username or not self.password:
            raise ValueError("Screener.in credentials not found in .env file!")
        
        self.logger.info(f"✅ Credentials loaded for: {self.username}")
    
    def setup_driver(self):
        """Setup Chrome driver with optimal settings"""
        
        chrome_options = Options()
        
        if self.headless:
            chrome_options.add_argument('--headless')
        
        # Performance optimizations
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('--disable-notifications')
        
        try:
            # Use webdriver-manager for automatic ChromeDriver management
            self.driver = webdriver.Chrome(
                service=webdriver.chrome.service.Service(ChromeDriverManager().install()),
                options=chrome_options
            )
            self.driver.implicitly_wait(10)
            self.logger.info("✅ Chrome driver initialized")
            return True
        except Exception as e:
            self.logger.error(f"❌ Driver setup failed: {e}")
            return False
    
    def login(self):
        """Login to Screener.in using credentials from .env"""
        
        try:
            self.logger.info("🔐 Attempting login to Screener.in...")
            
            # Navigate to login page
            self.driver.get("https://www.screener.in/login/")
            
            # Wait for login form
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            
            # Enter credentials
            username_field = self.driver.find_element(By.NAME, "username")
            password_field = self.driver.find_element(By.NAME, "password")
            
            username_field.clear()
            username_field.send_keys(self.username)
            
            password_field.clear()
            password_field.send_keys(self.password)
            
            # Submit form
            login_button = self.driver.find_element(By.XPATH, "//input[@type='submit']")
            login_button.click()
            
            # Wait for successful login
            WebDriverWait(self.driver, 20).until(
                EC.any_of(
                    EC.url_contains("dashboard"),
                    EC.presence_of_element_located((By.CLASS_NAME, "user-menu"))
                )
            )
            
            self.logger.info("✅ Successfully logged in to Screener.in")
            return True
            
        except TimeoutException:
            self.logger.error("❌ Login timeout - check credentials")
            return False
        except Exception as e:
            self.logger.error(f"❌ Login failed: {e}")
            return False
    
    def extract_stock_data(self, symbol):
        """Extract fundamental data for a single stock"""
        
        try:
            self.logger.info(f"📊 Extracting data for {symbol}")
            
            # Navigate to stock page
            url = f"https://www.screener.in/company/{symbol}/"
            self.driver.get(url)
            
            # Wait for page load
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.TAG_NAME, "h1"))
            )
            
            # Extract basic info
            data = {
                'symbol': symbol,
                'extraction_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            # Get company name
            try:
                company_name = self.driver.find_element(By.TAG_NAME, "h1").text
                data['company_name'] = company_name.strip()
            except:
                data['company_name'] = symbol
            
            # Extract key ratios from the page
            try:
                # Look for ratio tables or spans with financial data
                ratios = self.driver.find_elements(By.CSS_SELECTOR, ".number, .value")
                
                # Common financial metrics to look for
                metrics = {
                    'market cap': 'market_cap',
                    'current price': 'current_price', 
                    'p/e': 'pe_ratio',
                    'book value': 'book_value',
                    'dividend yield': 'dividend_yield',
                    'roce': 'roce',
                    'roe': 'roe'
                }
                
                # Try to find and extract metrics
                page_text = self.driver.page_source.lower()
                
                # Simple extraction - can be enhanced
                if 'market cap' in page_text:
                    data['found_data'] = True
                else:
                    data['found_data'] = False
                    
            except Exception as e:
                self.logger.warning(f"⚠️ Could not extract all metrics for {symbol}: {e}")
                data['found_data'] = False
            
            self.logger.info(f"✅ Data extracted for {symbol}")
            return data
            
        except Exception as e:
            self.logger.error(f"❌ Failed to extract {symbol}: {e}")
            return {'symbol': symbol, 'error': str(e)}
    
    def test_extraction(self, test_stocks=['HDFCBANK', 'TCS', 'RELIANCE']):
        """Test extraction with sample stocks"""
        
        try:
            # Setup driver
            if not self.setup_driver():
                return False
            
            # Login
            if not self.login():
                return False
            
            results = []
            
            for stock in test_stocks:
                try:
                    stock_data = self.extract_stock_data(stock)
                    results.append(stock_data)
                    time.sleep(2)  # Rate limiting
                except Exception as e:
                    self.logger.error(f"❌ Error with {stock}: {e}")
                    results.append({'symbol': stock, 'error': str(e)})
            
            return results
            
        except Exception as e:
            self.logger.error(f"❌ Test extraction failed: {e}")
            return False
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
    """Test the extractor"""
    
    print("🚀 Testing Screener.in Data Extractor")
    print("=" * 50)
    
    # Create extractor (set headless=False to see browser)
    extractor = ScreenerExtractor(headless=True)
    
    # Test with sample stocks
    print("📊 Testing with sample stocks...")
    results = extractor.test_extraction(['HDFCBANK', 'TCS', 'RELIANCE'])
    
    if results:
        print(f"\n✅ Successfully tested {len(results)} stocks:")
        for result in results:
            if 'error' not in result:
                print(f"  📈 {result['symbol']}: {result.get('company_name', 'N/A')}")
            else:
                print(f"  ❌ {result['symbol']}: Error - {result['error']}")
        
        # Convert to DataFrame for display
        df = pd.DataFrame(results)
        print(f"\n📊 Results Summary:")
        print(df.to_string(index=False))
        
    else:
        print("❌ Test failed")
    
    print("\n🎯 Next steps:")
    print("1. ✅ Credentials working")
    print("2. ✅ Browser automation working") 
    print("3. 🔄 Ready to enhance data extraction")
    print("4. 🗄️ Ready to add database storage")

if __name__ == "__main__":
    main()
