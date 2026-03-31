import io
import json
import math
import re
import pandas as pd
import numpy as np


# ─── File Parsing ────────────────────────────────────────────────────────────

def parse_file(file_obj, filename):
    """Parse any uploaded file into a pandas DataFrame."""
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    
    try:
        if ext == 'csv':
            return _parse_csv(file_obj)
        elif ext in ('xlsx', 'xls', 'xlsm'):
            return _parse_excel(file_obj)
        elif ext == 'json':
            return _parse_json(file_obj)
        elif ext in ('txt', 'tsv', 'dat', 'log'):
            return _parse_text(file_obj)
        else:
            # Try CSV fallback for unknown types
            return _parse_csv(file_obj)
    except Exception as e:
        raise ValueError(f"Could not parse file '{filename}': {e}")


def _parse_csv(file_obj):
    raw = file_obj.read()
    # Detect encoding
    encoding = 'utf-8'
    for enc in ('utf-8', 'utf-8-sig', 'latin-1', 'cp1252', 'iso-8859-1'):
        try:
            raw.decode(enc)
            encoding = enc
            break
        except Exception:
            continue
    
    text = raw.decode(encoding)
    
    # Detect delimiter
    sample = text[:2000]
    counts = {d: sample.count(d) for d in [',', ';', '\t', '|']}
    delimiter = max(counts, key=counts.get)
    
    df = pd.read_csv(io.StringIO(text), delimiter=delimiter,
                     on_bad_lines='skip', low_memory=False)
    return df


def _parse_excel(file_obj):
    raw = file_obj.read()
    all_sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None)
    # Pick the sheet with the most data
    best = max(all_sheets.values(), key=lambda d: d.size)
    return best


def _parse_json(file_obj):
    raw = file_obj.read()
    data = json.loads(raw)
    if isinstance(data, list):
        return pd.DataFrame(data)
    elif isinstance(data, dict):
        # Try records format, else normalize
        try:
            return pd.json_normalize(data)
        except Exception:
            return pd.DataFrame([data])
    raise ValueError("Unsupported JSON structure")


def _parse_text(file_obj):
    raw = file_obj.read()
    for enc in ('utf-8', 'latin-1', 'cp1252'):
        try:
            text = raw.decode(enc)
            break
        except Exception:
            text = raw.decode('latin-1')
    
    # Try as TSV, then space-separated
    for sep in ('\t', ' ', ',', ';'):
        try:
            df = pd.read_csv(io.StringIO(text), sep=sep, on_bad_lines='skip')
            if len(df.columns) > 1:
                return df
        except Exception:
            pass
    
    # Fallback: single column
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return pd.DataFrame(lines, columns=['value'])


# ─── Data Cleaning ───────────────────────────────────────────────────────────

def clean_dataframe(df):
    """Basic cleaning: strip whitespace, parse dates, drop all-null cols."""
    df = df.copy()
    
    # Strip whitespace from string cols
    obj_cols = df.select_dtypes(include=['object', 'string']).columns
    for col in obj_cols:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace({'nan': None, 'NaN': None, 'None': None, '': None})
    
    # Drop completely empty columns
    df = df.dropna(axis=1, how='all')
    
    # Try to parse date-like columns
    for col in df.select_dtypes(include=['object', 'string']).columns:
        if any(kw in col.lower() for kw in ['date', 'time', 'year', 'month', 'day']):
            try:
                parsed = pd.to_datetime(df[col], infer_datetime_format=True, errors='coerce')
                if parsed.notna().sum() > len(df) * 0.5:
                    df[col] = parsed
            except Exception:
                pass
    
    # Convert numeric-looking strings
    for col in df.select_dtypes(include=['object', 'string']).columns:
        try:
            cleaned = df[col].str.replace(r'[\$,€£%]', '', regex=True).str.strip()
            numeric = pd.to_numeric(cleaned, errors='coerce')
            if numeric.notna().sum() > len(df) * 0.7:
                df[col] = numeric
        except Exception:
            pass
    
    return df


# ─── Statistics ──────────────────────────────────────────────────────────────

