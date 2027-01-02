#!/usr/bin/env python3
"""Checks the Grafana dashboards that ship in the repository (feature 4, slice 4C).

For every dashboard JSON file under observability/grafana/dashboards:
  - the file is valid JSON and has a uid, a title and a list of panels;
  - uids are unique across all files and panel ids are unique within a file;
  - every datasource uid is one the local stack provides (prometheus, loki, tempo);
  - every Prometheus expression refers only to series the app emits, read from
    observability/metrics.json (histograms expand to _bucket, _count and _sum).
It also checks that the four required dashboards exist and that compose.yaml mounts the
provider file and the dashboard directory at the paths the provider expects.

Usage: python3 tests/observability/check_dashboards.py [repository-root]
Exit status 0 when everything passes, 1 otherwise. Nothing is fetched over the network.
"""
import json
import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
REQUIRED_UIDS = {
    "paperclip-api-overview",
    "paperclip-storage",
    "paperclip-notes-activity",
    "paperclip-logs-traces",
}
DATASOURCE_UIDS = {"prometheus", "loki", "tempo"}
UID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,40}$")
PROVIDER_PATH = "/otel-lgtm/grafana/paperclip-dashboards"
# PromQL words that are not metric names: functions, aggregation and matching keywords.
PROMQL_WORDS = {
    "rate", "irate", "increase", "sum", "avg", "min", "max", "count", "histogram_quantile",
    "topk", "bottomk", "quantile", "clamp_min", "clamp_max", "abs", "ceil", "floor", "round",
    "vector", "scalar", "time", "label_replace", "label_join", "and", "or", "unless", "on",
    "ignoring", "group_left", "group_right", "bool", "offset", "by", "without",
}


def fail(errors, message):
    errors.append(message)


def load_metrics(root, errors):
    path = root / "observability" / "metrics.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(errors, f"{path}: cannot read the metric list: {exc}")
        return {}
    series = {}
    seen = set()
    for entry in data.get("metrics", []):
        name, mtype = entry.get("name"), entry.get("type")
        if not name or mtype not in {"histogram", "counter", "gauge"}:
            fail(errors, f"{path}: bad entry {entry!r}")
            continue
        if name in seen:
            fail(errors, f"{path}: metric {name} listed twice")
        seen.add(name)
        if mtype == "histogram":
            series.update({name + suffix: name for suffix in ("_bucket", "_count", "_sum")})
        else:
            series[name] = name
    return series


def promql_identifiers(expr):
    """Return the metric-like words in a PromQL expression, without strings, label matchers or
    grouping clauses, and without durations such as 5m."""
    text = re.sub(r'"[^"]*"|\'[^\']*\'', '""', expr)
    text = re.sub(r"\{[^}]*\}", "", text)
    text = re.sub(r"\b(?:by|without)\s*\([^)]*\)", "", text)
    words = re.findall(r"(?<![A-Za-z0-9_:.])[A-Za-z_:][A-Za-z0-9_:]*", text)
    return [w for w in words if w not in PROMQL_WORDS]


def check_dashboard(path, series, errors, uids_seen):
    name = path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(errors, f"{name}: not valid JSON: {exc}")
        return None
    if not isinstance(data, dict):
        fail(errors, f"{name}: top level is not an object")
        return None
    uid = data.get("uid")
    if not isinstance(uid, str) or not UID_PATTERN.match(uid):
        fail(errors, f"{name}: uid {uid!r} is missing or not 1-40 letters, digits, '-' or '_'")
    elif uid in uids_seen:
        fail(errors, f"{name}: uid {uid} is already used by {uids_seen[uid]}")
    else:
        uids_seen[uid] = name
    if not data.get("title"):
        fail(errors, f"{name}: no title")
    panels = data.get("panels")
    if not isinstance(panels, list) or not panels:
        fail(errors, f"{name}: no panels")
        return uid
    panel_ids = set()
    metric_refs = 0
    for panel in panels:
        pid = panel.get("id")
        if pid in panel_ids:
            fail(errors, f"{name}: panel id {pid} used twice")
        panel_ids.add(pid)
        if not panel.get("title"):
            fail(errors, f"{name}: panel {pid} has no title")
        targets = list(panel.get("targets", []))
        for ds in [panel.get("datasource")] + [t.get("datasource") for t in targets]:
            if ds is not None and (not isinstance(ds, dict) or ds.get("uid") not in DATASOURCE_UIDS):
                fail(errors, f"{name}: panel {pid} uses datasource {ds!r}; allowed uids are {sorted(DATASOURCE_UIDS)}")
        for target in targets:
            if (target.get("datasource") or {}).get("type") != "prometheus":
                continue
            expr = target.get("expr", "")
            idents = promql_identifiers(expr)
            if not idents:
                fail(errors, f"{name}: panel {pid} has a Prometheus query with no metric: {expr!r}")
            for ident in idents:
                metric_refs += 1
                if ident not in series:
                    fail(errors, f"{name}: panel {pid} refers to {ident!r}, which the app does not emit (not in observability/metrics.json)")
    print(f"  {name}: uid {uid}, {len(panels)} panels, {metric_refs} metric references")
    return uid


def check_mounts(root, errors):
    provider = root / "observability" / "grafana" / "provider.yaml"
    if not provider.is_file():
        fail(errors, "observability/grafana/provider.yaml is missing")
    elif PROVIDER_PATH not in provider.read_text(encoding="utf-8"):
        fail(errors, f"provider.yaml does not set path {PROVIDER_PATH}")
    compose = root / "compose.yaml"
    text = compose.read_text(encoding="utf-8") if compose.is_file() else ""
    needed = [
        "./observability/grafana/provider.yaml:/otel-lgtm/grafana/conf/provisioning/dashboards/paperclip.yaml:ro",
        "./observability/grafana/dashboards:" + PROVIDER_PATH + ":ro",
    ]
    for mount in needed:
        if mount not in text:
            fail(errors, f"compose.yaml does not mount {mount}")


def main(argv):
    root = Path(argv[1]).resolve() if len(argv) > 1 else DEFAULT_ROOT
    errors = []
    series = load_metrics(root, errors)
    directory = root / "observability" / "grafana" / "dashboards"
    files = sorted(directory.glob("*.json")) if directory.is_dir() else []
    if not files:
        fail(errors, f"no dashboard files in {directory}")
    print(f"checking {len(files)} dashboard file(s) against {len(series)} emitted series")
    uids_seen, found = {}, set()
    for path in files:
        uid = check_dashboard(path, series, errors, uids_seen)
        if uid:
            found.add(uid)
    for missing in sorted(REQUIRED_UIDS - found):
        fail(errors, f"required dashboard uid {missing} is not in {directory}")
    check_mounts(root, errors)
    if errors:
        print("FAILED:")
        for err in errors:
            print(" -", err)
        return 1
    print("dashboard checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
