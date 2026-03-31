#!/usr/bin/env bash
# ── Datalytics Startup Script ──────────────────────────────────────────────
set -e

echo ""
echo "╔══════════════════════════════════════════════╗"
echo "║   🔬 Datalytics — Intelligent Data Explorer  ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
  echo "❌ Python 3 is required. Please install it first."
  exit 1
fi

PYTHON=python3

# Check / install dependencies
echo "📦 Checking dependencies..."
MISSING=""
for pkg in django pandas openpyxl numpy; do
  if ! $PYTHON -c "import $pkg" 2>/dev/null; then
    MISSING="$MISSING $pkg"
  fi
done

if [ -n "$MISSING" ]; then
  echo "Installing:$MISSING"
  pip install $MISSING --quiet
fi

# xlrd optional
$PYTHON -c "import xlrd" 2>/dev/null || pip install xlrd --quiet || true

echo "✅ All dependencies ready."
echo ""
echo "🌐 Starting server at http://127.0.0.1:8000"
echo "   Press Ctrl+C to stop."
echo ""
echo "📂 Sample data files in: sample_data/"
echo "   • population_growth.csv  — country population & GDP 2000–2024"
echo "   • india_weather.xlsx     — 5 cities, 4 years of weather data"
echo "   • sales_data.csv         — regional product sales"
echo "   • products.json          — product catalog"
echo ""

$PYTHON manage.py runserver 0.0.0.0:8000