def compute_stats(df):
    """Compute comprehensive statistics for the dataset."""
    stats = {
        'shape': {'rows': len(df), 'cols': len(df.columns)},
        'columns': [],
        'missing': {},
        'dtypes': {},
    }
    
    total = len(df)
    
    for col in df.columns:
        col_info = {'name': col, 'dtype': str(df[col].dtype)}
        missing = int(df[col].isna().sum())
        col_info['missing'] = missing
        col_info['missing_pct'] = round(missing / total * 100, 1) if total else 0
        col_info['unique'] = int(df[col].nunique())
        
        if pd.api.types.is_numeric_dtype(df[col]):
            col_info['type'] = 'numeric'
            s = df[col].dropna()
            if len(s):
                col_info['min'] = _safe_val(s.min())
                col_info['max'] = _safe_val(s.max())
                col_info['mean'] = _safe_val(s.mean())
                col_info['median'] = _safe_val(s.median())
                col_info['std'] = _safe_val(s.std())
                col_info['q25'] = _safe_val(s.quantile(0.25))
                col_info['q75'] = _safe_val(s.quantile(0.75))
                col_info['sum'] = _safe_val(s.sum())
        elif pd.api.types.is_datetime64_any_dtype(df[col]):
            col_info['type'] = 'datetime'
            s = df[col].dropna()
            if len(s):
                col_info['min'] = str(s.min())
                col_info['max'] = str(s.max())
        else:
            col_info['type'] = 'categorical'
            top = df[col].value_counts().head(5)
            col_info['top_values'] = [
                {'value': str(k), 'count': int(v)} for k, v in top.items()
            ]
        
        stats['columns'].append(col_info)
    
    stats['total_missing'] = int(df.isna().sum().sum())
    stats['missing_pct'] = round(stats['total_missing'] / (total * len(df.columns)) * 100, 1) if total else 0
    
    return stats


def _safe_val(v):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return round(float(v), 4)
    return v


# ─── Chart Data ──────────────────────────────────────────────────────────────

CHART_COLORS = [
    '#6366f1', '#f59e0b', '#10b981', '#ef4444', '#3b82f6',
    '#8b5cf6', '#ec4899', '#14b8a6', '#f97316', '#84cc16'
]

def get_chart_data(df, chart_type, x_col, y_col=None, group_col=None, agg_func='mean'):
    """Generate Chart.js compatible data for any chart type."""
    df = df.copy()
    
    if chart_type == 'histogram':
        return _histogram(df, x_col)
    
    if chart_type == 'bar':
        return _bar_chart(df, x_col, y_col, agg_func)
    
    if chart_type == 'line':
        return _line_chart(df, x_col, y_col, group_col, agg_func)
    
    if chart_type == 'scatter':
        return _scatter_chart(df, x_col, y_col)
    
    if chart_type == 'pie':
        return _pie_chart(df, x_col, y_col)
    
    if chart_type == 'boxplot':
        return _boxplot_data(df, x_col, y_col)
    
    if chart_type == 'correlation':
        return _correlation_matrix(df)
    
    return {}


def _histogram(df, col):
    s = df[col].dropna()
    counts, edges = np.histogram(s, bins=min(30, int(len(s)**0.5) + 1))
    labels = [f"{edges[i]:.2f}–{edges[i+1]:.2f}" for i in range(len(counts))]
    return {
        'type': 'bar',
        'labels': labels,
        'datasets': [{
            'label': col,
            'data': counts.tolist(),
            'backgroundColor': CHART_COLORS[0] + 'cc',
            'borderColor': CHART_COLORS[0],
            'borderWidth': 1,
        }],
        'options': {'plugins': {'title': {'display': True, 'text': f'Distribution of {col}'}}}
    }


def _bar_chart(df, x_col, y_col, agg_func):
    if y_col and y_col in df.columns:
        grouped = df.groupby(x_col)[y_col].agg(agg_func).dropna()
        labels = [str(l) for l in grouped.index[:50]]
        values = [_safe_val(v) for v in grouped.values[:50]]
        label = f"{agg_func.capitalize()} of {y_col}"
    else:
        counts = df[x_col].value_counts().head(20)
        labels = [str(l) for l in counts.index]
        values = counts.values.tolist()
        label = 'Count'
    
    return {
        'type': 'bar',
        'labels': labels,
        'datasets': [{
            'label': label,
            'data': values,
            'backgroundColor': [CHART_COLORS[i % len(CHART_COLORS)] + 'cc' for i in range(len(labels))],
            'borderColor': [CHART_COLORS[i % len(CHART_COLORS)] for i in range(len(labels))],
            'borderWidth': 1,
        }]
    }


