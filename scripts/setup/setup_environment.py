#!/usr/bin/env python3
"""Database setup for Indian Stock Prediction Framework"""

import sqlite3
from pathlib import Path

def create_database():
    """Create initial SQLite database with basic schema"""
    db_path = Path("data/financial_data.db")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create stocks table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stocks (
            symbol TEXT PRIMARY KEY,
            company_name TEXT,
            sector TEXT,
            market_cap REAL,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create price data table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS price_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT,
            date DATE,
            open_price REAL,
            high_price REAL,
            low_price REAL,
            close_price REAL,
            volume INTEGER,
            adjusted_close REAL,
            FOREIGN KEY (symbol) REFERENCES stocks (symbol)
        )
    """)

    # Create fundamental data table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fundamental_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT,
            date DATE,
            pe_ratio REAL,
            pb_ratio REAL,
            roe REAL,
            debt_to_equity REAL,
            current_ratio REAL,
            revenue_growth REAL,
            profit_growth REAL,
            FOREIGN KEY (symbol) REFERENCES stocks (symbol)
        )
    """)

    conn.commit()
    conn.close()
    print("✅ Database schema created")

if __name__ == "__main__":
    create_database()
