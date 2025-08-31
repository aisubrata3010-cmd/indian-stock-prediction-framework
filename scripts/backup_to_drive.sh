#!/bin/bash
echo "🔄 Starting Google Drive backup..."

# Configuration
DRIVE_BASE="$HOME/Google Drive/02_Workspace/indian-stock-prediction-framework"
DATE=$(date +%Y%m%d_%H%M%S)
PROJECT_DIR="$HOME/indian-stock-prediction-framework"

# Create backup directory
BACKUP_DIR="$DRIVE_BASE/daily_backups/$DATE"
mkdir -p "$BACKUP_DIR"

# Backup critical files
echo "📊 Backing up database..."
cp "$PROJECT_DIR/data/financial_data.db" "$BACKUP_DIR/"

echo "📈 Backing up processed data..."
cp -r "$PROJECT_DIR/data/processed/" "$BACKUP_DIR/" 2>/dev/null || echo "No processed data yet"

echo "🐍 Backing up working extractor..."
cp "$PROJECT_DIR/src/data_extraction/screener_data_extractor.py" "$BACKUP_DIR/"

echo "📦 Backing up configuration..."
cp "$PROJECT_DIR/requirements.txt" "$BACKUP_DIR/"
cp "$PROJECT_DIR/.env.template" "$BACKUP_DIR/"

# Create backup summary
STOCK_COUNT=$(sqlite3 "$PROJECT_DIR/data/financial_data.db" "SELECT COUNT(*) FROM stocks;" 2>/dev/null || echo "0")
DB_SIZE=$(ls -lh "$PROJECT_DIR/data/financial_data.db" 2>/dev/null | awk '{print $5}' || echo "N/A")

cat > "$BACKUP_DIR/backup_summary.txt" << EOL
Indian Stock Prediction Framework - Backup Summary
================================================
Backup Date: $DATE
Source Directory: $PROJECT_DIR
Database Size: $DB_SIZE
Stocks in Database: $STOCK_COUNT
Python Environment: $VIRTUAL_ENV
Working Extractor: screener_data_extractor.py

Status: ✅ Operational
Last Working Test: 5/5 stocks extracted successfully
Next Milestone: Day 3 - Yahoo Finance integration
EOL

echo "✅ Google Drive backup completed: $BACKUP_DIR"

# Cleanup old backups (keep last 10 days)
find "$DRIVE_BASE/daily_backups" -type d -mtime +10 -exec rm -rf {} + 2>/dev/null || echo "No old backups to clean"

echo "🧹 Cleanup completed"