def _line_chart(df, x_col, y_col, group_col, agg_func):
    if group_col and group_col in df.columns:
        groups = df[group_col].dropna().unique()[:8]
        datasets = []
        all_labels = sorted(df[x_col].dropna().unique())
        for i, grp in enumerate(groups):
            sub = df[df[group_col] == grp].groupby(x_col)[y_col].agg(agg_func)
            data = [_safe_val(sub.get(lbl)) for lbl in all_labels]
            datasets.append({
                'label': str(grp),
                'data': data,
                'borderColor': CHART_COLORS[i % len(CHART_COLORS)],
                'backgroundColor': CHART_COLORS[i % len(CHART_COLORS)] + '33',
                'tension': 0.3,
                'fill': False,
            })
        labels = [str(l) for l in all_labels]
    else:
        grouped = df.groupby(x_col)[y_col].agg(agg_func).dropna()
        labels = [str(l) for l in grouped.index]
        datasets = [{
            'label': y_col,
            'data': [_safe_val(v) for v in grouped.values],
            'borderColor': CHART_COLORS[0],
            'backgroundColor': CHART_COLORS[0] + '33',
            'tension': 0.3,
            'fill': True,
        }]
    
    return {'type': 'line', 'labels': labels, 'datasets': datasets}


def _scatter_chart(df, x_col, y_col):
    sub = df[[x_col, y_col]].dropna().head(2000)
    data = [{'x': _safe_val(row[x_col]), 'y': _safe_val(row[y_col])}
            for _, row in sub.iterrows()]
    return {
        'type': 'scatter',
        'datasets': [{
            'label': f'{x_col} vs {y_col}',
            'data': data,
            'backgroundColor': CHART_COLORS[0] + '88',
            'pointRadius': 4,
        }]
    }


def _pie_chart(df, col, val_col=None):
    if val_col and val_col in df.columns:
        counts = df.groupby(col)[val_col].sum().nlargest(10)
    else:
        counts = df[col].value_counts().head(10)
    
    labels = [str(l) for l in counts.index]
    values = [_safe_val(v) for v in counts.values]
    
    return {
        'type': 'doughnut',
        'labels': labels,
        'datasets': [{
            'data': values,
            'backgroundColor': CHART_COLORS[:len(labels)],
            'borderWidth': 2,
        }]
    }


def _boxplot_data(df, cat_col, num_col):
    """Return summary stats for box plot rendering."""
    groups = df.groupby(cat_col)[num_col].apply(lambda s: s.dropna())
    result = []
    for name, vals in groups.items():
        if len(vals) < 4:
            continue
        q1, med, q3 = vals.quantile([0.25, 0.5, 0.75]).values
        iqr = q3 - q1
        result.append({
            'label': str(name),
            'min': _safe_val(vals.min()),
            'q1': _safe_val(q1),
            'median': _safe_val(med),
            'q3': _safe_val(q3),
            'max': _safe_val(vals.max()),
            'whiskerMin': _safe_val(max(vals.min(), q1 - 1.5 * iqr)),
            'whiskerMax': _safe_val(min(vals.max(), q3 + 1.5 * iqr)),
        })
    return {'type': 'boxplot', 'data': result[:15]}


def _correlation_matrix(df):
    num_df = df.select_dtypes(include='number')
    if len(num_df.columns) < 2:
        return {}
    corr = num_df.corr()
    cols = list(corr.columns)
    data = []
    for i, r in enumerate(cols):
        for j, c in enumerate(cols):
            v = corr.loc[r, c]
            data.append({'x': j, 'y': i, 'v': round(float(v), 3) if not math.isnan(v) else 0})
    return {'type': 'heatmap', 'labels': cols, 'data': data}


# ─── Comparison Engine ───────────────────────────────────────────────────────

def compare_data(df, compare_col, value_col, item_a, item_b, filter_col=None, filter_range=None):
    """
    Compare two items across a value column.
    E.g. compare population growth between 2002 and 2026 for USA vs India.
    """
    result = {}
    
    dfa = df[df[compare_col].astype(str) == str(item_a)]
    dfb = df[df[compare_col].astype(str) == str(item_b)]
    
    if filter_col and filter_range:
        lo, hi = filter_range
        for subset_df, key in [(dfa, 'a'), (dfb, 'b')]:
            if pd.api.types.is_numeric_dtype(df[filter_col]):
                mask = (subset_df[filter_col] >= float(lo)) & (subset_df[filter_col] <= float(hi))
            else:
                mask = subset_df[filter_col].between(lo, hi)
            if key == 'a':
                dfa = subset_df[mask]
            else:
                dfb = subset_df[mask]
    
    # Build time-series style comparison
    if filter_col:
        all_x = sorted(set(
            dfa[filter_col].dropna().tolist() + dfb[filter_col].dropna().tolist()
        ))
        
        def agg_by_x(sub):
            grouped = sub.groupby(filter_col)[value_col].mean()
            return {str(k): _safe_val(v) for k, v in grouped.items()}
        
        data_a = agg_by_x(dfa)
        data_b = agg_by_x(dfb)
        labels = [str(x) for x in all_x]
        
        result['chart'] = {
            'type': 'line',
            'labels': labels,
            'datasets': [
                {
                    'label': str(item_a),
                    'data': [data_a.get(str(x)) for x in all_x],
                    'borderColor': CHART_COLORS[0],
                    'backgroundColor': CHART_COLORS[0] + '33',
                    'tension': 0.3,
                    'fill': False,
                },
                {
                    'label': str(item_b),
                    'data': [data_b.get(str(x)) for x in all_x],
                    'borderColor': CHART_COLORS[1],
                    'backgroundColor': CHART_COLORS[1] + '33',
                    'tension': 0.3,
                    'fill': False,
                }
            ]
        }
    
    # Summary stats for each
    for label, sub in [(str(item_a), dfa), (str(item_b), dfb)]:
        if value_col in sub.columns and pd.api.types.is_numeric_dtype(sub[value_col]):
            s = sub[value_col].dropna()
            result[label] = {
                'count': len(s),
                'mean': _safe_val(s.mean()),
                'min': _safe_val(s.min()),
                'max': _safe_val(s.max()),
                'sum': _safe_val(s.sum()),
                'std': _safe_val(s.std()),
            }
        else:
            result[label] = {'count': len(sub)}
    
    return result


