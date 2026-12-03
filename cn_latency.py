#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 Globalping 的中国大陆 eyeball 探针补充节点入口延迟。

GitHub runner 只能证明节点在境外视角可连接，不能代表国内线路质量。这里调用
Globalping 的公共 ping API，从中国大陆的 eyeball 网络测 node:port 的主机地址，
结果只作为已通过 204/STUN 强校验节点的排序信号，不替代协议级连通校验。

Globalping 匿名额度足够每轮测几十个端点；API 故障时调用方应忽略本文件的结果。
"""

import json
import os
import statistics
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

API_BASE = os.environ.get("GLOBALPING_API", "https://api.globalping.io/v1").rstrip("/")
GLOBALPING_TOKEN = os.environ.get("GLOBALPING_TOKEN", "").strip()
CN_LATENCY_FILE = "cn_latency.json"
_rate_lock = threading.Lock()
_next_request_at = 0.0


def _request_json(method, path, payload=None, timeout=12):
    """请求 Globalping，并把匿名 API 的请求速率限制在 4 req/s 以内。"""
    global _next_request_at
    with _rate_lock:
        now = time.monotonic()
        wait = _next_request_at - now
        if wait > 0:
            time.sleep(wait)
        _next_request_at = time.monotonic() + 0.25

    headers = {
        "Accept": "application/json",
        "User-Agent": "NZNL31-node-cn-latency/1.0",
    }
    if GLOBALPING_TOKEN:
        headers["Authorization"] = f"Bearer {GLOBALPING_TOKEN}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{API_BASE}{path}", data=data,
                                 headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def summarize_measurement(data):
    """从 Globalping 结果中取成功探测点的中位 RTT 和平均丢包率。"""
    rows = []
    for item in data.get("results") or []:
        result = item.get("result") or {}
        stats = result.get("stats") or {}
        avg = stats.get("avg")
        if avg is None or stats.get("rcv", 0) <= 0:
            continue
        probe = item.get("probe") or {}
        rows.append({
            "ms": float(avg),
            "loss": float(stats.get("loss") or 0),
            "city": probe.get("city"),
            "network": probe.get("network"),
            "asn": probe.get("asn"),
        })
    if not rows:
        return None
    return {
        "ms": round(statistics.median(r["ms"] for r in rows), 1),
        "loss": round(statistics.mean(r["loss"] for r in rows), 1),
        "probes": rows,
        "updated": int(time.time()),
    }


def _probe_target(target, probes, deadline):
    body = {
        "type": "ping",
        "target": str(target),
        "locations": [{"magic": "China+eyeball-network", "limit": int(probes)}],
        "measurementOptions": {"packets": 3},
    }
    created = _request_json("POST", "/measurements", body)
    measurement_id = created["id"]
    while time.monotonic() < deadline:
        data = _request_json("GET", f"/measurements/{measurement_id}")
        if data.get("status") == "finished":
            return summarize_measurement(data)
        if data.get("status") in ("failed", "cancelled"):
            return None
        time.sleep(0.55)
    return None


def probe_cn_latency(nodes, target_limit=40, probes=3, concurrency=6,
                     timeout=45, output_path=CN_LATENCY_FILE):
    """按 server:port 去重并测量中国探针 RTT；失败项不会写入结果表。"""
    endpoints = {}
    for node in nodes:
        host = str(node.get("server", "")).strip("[]").lower()
        if not host:
            continue
        key = f"{host}:{int(node['port'])}"
        endpoints.setdefault(key, host)
        if len(endpoints) >= target_limit:
            break
    if not endpoints:
        return {}

    started = time.monotonic()
    deadline = started + float(timeout)
    results = {}
    workers = max(1, min(int(concurrency), len(endpoints)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_probe_target, host, probes, deadline): key
            for key, host in endpoints.items()
        }
        for fut in as_completed(futures):
            key = futures[fut]
            try:
                result = fut.result()
            except Exception as exc:
                print(f"[国内探测] {key} 失败: {type(exc).__name__}")
                continue
            if result:
                results[key] = result

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"updated": int(time.time()), "nodes": results},
                  f, ensure_ascii=False, indent=1, sort_keys=True)
    elapsed = time.monotonic() - started
    values = sorted(v["ms"] for v in results.values())
    summary = f"{values[0]}~{values[-1]}ms" if values else "无可用样本"
    print(f"[国内探测] {len(results)}/{len(endpoints)} 个端点有结果，"
          f"中位区间 {summary}，{elapsed:.1f}s -> {output_path}")
    return results
