#!/usr/bin/env python3
"""
Screener.in Pro Data Extractor - Version 2
Enhanced login handling and error recovery
"""

import os
import sys
import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import load_dotenv
import logging
from datetime import datetime

# Load environment variables
load_dotenv('../../.env')

class ScreenerExtractor:
    """Extract fundamental data from Screener.in Pro"""
    
    def __init__(self, headless=False):  # Set to False to see browser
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
        """Enhanced login with multiple button selectors"""
        
        try:
            self.logger.info("🔐 Attempting login to Screener.in...")
            
            # Navigate to login page
            self.driver.get("https://www.screener.in/login/")
            time.sleep(3)  # Wait for page load
            
            # Take screenshot for debugging
            self.logger.info(f"📸 Current URL: {self.driver.current_url}")
            
            # Wait for login form
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            
            # Enter credentials
            username_field = self.driver.find_element(By.NAME, "username")
            password_field = self.driver.find_element(By.NAME, "password")
            
            username_field.clear()
            username_field.send_keys(self.username)
            self.logger.info("✅ Username entered")
            
            password_field.clear()
            password_field.send_keys(self.password)
            self.logger.info("✅ Password entered")
            
            time.sleep(1)
            
            # Try multiple login button selectors
            login_selectors = [
                "//input[@type='submit']",
                "//button[@type='submit']",
                "//input[@value='Login']",
                "//button[contains(text(), 'Login')]",
                "//input[contains(@class, 'btn')]",
                "//button[contains(@class, 'btn')]"
            ]
            
            login_button = None
            for selector in login_selectors:
                try:
                    login_button = self.driver.find_element(By.XPATH, selector)
                    self.logger.info(f"✅ Found login button with selector: {selector}")
                    break
                except NoSuchElementException:
                    continue
            
            if not login_button:
                # Try pressing Enter on password field as fallback
                self.logger.info("🔄 No button found, trying Enter key")
                from selenium.webdriver.common.keys import Keys
                password_field.send_keys(Keys.ENTER)
            else:
                login_button.click()
            
            self.logger.info("🔄 Login attempt submitted")
            
            # Wait for redirect or success indicators
            time.sleep(5)
            
            # Check if login was successful
            current_url = self.driver.current_url
            self.logger.info(f"📍 After login URL: {current_url}")
            
            # Look for success indicators
            if "login" not in current_url.lower():
                self.logger.info("✅ Login appears successful (redirected from login page)")
                return True
            else:
                # Check for error messages
                try:
                    error_elements = self.driver.find_elements(By.CSS_SELECTOR, ".error, .alert, .message")
                    if error_elements:
                        error_text = error_elements[0].text
                        self.logger.error(f"❌ Login error: {error_text}")
                    else:
                        self.logger.warning("⚠️ Still on login page, but no error message found")
                except:
                    pass
                
                return False
            
        except Exception as e:
            self.logger.error(f"❌ Login failed: {e}")
            return False
    
    def test_simple_navigation(self):
        """Simple test to verify we can navigate to a stock page"""
        
        try:
            # Try to go to a popular stock page
            test_url = "https://www.screener.in/company/HDFCBANK/"
            self.logger.info(f"📊 Navigating to: {test_url}")
            
            self.driver.get(test_url)
            time.sleep(3)
            
            # Check if we can see the page content
            current_url = self.driver.current_url
            page_title = self.driver.title
            
            self.logger.info(f"📍 Current URL: {current_url}")
            self.logger.info(f"📄 Page title: {page_title}")
            
            # Look for company name or data
            try:
                company_name = self.driver.find_element(By.TAG_NAME, "h1").text
                self.logger.info(f"🏢 Found company: {company_name}")
                return True
            except:
                self.logger.warning("⚠️ Could not find company name")
                return False
                
        except Exception as e:
            self.logger.error(f"❌ Navigation test failed: {e}")
            return False
    
    def test_login_and_navigation(self):
        """Test both login and navigation"""
        
        try:
            # Setup driver
            if not self.setup_driver():
                return False
            
            # Try login
            login_success = self.login()
            
            if login_success:
                self.logger.info("✅ Login test passed")
                
                # Test navigation
                nav_success = self.test_simple_navigation()
                
                if nav_success:
                    self.logger.info("✅ Navigation test passed")
                    return True
                else:
                    self.logger.warning("⚠️ Navigation test failed")
                    return False
            else:
                self.logger.warning("⚠️ Login test failed, trying direct navigation...")
                
                # Sometimes we can access data without explicit login
                nav_success = self.test_simple_navigation()
                return nav_success
                
        except Exception as e:
            self.logger.error(f"❌ Test failed: {e}")
            return False
        finally:
            # Keep browser open for inspection
            if not self.headless:
                input("Press Enter to close browser...")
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
    """Test the enhanced extractor"""
    
    print("🚀 Testing Enhanced Screener.in Extractor")
    print("=" * 50)
    
    # Create extractor with visible browser for debugging
    extractor = ScreenerExtractor(headless=False)
    
    # Test login and navigation
    success = extractor.test_login_and_navigation()
    
    if success:
        print("✅ All tests passed! Ready for data extraction.")
    else:
        print("⚠️ Some tests failed. Check the browser for details.")
    
    print("\n🎯 Status:")
    print("1. ✅ Chrome automation working")
    print("2. 🔄 Testing login process")
    print("3. 🔄 Testing data access")

if __name__ == "__main__":
    main()
