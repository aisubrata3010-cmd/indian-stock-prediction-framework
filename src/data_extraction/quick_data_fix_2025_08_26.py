#!/usr/bin/env python3
"""
Quick Data Fix - 2025_08_26
Fix the price unit issue in Screener.in data
"""

import sqlite3
import pandas as pd

def fix_screener_price_units():
    """Fix price units - convert from paise to rupees"""
    
    db_path = "data/financial_data.db"
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("Analyzing price data before correction...")
        
        # Show current price comparison
        cursor.execute("""
            SELECT f.symbol, f.current_price as screener_price, ps.latest_price as yahoo_price,
                   ((f.current_price - ps.latest_price) / ps.latest_price * 100) as diff_pct
            FROM fundamental_data f
            JOIN price_summary ps ON f.symbol = ps.symbol
            WHERE f.current_price > 0 AND ps.latest_price > 0
        """)
        
        results = cursor.fetchall()
        print("\nBefore correction:")
        for row in results:
            print(f"  {row[0]}: Screener ₹{row[1]:,.0f} vs Yahoo ₹{row[2]:.2f} ({row[3]:+.0f}% diff)")
        
        # Fix prices that are clearly in paise (>10,000 rupees)
        cursor.execute("""
            UPDATE fundamental_data 
            SET current_price = current_price / 100.0
            WHERE current_price > 10000
        """)
        
        corrected_rows = cursor.rowcount
        print(f"\nCorrected {corrected_rows} price records from paise to rupees")
        
        # Also fix market cap if it was calculated using wrong price
        cursor.execute("""
            UPDATE fundamental_data 
            SET market_cap = market_cap / 100.0
            WHERE market_cap > 1000000000000  -- Market caps > 10 trillion suggest paise units
        """)
        
        corrected_mcap = cursor.rowcount
        if corrected_mcap > 0:
            print(f"Corrected {corrected_mcap} market cap records")
        
        conn.commit()
        
        # Show results after correction
        print("\nAfter correction:")
        cursor.execute("""
            SELECT f.symbol, f.current_price as screener_price, ps.latest_price as yahoo_price,
                   ((f.current_price - ps.latest_price) / ps.latest_price * 100) as diff_pct
            FROM fundamental_data f
            JOIN price_summary ps ON f.symbol = ps.symbol
            WHERE f.current_price > 0 AND ps.latest_price > 0
        """)
        
        results = cursor.fetchall()
        for row in results:
            print(f"  {row[0]}: Screener ₹{row[1]:,.2f} vs Yahoo ₹{row[2]:.2f} ({row[3]:+.1f}% diff)")
        
        conn.close()
        
        print("\n✅ Price correction completed successfully")
        return True
        
    except Exception as e:
        print(f"❌ Price correction failed: {e}")
        return False

def verify_data_quality():
    """Verify data quality after correction"""
    
    db_path = "data/financial_data.db"
    
    try:
        conn = sqlite3.connect(db_path)
        
        # Check data consistency
        df = pd.read_sql_query("""
            SELECT f.symbol, s.company_name, f.current_price, ps.latest_price,
                   f.pe_ratio, f.roe, ps.total_records
            FROM fundamental_data f
            JOIN stocks s ON f.symbol = s.symbol  
            JOIN price_summary ps ON f.symbol = ps.symbol
        """, conn)
        
        conn.close()
        
        print("\n📊 Data Quality Summary:")
        print(f"Stocks with combined data: {len(df)}")
        print(f"Average price difference: {((df['current_price'] - df['latest_price']) / df['latest_price'] * 100).abs().mean():.1f}%")
        print(f"Stocks with PE ratio: {df['pe_ratio'].notna().sum()}")
        print(f"Stocks with ROE: {df['roe'].notna().sum()}")
        
        print("\n📋 Individual Stock Status:")
        for _, row in df.iterrows():
            company = row['company_name'] if pd.notna(row['company_name']) else 'Unknown'
            pe = f"{row['pe_ratio']:.1f}" if pd.notna(row['pe_ratio']) else 'N/A'
            roe = f"{row['roe']:.1f}%" if pd.notna(row['roe']) else 'N/A'
            
            print(f"  {row['symbol']}: {company}")
            print(f"    Prices: Screener ₹{row['current_price']:.2f}, Yahoo ₹{row['latest_price']:.2f}")
            print(f"    Metrics: P/E {pe}, ROE {roe}, Price Records: {row['total_records']}")
        
        return True
        
    except Exception as e:
        print(f"❌ Data verification failed: {e}")
        return False

def main():
    """Execute quick data fix"""
    
    print("🔧 Quick Data Fix - Correcting Price Units")
    print("=" * 45)
    
    # Fix price units
    if fix_screener_price_units():
        # Verify results
        verify_data_quality()
        
        print("\n🎯 Next Steps:")
        print("1. Re-run your Yahoo Finance integration test")
        print("2. Verify price differences are now reasonable (<10%)")
        print("3. Investigate why PE ratio and ROE are missing")
        print("4. Consider re-extracting Screener.in data with better field mapping")
        
    else:
        print("❌ Price correction failed - please check database connection")

if __name__ == "__main__":
    main()