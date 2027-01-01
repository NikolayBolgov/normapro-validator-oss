"""Offline validation for structured maintenance-operation catalogs."""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

REQUIRED = ("id", "vehicle", "operation", "minutes")
MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 20_000
MAX_MINUTES = 10080


def normalize(value):
    return " ".join(value.split()).casefold() if isinstance(value, str) else ""


def load_catalog(path):
    path = Path(path)
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds 10 MiB")
    content = raw.decode("utf-8-sig")
    if path.suffix.lower() == ".json":
        def unique(pairs):
            obj = {}
            for key, value in pairs:
                if key in obj:
                    raise ValueError("Duplicate JSON object key")
                obj[key] = value
            return obj
        def reject_constant(_):
            raise ValueError("Non-finite JSON number")
        rows = json.loads(content, object_pairs_hook=unique, parse_constant=reject_constant)
        if not isinstance(rows, list):
            raise ValueError("JSON root must be an array")
    elif path.suffix.lower() == ".csv":
        import io
        reader = csv.DictReader(io.StringIO(content, newline=""), strict=True)
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers) or not set(REQUIRED).issubset(headers):
            raise ValueError("CSV headers must be unique and include required fields")
        rows = []
        for row in reader:
            if len(rows) >= MAX_ROWS:
                raise ValueError("Too many rows")
            if None in row or any(value is None for value in row.values()):
                raise ValueError("CSV row has the wrong number of columns")
            rows.append(row)
    else:
        raise ValueError("Expected .csv or .json")
    if len(rows) > MAX_ROWS:
        raise ValueError("Too many rows")
    return rows


def validate(rows):
    findings = []
    ids = defaultdict(list)
    keys = defaultdict(list)
    scopes = {}
    minutes = {}
    refs = {}
    def issue(code, row, related=None):
        item = {"code": code, "row": row}
        if related is not None:
            item["related_row"] = related
        findings.append(item)
    if not rows:
        issue("EMPTY_CATALOG", 0)
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            issue("INVALID_ROW", i)
            continue
        ident, vehicle, operation = (normalize(row.get(k)) for k in REQUIRED[:3])
        for key in REQUIRED[:3]:
            if not normalize(row.get(key)):
                issue("INVALID_" + key.upper(), i)
        value = row.get("minutes")
        if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 5:
            value = int(value)
        valid_time = type(value) is int and 0 < value <= MAX_MINUTES
        if not valid_time:
            issue("INVALID_MINUTES", i)
        else:
            minutes[i] = value
        if ident:
            ids[ident].append(i)
        if vehicle:
            scopes[i] = vehicle
        if vehicle and operation:
            keys[vehicle, operation].append(i)
        included = row.get("includes", [])
        if isinstance(included, str):
            included = included.split(";") if included.strip() else []
        if not isinstance(included, list) or any(not normalize(x) for x in included):
            issue("INVALID_INCLUDES", i)
            continue
        seen = set()
        for ref in map(normalize, included):
            if ref in seen:
                issue("DUPLICATE_REFERENCE", i)
            seen.add(ref)
        refs[i] = seen
    for group in ids.values():
        for i in group[1:]:
            issue("DUPLICATE_ID", i, group[0])
    for group in keys.values():
        for i in group[1:]:
            issue("DUPLICATE_OPERATION", i, group[0])
        valid_rows = [i for i in group if i in minutes]
        for i in valid_rows[1:]:
            if minutes[i] != minutes[valid_rows[0]]:
                issue("CONFLICTING_MINUTES", i, valid_rows[0])
    graph = defaultdict(set)
    for i, included in refs.items():
        for ref in sorted(included):
            matches = ids.get(ref, [])
            if len(matches) != 1:
                issue("UNKNOWN_REFERENCE" if not matches else "AMBIGUOUS_REFERENCE", i)
                continue
            j = matches[0]
            if i == j:
                issue("SELF_REFERENCE", i)
                continue
            if i not in scopes or j not in scopes or scopes[i] != scopes[j]:
                issue("SCOPE_MISMATCH", i, j)
                continue
            if i in minutes and j in minutes and minutes[j] > minutes[i]:
                issue("INCLUDED_TIME_EXCEEDS_PARENT", i, j)
            graph[i].add(j)
    # Iterative depth-first traversal avoids recursion limits on large catalogs.
    color = {}
    for root in sorted(graph):
        if color.get(root):
            continue
        color[root] = 1
        stack = [(root, iter(sorted(graph[root])))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                color[node] = 2
                stack.pop()
            elif color.get(child) == 1:
                issue("INCLUSION_CYCLE", node, child)
            elif not color.get(child):
                color[child] = 1
                stack.append((child, iter(sorted(graph.get(child, ())))))
    return {"rows": len(rows), "valid": not findings, "findings": findings}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", help="UTF-8 CSV or JSON catalog")
    args = parser.parse_args(argv)
    try:
        result = validate(load_catalog(args.catalog))
    except (OSError, ValueError, csv.Error, RecursionError):
        print(json.dumps({"error": "Unable to read a valid catalog"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
