# 🔬 Datalytics — Intelligent Data Explorer

A powerful Django web application that accepts **any data format** and transforms it into interactive visualizations, statistics, and comparison tools — designed with the mindset of a data scientist.

---

## ✨ Features

| Feature | Description |
|---|---|
| **Multi-Format Upload** | CSV, XLSX, XLS, JSON, TXT, TSV, DAT, LOG |
| **Smart Parsing** | Auto-detects delimiter, encoding, date columns |
| **Statistical Analysis** | Mean, median, std, quartiles, missing values per column |
| **Interactive Charts** | Bar, Line, Scatter, Histogram, Pie/Donut, Correlation Heatmap |
| **Chart Builder** | Custom chart builder with grouping and aggregation |
| **Data Table** | Sortable, searchable, paginated table view |
| **Comparison Engine** | Compare two groups across a value column with range filters |
| **Smart Suggestions** | Auto-recommends best charts for your data |
| **Column Inspector** | Sidebar shows column types, missing %, and top values |

---

## 🚀 Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the server

```bash
python manage.py runserver
```

### 3. Open in browser

```
http://127.0.0.1:8000
```

---

## 📁 Supported File Formats

- **CSV** — comma, semicolon, pipe, or tab delimited  
- **Excel** — `.xlsx`, `.xls`, `.xlsm` (multi-sheet; picks largest)  
- **JSON** — array of objects or single object  
- **Text** — `.txt`, `.tsv`, `.dat`, `.log` (auto-detects structure)

---

## 🔍 Comparison Examples

The Compare tab lets you answer questions like:

- **Population growth**: Country = "USA" vs "India", Value = Population, Filter by Year: 2002–2026  
- **Sales performance**: Region = "North" vs "South", Value = Revenue, Filter by Quarter  
- **Temperature trends**: City = "Delhi" vs "Mumbai", Value = Temperature, Filter by Month  

---

## 🏗 Project Structure

```
datalytics/
├── manage.py
├── requirements.txt
├── datalytics/
│   ├── settings.py        # Django config
│   ├── urls.py            # Root URL routing
│   └── wsgi.py
└── analyzer/
    ├── data_engine.py     # All data processing logic
    ├── views.py           # API endpoints
    ├── urls.py            # App URL routing
    └── templates/analyzer/
        └── index.html     # Full frontend (single-page)
```

---

## 🔌 API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Main UI |
| `/upload/` | POST | Upload and parse a file |
| `/api/stats/` | GET | Column statistics |
| `/api/table/` | GET | Paginated, filtered table data |
| `/api/chart/` | POST | Generate chart data |
| `/api/compare/` | POST | Compare two groups |
| `/api/column-values/` | GET | Unique values in a column |

---

## 🛠 Tech Stack

- **Backend**: Django 3+, Pandas, NumPy, OpenPyXL  
- **Frontend**: Vanilla JS, Chart.js 4, CSS custom properties  
- **No database needed** — all processing is stateless/in-memory  

---

## 📊 Sample Data Ideas

Try uploading:
- World population CSV from UN data
- Stock price history from Yahoo Finance
- COVID statistics CSV
- Any exported Excel report from your work
- Sensor/IoT data in TSV format
