import io
import json
import os
import pickle
import tempfile

import pandas as pd
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET

from .data_engine import (
    parse_file, clean_dataframe, compute_stats,
    get_chart_data, get_table_data, compare_data,
    recommend_charts,
)

# ─── In-memory session store (per-process) ───────────────────────────────────
_DATA_STORE = {}


def _store_df(session_key, df):
    _DATA_STORE[session_key] = df


def _load_df(session_key):
    return _DATA_STORE.get(session_key)


# ─── Views ───────────────────────────────────────────────────────────────────

def index(request):
    return render(request, 'analyzer/index.html')


@csrf_exempt
@require_POST
def upload_file(request):
    if 'file' not in request.FILES:
        return JsonResponse({'error': 'No file provided'}, status=400)
    
    file_obj = request.FILES['file']
    filename = file_obj.name
    
    try:
        df = parse_file(file_obj, filename)
        df = clean_dataframe(df)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)
    
    if df.empty:
        return JsonResponse({'error': 'File is empty or could not be parsed'}, status=400)
    
    import hashlib, time
    # Use session key or generate one from file name + time
    if not request.session.session_key:
        try:
            request.session.create()
        except Exception:
            pass
    session_key = request.session.session_key or hashlib.md5(
        (filename + str(time.time())).encode()
    ).hexdigest()[:16]
    request.session['data_key'] = session_key
    _store_df(session_key, df)
    
    stats = compute_stats(df)
    suggestions = recommend_charts(df)
    
    num_cols = df.select_dtypes(include='number').columns.tolist()
    cat_cols = df.select_dtypes(include=['object', 'string']).columns.tolist()
    date_cols = df.select_dtypes(include='datetime').columns.tolist()
    
    return JsonResponse({
        'success': True,
        'filename': filename,
        'session_key': session_key,
        'stats': stats,
        'suggestions': suggestions,
        'columns': {
            'all': list(df.columns),
            'numeric': num_cols,
            'categorical': cat_cols,
            'datetime': [str(c) for c in date_cols],
        },
        'preview': get_table_data(df, page=1, page_size=5),
    })


@require_GET
def api_stats(request):
    session_key = request.GET.get('session_key', 'default')
    df = _load_df(session_key)
    if df is None:
        return JsonResponse({'error': 'No data loaded'}, status=404)
    return JsonResponse(compute_stats(df))


@require_GET
def api_table(request):
    session_key = request.GET.get('session_key', 'default')
    df = _load_df(session_key)
    if df is None:
        return JsonResponse({'error': 'No data loaded'}, status=404)
    
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    sort_col = request.GET.get('sort_col') or None
    sort_dir = request.GET.get('sort_dir', 'asc')
    search = request.GET.get('search') or None
    
    # Parse filters from query params: filter_ColName=value
    filters = {}
    for key, val in request.GET.items():
        if key.startswith('filter_'):
            col = key[7:]
            filters[col] = val
    
    data = get_table_data(df, page=page, page_size=page_size,
                          sort_col=sort_col, sort_dir=sort_dir,
                          filters=filters or None, search=search)
    return JsonResponse(data)


@csrf_exempt
@require_POST
def api_chart(request):
    body = json.loads(request.body)
    session_key = body.get('session_key', 'default')
    df = _load_df(session_key)
    if df is None:
        return JsonResponse({'error': 'No data loaded'}, status=404)
    
    chart_type = body.get('chart_type', 'bar')
    x_col = body.get('x_col')
    y_col = body.get('y_col')
    group_col = body.get('group_col')
    agg_func = body.get('agg_func', 'mean')
    
    if not x_col or x_col not in df.columns:
        return JsonResponse({'error': f'Column {x_col!r} not found'}, status=400)
    
    try:
        data = get_chart_data(df, chart_type, x_col, y_col, group_col, agg_func)
        return JsonResponse({'success': True, 'chart_data': data})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
@require_POST
def api_compare(request):
    body = json.loads(request.body)
    session_key = body.get('session_key', 'default')
    df = _load_df(session_key)
    if df is None:
        return JsonResponse({'error': 'No data loaded'}, status=404)
    
    compare_col = body.get('compare_col')
    value_col = body.get('value_col')
    item_a = body.get('item_a')
    item_b = body.get('item_b')
    filter_col = body.get('filter_col')
    filter_min = body.get('filter_min')
    filter_max = body.get('filter_max')
    
    for req in [compare_col, value_col, item_a, item_b]:
        if not req:
            return JsonResponse({'error': 'Missing required field'}, status=400)
    
    filter_range = None
    if filter_col and filter_min is not None and filter_max is not None:
        filter_range = (filter_min, filter_max)
    
    try:
        result = compare_data(df, compare_col, value_col, item_a, item_b,
                              filter_col, filter_range)
        return JsonResponse({'success': True, 'result': result})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@require_GET
def api_column_values(request):
    session_key = request.GET.get('session_key', 'default')
    df = _load_df(session_key)
    if df is None:
        return JsonResponse({'error': 'No data loaded'}, status=404)
    
    col = request.GET.get('col')
    if not col or col not in df.columns:
        return JsonResponse({'error': 'Column not found'}, status=400)
    
    vals = df[col].dropna().unique()
    # Return up to 200 unique values
    str_vals = sorted([str(v) for v in vals])[:200]
    return JsonResponse({'values': str_vals})
