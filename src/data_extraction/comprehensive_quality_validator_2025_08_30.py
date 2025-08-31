#!/usr/bin/env python3
"""
Comprehensive Data Quality Validator - 2025_08_30
Advanced validation system for 20-stock quality excellence
Features:
- Multi-source data validation
- Historical completeness analysis
- Price accuracy cross-validation
- Quality scoring and reporting
- Automated correction suggestions
"""

import sqlite3
import pandas as pd
import yfinance as yf
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import json
import os
from dataclasses import dataclass

@dataclass
class QualityMetrics:
    completeness_score: float
    accuracy_score: float
    consistency_score: float
    timeliness_score: float
    overall_score: float
    issues: List[str]
    recommendations: List[str]

class ComprehensiveQualityValidator:
    """Advanced data quality validation for Indian stock data"""
    
    def __init__(self, db_path: str = "data/financial_data.db"):
        self.db_path = db_path
        self.setup_logging()
        
        # Quality thresholds
        self.QUALITY_THRESHOLDS = {
            'excellent': 90,
            'good': 80,
            'acceptable': 60,
            'poor': 40
        }
        
        # Expected ranges for Indian stocks
        self.VALID_RANGES = {
            'current_price': (1, 50000),
            'pe_ratio': (0.1, 200),
            'roe': (-50, 100),
            'market_cap': (1000000, 50000000000000),  # 10L to 50L Cr
            'debt_to_equity': (0, 10),
            'current_ratio': (0.1, 20)
        }
        
        # Symbol mapping for Yahoo Finance validation
        self.SYMBOL_MAPPING = {
            'HDFCBANK': 'HDFCBANK.NS', 'ICICIBANK': 'ICICIBANK.NS', 
            'AXISBANK': 'AXISBANK.NS', 'SBIN': 'SBIN.NS',
            'TCS': 'TCS.NS', 'INFY': 'INFY.NS', 
            'WIPRO': 'WIPRO.NS', 'TECHM': 'TECHM.NS',
            'RELIANCE': 'RELIANCE.NS', 'ONGC': 'ONGC.NS', 
            'COALINDIA': 'COALINDIA.NS', 'NTPC': 'NTPC.NS',
            'HINDUNILVR': 'HINDUNILVR.NS', 'ITC': 'ITC.NS', 
            'BRITANNIA': 'BRITANNIA.NS', 'DABUR': 'DABUR.NS',
            'MARUTI': 'MARUTI.NS', 'TATAMOTORS': 'TATAMOTORS.NS', 
            'SUNPHARMA': 'SUNPHARMA.NS', 'DRREDDY': 'DRREDDY.NS'
        }
    
    def setup_logging(self):
        """Initialize logging for quality validation"""
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        os.makedirs('logs', exist_ok=True)
        file_handler = logging.FileHandler(f'logs/quality_validation_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.logger.addHandler(file_handler)
    
    def validate_data_completeness(self) -> Dict:
        """Validate data completeness across all extracted stocks"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get latest extraction data
            completeness_query = """
            SELECT 
                symbol,
                CASE WHEN company_name IS NOT NULL AND company_name != '' THEN 1 ELSE 0 END as has_company_name,
                CASE WHEN current_price IS NOT NULL THEN 1 ELSE 0 END as has_current_price,
                CASE WHEN pe_ratio IS NOT NULL AND pe_ratio != 0 THEN 1 ELSE 0 END as has_pe_ratio,
                CASE WHEN roe IS NOT NULL AND roe != 0 THEN 1 ELSE 0 END as has_roe,
                CASE WHEN market_cap IS NOT NULL THEN 1 ELSE 0 END as has_market_cap,
                CASE WHEN debt_to_equity IS NOT NULL THEN 1 ELSE 0 END as has_debt_equity,
                CASE WHEN current_ratio IS NOT NULL THEN 1 ELSE 0 END as has_current_ratio,
                data_quality_score,
                extraction_date
            FROM fundamental_data 
            WHERE DATE(extraction_date) = DATE('now')
            ORDER BY extraction_date DESC
            """
            
            df = pd.read_sql_query(completeness_query, conn)
            conn.close()
            
            if df.empty:
                return {'error': 'No recent extraction data found'}
            
            # Calculate completeness metrics
            essential_fields = ['has_company_name', 'has_current_price', 'has_pe_ratio', 'has_roe', 'has_market_cap']
            optional_fields = ['has_debt_equity', 'has_current_ratio']
            
            completeness_results = {
                'total_stocks': len(df),
                'essential_completeness': {},
                'optional_completeness': {},
                'per_stock_completeness': {},
                'overall_completeness': 0
            }
            
            # Essential field completeness
            for field in essential_fields:
                field_name = field.replace('has_', '')
                completeness_results['essential_completeness'][field_name] = {
                    'count': df[field].sum(),
                    'percentage': round(df[field].mean() * 100, 1),
                    'missing_symbols': df[df[field] == 0]['symbol'].tolist()
                }
            
            # Optional field completeness
            for field in optional_fields:
                field_name = field.replace('has_', '')
                completeness_results['optional_completeness'][field_name] = {
                    'count': df[field].sum(),
                    'percentage': round(df[field].mean() * 100, 1)
                }
            
            # Per-stock completeness
            for _, row in df.iterrows():
                symbol = row['symbol']
                essential_score = sum([row[field] for field in essential_fields]) / len(essential_fields) * 100
                optional_score = sum([row[field] for field in optional_fields]) / len(optional_fields) * 100
                
                completeness_results['per_stock_completeness'][symbol] = {
                    'essential_score': round(essential_score, 1),
                    'optional_score': round(optional_score, 1),
                    'quality_score': row['data_quality_score']
                }
            
            # Overall completeness
            total_fields = len(essential_fields) + len(optional_fields)
            overall_completeness = sum([df[field].mean() for field in essential_fields + optional_fields]) / total_fields * 100
            completeness_results['overall_completeness'] = round(overall_completeness, 1)
            
            return completeness_results
            
        except Exception as e:
            self.logger.error(f"Completeness validation failed: {e}")
            return {'error': str(e)}
    
    def validate_price_accuracy(self) -> Dict:
        """Cross-validate Screener.in prices with Yahoo Finance"""
        accuracy_results = {
            'validations': {},
            'price_discrepancies': [],
            'accuracy_score': 0,
            'yahoo_fetch_errors': []
        }
        
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get current prices from database
            screener_prices = pd.read_sql_query("""
                SELECT symbol, current_price, company_name
                FROM fundamental_data 
                WHERE DATE(extraction_date) = DATE('now')
                AND current_price IS NOT NULL
            """, conn)
            
            conn.close()
            
            if screener_prices.empty:
                return {'error': 'No price data found for validation'}
            
            self.logger.info(f"Validating prices for {len(screener_prices)} stocks")
            
            accurate_count = 0
            total_validations = 0
            
            for _, row in screener_prices.iterrows():
                symbol = row['symbol']
                screener_price = row['current_price']
                
                if symbol in self.SYMBOL_MAPPING:
                    yahoo_symbol = self.SYMBOL_MAPPING[symbol]
                    
                    try:
                        # Fetch current price from Yahoo Finance
                        ticker = yf.Ticker(yahoo_symbol)
                        hist = ticker.history(period="2d")
                        
                        if not hist.empty:
                            yahoo_price = hist['Close'].iloc[-1]
                            
                            # Calculate percentage difference
                            price_diff = abs(screener_price - yahoo_price)
                            price_diff_pct = (price_diff / yahoo_price) * 100 if yahoo_price > 0 else float('inf')
                            
                            validation_result = {
                                'symbol': symbol,
                                'screener_price': round(screener_price, 2),
                                'yahoo_price': round(yahoo_price, 2),
                                'difference': round(price_diff, 2),
                                'difference_pct': round(price_diff_pct, 2),
                                'status': 'accurate' if price_diff_pct <= 5 else 'discrepancy'
                            }
                            
                            accuracy_results['validations'][symbol] = validation_result
                            
                            if price_diff_pct <= 5:  # Within 5% is considered accurate
                                accurate_count += 1
                            else:
                                accuracy_results['price_discrepancies'].append(validation_result)
                            
                            total_validations += 1
                            
                        else:
                            accuracy_results['yahoo_fetch_errors'].append({
                                'symbol': symbol,
                                'error': 'No price history available'
                            })
                    
                    except Exception as e:
                        accuracy_results['yahoo_fetch_errors'].append({
                            'symbol': symbol,
                            'error': str(e)
                        })
                        self.logger.warning(f"Yahoo Finance validation failed for {symbol}: {e}")
                
                else:
                    self.logger.warning(f"No Yahoo Finance mapping found for {symbol}")
            
            # Calculate accuracy score
            if total_validations > 0:
                accuracy_results['accuracy_score'] = round((accurate_count / total_validations) * 100, 1)
            
            self.logger.info(f"Price validation completed: {accurate_count}/{total_validations} accurate")
            
            return accuracy_results
            
        except Exception as e:
            self.logger.error(f"Price accuracy validation failed: {e}")
            return {'error': str(e)}
    
    def validate_data_ranges(self) -> Dict:
        """Validate that data falls within reasonable ranges for Indian stocks"""
        range_results = {
            'valid_ranges': {},
            'outliers': [],
            'range_score': 0
        }
        
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get all numerical data for validation
            data_query = """
            SELECT symbol, current_price, pe_ratio, roe, market_cap, 
                   debt_to_equity, current_ratio, company_name
            FROM fundamental_data 
            WHERE DATE(extraction_date) = DATE('now')
            """
            
            df = pd.read_sql_query(data_query, conn)
            conn.close()
            
            if df.empty:
                return {'error': 'No data found for range validation'}
            
            total_validations = 0
            valid_count = 0
            
            for field, (min_val, max_val) in self.VALID_RANGES.items():
                if field in df.columns:
                    field_data = df[df[field].notna()]
                    
                    if not field_data.empty:
                        valid_values = field_data[(field_data[field] >= min_val) & (field_data[field] <= max_val)]
                        outlier_values = field_data[(field_data[field] < min_val) | (field_data[field] > max_val)]
                        
                        range_results['valid_ranges'][field] = {
                            'total_values': len(field_data),
                            'valid_values': len(valid_values),
                            'outliers': len(outlier_values),
                            'validity_percentage': round((len(valid_values) / len(field_data)) * 100, 1)
                        }
                        
                        # Track outliers
                        for _, row in outlier_values.iterrows():
                            range_results['outliers'].append({
                                'symbol': row['symbol'],
                                'field': field,
                                'value': row[field],
                                'expected_range': f"{min_val} - {max_val}",
                                'severity': 'high' if row[field] < min_val * 0.1 or row[field] > max_val * 10 else 'medium'
                            })
                        
                        total_validations += len(field_data)
                        valid_count += len(valid_values)
            
            # Calculate overall range score
            if total_validations > 0:
                range_results['range_score'] = round((valid_count / total_validations) * 100, 1)
            
            return range_results
            
        except Exception as e:
            self.logger.error(f"Range validation failed: {e}")
            return {'error': str(e)}
    
    def validate_historical_completeness(self) -> Dict:
        """Validate historical data completeness and coverage"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Check price data coverage
            price_coverage = pd.read_sql_query("""
                SELECT 
                    symbol,
                    COUNT(*) as total_records,
                    MIN(date) as earliest_date,
                    MAX(date) as latest_date,
                    COUNT(DISTINCT date) as unique_dates
                FROM price_data
                GROUP BY symbol
            """, conn)
            
            # Check fundamental data history
            fundamental_history = pd.read_sql_query("""
                SELECT 
                    COUNT(*) as total_extractions,
                    COUNT(DISTINCT symbol) as unique_symbols,
                    MIN(extraction_date) as first_extraction,
                    MAX(extraction_date) as latest_extraction
                FROM fundamental_data
            """, conn)
            
            conn.close()
            
            historical_results = {
                'price_data_coverage': {},
                'fundamental_data_summary': {},
                'coverage_score': 0,
                'data_gaps': []
            }
            
            # Analyze price data coverage
            if not price_coverage.empty:
                for _, row in price_coverage.iterrows():
                    symbol = row['symbol']
                    
                    # Calculate coverage metrics
                    earliest = pd.to_datetime(row['earliest_date'])
                    latest = pd.to_datetime(row['latest_date'])
                    expected_days = (latest - earliest).days + 1
                    actual_days = row['unique_dates']
                    coverage_pct = (actual_days / expected_days) * 100 if expected_days > 0 else 0