# ─── Smart Recommendations ───────────────────────────────────────────────────

def recommend_charts(df):
    """Suggest best chart types based on data profile."""
    suggestions = []
    num_cols = df.select_dtypes(include='number').columns.tolist()
    cat_cols = df.select_dtypes(include=['object', 'string']).columns.tolist()
    date_cols = df.select_dtypes(include='datetime').columns.tolist()
    
    if len(num_cols) >= 2:
        suggestions.append({
            'type': 'scatter',
            'title': f'Scatter: {num_cols[0]} vs {num_cols[1]}',
            'x': num_cols[0], 'y': num_cols[1],
        })
        suggestions.append({
            'type': 'correlation',
            'title': 'Correlation Matrix (all numeric columns)',
        })
    
    if num_cols:
        suggestions.append({
            'type': 'histogram',
            'title': f'Distribution of {num_cols[0]}',
            'x': num_cols[0],
        })
    
    if cat_cols and num_cols:
        suggestions.append({
            'type': 'bar',
            'title': f'{num_cols[0]} by {cat_cols[0]}',
            'x': cat_cols[0], 'y': num_cols[0],
        })
        suggestions.append({
            'type': 'pie',
            'title': f'Share of {cat_cols[0]}',
            'x': cat_cols[0],
        })
    
    if (date_cols or any('year' in c.lower() or 'date' in c.lower() for c in df.columns)) and num_cols:
        x = date_cols[0] if date_cols else next(
            (c for c in df.columns if 'year' in c.lower() or 'date' in c.lower()), num_cols[0]
        )
        suggestions.append({
            'type': 'line',
            'title': f'{num_cols[0]} over {x}',
            'x': x, 'y': num_cols[0],
        })
    
    return suggestions[:6]


def get_table_data(df, page=1, page_size=20, sort_col=None, sort_dir='asc',
                   filters=None, search=None):
    """Paginated, sorted, filtered table view."""
    result = df.copy()
    
    # Search across all columns
    if search:
        mask = result.apply(lambda col: col.astype(str).str.contains(
            re.escape(search), case=False, na=False)).any(axis=1)
        result = result[mask]
    
    # Column filters (range for numeric, exact/contains for text)
    if filters:
        for col, val in filters.items():
            if col not in result.columns:
                continue
            if isinstance(val, dict):
                if 'min' in val and val['min'] != '':
                    result = result[pd.to_numeric(result[col], errors='coerce') >= float(val['min'])]
                if 'max' in val and val['max'] != '':
                    result = result[pd.to_numeric(result[col], errors='coerce') <= float(val['max'])]
            elif val:
                result = result[result[col].astype(str).str.contains(
                    re.escape(str(val)), case=False, na=False)]
    
    # Sort
    if sort_col and sort_col in result.columns:
        result = result.sort_values(sort_col, ascending=(sort_dir == 'asc'))
    
    total = len(result)
    start = (page - 1) * page_size
    end = start + page_size
    page_df = result.iloc[start:end]
    
    # Convert to JSON-safe
    rows = []
    for _, row in page_df.iterrows():
        rows.append({col: _format_cell(row[col]) for col in page_df.columns})
    
    return {
        'rows': rows,
        'columns': list(page_df.columns),
        'total': total,
        'page': page,
        'page_size': page_size,
        'total_pages': math.ceil(total / page_size) if total else 1,
    }


def _format_cell(val):
    if pd.isna(val) if not isinstance(val, (list, dict)) else False:
        return ''
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        return round(float(val), 4)
    if hasattr(val, 'isoformat'):
        return val.isoformat()
    return str(val)
