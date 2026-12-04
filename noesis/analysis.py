import csv
from io import StringIO
import math

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression


def finite(value):
    return float(value) if math.isfinite(value) else None


def analyze_csv(text):
    rows = csv.reader(StringIO(text.lstrip("\ufeff")), strict=True)
    header = next(rows, [])
    if not 1 <= len(header) <= 40 or len(set(header)) != len(header) or any(not h.strip() for h in header):
        raise ValueError("Use 1–40 uniquely named columns.")
    records = []
    for row in rows:
        if not row:
            continue
        if len(row) != len(header) or len(records) >= 10000:
            raise ValueError("Rows must match the header. The limit is 10,000 rows.")
        records.append(row)
    if not records:
        raise ValueError("At least one data row is required.")
    frame = pd.DataFrame(records, columns=header)
    columns = []
    numbers = {}
    for name in header:
        values = frame[name].str.strip().replace("", np.nan)
        numeric = pd.to_numeric(values, errors="coerce").replace([np.inf, -np.inf], np.nan)
        valid = numeric.dropna().astype(float)
        if valid.empty or valid.count() != values.count():
            continue
        if valid.abs().max() > 1e100:
            raise ValueError("Numeric magnitude exceeds the supported range.")
        numbers[name] = numeric
        columns.append(dict(name=name, count=len(valid), missing=len(frame)-len(valid),
                            mean=finite(valid.mean()), median=finite(valid.median()),
                            sd=finite(valid.std()) if len(valid)>1 else None))
    if not columns:
        raise ValueError("No finite numeric columns found. Use empty cells for missing values.")
    series = {}
    indices = np.linspace(0, len(frame)-1, min(500, len(frame)), dtype=int)
    for name, values in numbers.items():
        series[name] = [finite(v) for v in values.to_numpy(dtype=float)[indices]]
    association = None
    if len(numbers) >= 2:
        x, y = list(numbers)[:2]
        pair = pd.DataFrame({x:numbers[x], y:numbers[y]}).dropna()
        if len(pair)>=3 and pair[x].nunique()>1 and pair[y].nunique()>1:
            fit = LinearRegression().fit(pair[[x]], pair[y])
            association = dict(x=x, y=y, n=len(pair), slope=finite(fit.coef_[0]),
                               spearman=finite(spearmanr(pair[x],pair[y]).statistic))
    return dict(rows=len(frame), columns=columns, series=series, row_numbers=(indices+1).tolist(),
                association=association)

