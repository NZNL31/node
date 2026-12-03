#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 Globalping 的中国大陆 eyeball 探针补充节点入口 TCP 延迟。

GitHub runner 只能证明节点在境外视角可连接，不能代表国内线路质量。这里调用
Globalping 的公共 TCP ping API，从中国大陆三家基础运营商的 eyeball 网络测
node:port 的代理入口，结果只作为已通过 204/STUN 强校验节点的排序信号，不替代
协议级连通校验。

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
# 电信、联通、移动各取一个大陆 eyeball 探针，避免只抽到单一运营商。
CN_CARRIER_ASNS = (4134, 4837, 9808)
POLL_INTERVAL = float(os.environ.get("GLOBALPING_POLL_INTERVAL", "1.5"))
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
    """汇总 TCP 探测：成功点取中位 RTT，所有点都参与平均丢包率。"""
    rows = []
    loss_values = []
    reachable = 0
    for item in data.get("results") or []:
        result = item.get("result") or {}
        stats = result.get("stats") or {}
        probe = item.get("probe") or {}
        status = result.get("status")
        if not stats:
            if status and status != "finished":
                loss_values.append(100.0)
                rows.append({
                    "ms": None,
                    "loss": 100.0,
                    "city": probe.get("city"),
                    "network": probe.get("network"),
                    "asn": probe.get("asn"),
                    "status": status,
                })
            continue
        loss = float(stats.get("loss") or 0)
        loss_values.append(loss)
        avg = stats.get("avg")
        received = int(stats.get("rcv") or 0)
        if avg is not None and received > 0:
            reachable += 1
        rows.append({
            "ms": float(avg) if avg is not None and received > 0 else None,
            "loss": loss,
            "city": probe.get("city"),
            "network": probe.get("network"),
            "asn": probe.get("asn"),
            "status": status,
        })
    if not loss_values:
        return None
    successful = [r["ms"] for r in rows if r["ms"] is not None]
    return {
        "ms": round(statistics.median(successful), 1) if successful else None,
        "loss": round(statistics.mean(loss_values), 1),
        "reachable": reachable,
        "attempted": len(loss_values),
        "probes": rows,
        "updated": int(time.time()),
    }


def _probe_target(target, port, probes, deadline):
    locations = [{"asn": asn, "limit": 1}
                 for asn in CN_CARRIER_ASNS[:max(1, int(probes))]]
    remaining = int(probes) - len(locations)
    if remaining > 0:
        locations.append({"magic": "China+eyeball-network", "limit": remaining})
    body = {
        "type": "ping",
        "target": str(target),
        "locations": locations,
        "measurementOptions": {
            "packets": 3,
            "protocol": "TCP",
            "port": int(port),
        },
    }
    created = _request_json("POST", "/measurements", body)
    measurement_id = created["id"]
    while time.monotonic() < deadline:
        time.sleep(max(0.5, POLL_INTERVAL))
        if time.monotonic() >= deadline:
            break
        data = _request_json("GET", f"/measurements/{measurement_id}")
        if data.get("status") == "finished":
            return summarize_measurement(data)
        if data.get("status") in ("failed", "cancelled"):
            return None
    return None


def probe_cn_latency(nodes, target_limit=80, probes=3, concurrency=10,
                     timeout=120, output_path=CN_LATENCY_FILE):
    """按 server:port 去重并测量中国探针 TCP RTT；超时项也会留作负证据。"""
    endpoints = {}
    for node in nodes:
        host = str(node.get("server", "")).strip("[]").lower()
        if not host:
            continue
        port = int(node["port"])
        key = f"{host}:{port}"
        endpoints.setdefault(key, (host, port))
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
            pool.submit(_probe_target, host, port, probes, deadline): key
            for key, (host, port) in endpoints.items()
        }
        for fut in as_completed(futures):
            key = futures[fut]
            try:
                result = fut.result()
            except Exception as exc:
                print(f"[国内探测] {key} 失败: {type(exc).__name__}")
                continue
            if result is not None:
                results[key] = result

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"updated": int(time.time()), "nodes": results},
                  f, ensure_ascii=False, indent=1, sort_keys=True)
    elapsed = time.monotonic() - started
    values = sorted(v["ms"] for v in results.values() if v.get("ms") is not None)
    reachable = len(values)
    summary = f"{values[0]}~{values[-1]}ms" if values else "无成功样本"
    print(f"[国内探测] {len(results)}/{len(endpoints)} 个端点有结果，"
          f"{reachable} 个可连通，中位区间 {summary}，"
          f"{elapsed:.1f}s -> {output_path}")
    return results
