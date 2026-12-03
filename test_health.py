# -*- coding: utf-8 -*-
"""apply_health 的行为测试：不跑网络，只验判定逻辑。CI 里每次都会跑。"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import speed_test as st
import cn_latency as cnl

def node(server, port, name=None):
    return {"name": name or f"{server}:{port}", "server": server, "port": port, "type": "vless"}

a = node("1.1.1.1", 1)          # 本轮通了
b = node("2.2.2.2", 2)          # 本轮失败，首次
c = node("3.3.3.3", 3)          # 本轮失败，上轮也失败 → 淘汰
d = node("4.4.4.4", 4)          # 没被探活（xhttp/SSR）
nodes = [a, b, c, d]
alive = {a["name"]}
probed = {a["name"], b["name"], c["name"]}
health = {"nodes": {"3.3.3.3:3": {"fails": 1, "last": 0},
                    "1.1.1.1:1": {"fails": 3, "last": 0},
                    "9.9.9.9:9": {"fails": 5, "last": 0}}}   # 最后一个已不在池里

kept, dropped, blocked, h = st.apply_health(nodes, alive, probed, health, 2, 1)
print("kept:", [n["name"] for n in kept])
print("dropped:", [n["name"] for n in dropped])
print("health:", json.dumps(h["nodes"], sort_keys=True))
assert [n["name"] for n in kept] == ["1.1.1.1:1", "2.2.2.2:2", "4.4.4.4:4"]
assert [n["name"] for n in dropped] == ["3.3.3.3:3"]
assert "1.1.1.1:1" not in h["nodes"], "通了的节点必须清零"
assert h["nodes"]["2.2.2.2:2"]["fails"] == 1, "首次失败应记 1"
assert "9.9.9.9:9" not in h["nodes"], "已不在池里的记录要清掉"
assert "4.4.4.4:4" not in h["nodes"], "没探活的节点不该有记录"
assert h["nodes"].get("3.3.3.3:3", {}).get("fails") == 2, \
    "被淘汰的节点必须继续累计失败次数，否则下轮会被放回来"

# 第二轮：b 也累计到 2 次失败，应当被淘汰；c 保持淘汰（不抖回来）
kept_b, dropped_b, blocked_b, h_b = st.apply_health(
    nodes, alive, probed, h, 2, 1)
print("第二轮 kept:", [n["name"] for n in kept_b], "dropped:", [n["name"] for n in dropped_b])
assert sorted(n["name"] for n in dropped_b) == ["2.2.2.2:2", "3.3.3.3:3"]
assert h_b["nodes"]["3.3.3.3:3"]["fails"] == 3, "被淘汰的节点仍在累计"

# 地板保护
kept2, dropped2, blocked2, _ = st.apply_health(nodes, alive, probed, {"nodes": {"3.3.3.3:3": {"fails": 5}}}, 2, 10)
print("地板保护:", len(kept2), "kept /", len(dropped2), "dropped")
assert len(dropped2) == 0 and len(kept2) == 4 and blocked2 is True

# 同一端点上的多个节点，本轮只应记一次失败（否则「连续 2 轮」= 同轮 2 次）
e1 = {"name": "5.5.5.5:5#a", "server": "5.5.5.5", "port": 5, "type": "vless"}
e2 = {"name": "5.5.5.5:5#b", "server": "5.5.5.5", "port": 5, "type": "vless"}
k1, d1, _b1, h1 = st.apply_health([e1, e2], set(), {"5.5.5.5:5#a", "5.5.5.5:5#b"},
                                  {"nodes": {}}, 2, 1)
print("同端点两个节点一轮后 fails:", h1["nodes"]["5.5.5.5:5"]["fails"], "| 淘汰:", len(d1))
assert h1["nodes"]["5.5.5.5:5"]["fails"] == 1, "同轮不应重复累加"
assert len(d1) == 0, "只失败一轮不该淘汰"

# UDP 协议豁免：hysteria2 探不通也不能淘汰（CI 对 UDP 出网限制很严）
h = node("6.6.6.6", 6, "hy2-node")
h["type"] = "hysteria2"
k3, d3, _b3, h3 = st.apply_health([h], set(), {"hy2-node"}, {"nodes": {}}, 1, 1)
print("hysteria2 失败一轮后:", "淘汰" if d3 else "保留", "| 有无记录:", h3["nodes"])
assert len(d3) == 0 and len(k3) == 1, "UDP 协议不该被淘汰"
assert "6.6.6.6:6" not in h3["nodes"], "豁免的协议不该累计失败次数"

# 香港测得通的节点不能因为「CI 连不上」被淘汰（CI 在美国，亚洲通 ≠ 美国通）
h = node("7.7.7.7", 7, "hk-ok")
k4, d4, _b4, h4 = st.apply_health([h], set(), {"hk-ok"}, {"nodes": {}}, 1, 1,
                                  hk_alive={"7.7.7.7:7"})
print("香港测通但 CI 失败:", "保留" if k4 else "被淘汰")
assert len(k4) == 1 and not d4, "香港测得通的节点必须豁免淘汰"

# 香港探测按「最久未测优先」取样，取满一轮的额度
import hk_probe as hkp
nodes = [{"server": f"1.1.1.{i}", "port": 443} for i in range(1, 6)]
batch = hkp.pick_batch(nodes, {"nodes": {}}, 2)
picked = {t[4]["server"] for t in batch}
print("香港探测优先取:", sorted(picked))
assert len(picked) == 2, picked

# 香港探测：优先给「tcp_reach.json 里可达」的节点，但全通的假信号要被丢弃
nodes = [{"server": f"2.2.2.{i}", "port": 443} for i in range(1, 6)]
b = hkp.pick_batch(nodes, {"nodes": {}}, 1, reachable={"2.2.2.4:443"})
assert {t[4]["server"] for t in b} == {"2.2.2.4"}, b

import json, os, tempfile
tmp = tempfile.mkdtemp()
os.chdir(tmp)
# 全通 = 被劫持，应当忽略
json.dump({"vantage": "gated-vm", "ok": [f"2.2.2.{i}:443" for i in range(1, 6)]},
          open(hkp.TCP_REACH_FILE, "w", encoding="utf-8"))
got, _v = hkp.load_tcp_reach(pool_size=5)
assert got == set(), "全通的 tcp_reach 必须被丢弃"
# 正常比例（可达 2/5）才采纳
json.dump({"vantage": "cn-box", "ok": ["2.2.2.1:443", "2.2.2.2:443"]},
          open(hkp.TCP_REACH_FILE, "w", encoding="utf-8"))
got, v = hkp.load_tcp_reach(pool_size=5)
assert got == {"2.2.2.1:443", "2.2.2.2:443"} and v == "cn-box", (got, v)

# 香港缓存合并：同一个端点取 ts 较新的（整文件覆盖会丢数据）
local = {"a:1": {"ms": 10, "ts": 100}, "b:2": {"ms": 20, "ts": 300}}
incoming = {"a:1": {"ms": 15, "ts": 200},   # 更新 → 采用
            "b:2": {"ms": 99, "ts": 50},    # 更旧 → 保留本地
            "c:3": {"ms": None, "ts": 400}}  # 新增 → 加入
merged, added, updated = hkp.merge_caches(local, incoming)
assert added == 1 and updated == 1, (added, updated)
assert merged["a:1"]["ms"] == 15, merged["a:1"]
assert merged["b:2"]["ms"] == 20, merged["b:2"]
assert "c:3" in merged

# 空输入不应报错
m2, a2, u2 = hkp.merge_caches(None, None)
assert m2 == {} and a2 == 0 and u2 == 0

# 香港探测三档：publishable 优先于 tcp_reach 优先于其它
nodes = [{"server": f"3.3.3.{i}", "port": 443} for i in range(1, 5)]
b = hkp.pick_batch(nodes, {"nodes": {}}, 2,
                   reachable={"3.3.3.2:443"}, prioritized={"3.3.3.4:443"})
picked = [t[4]["server"] for t in b]
assert picked == ["3.3.3.4", "3.3.3.2"], picked

# 地理位置只做排序偏好：没有 geo 时不改变顺序；有 geo 时同层内亚洲机房优先
import json as _json
nodes = [{"name": "us", "type": "vless", "server": "9.9.9.9", "port": 443},
         {"name": "hk", "type": "vless", "server": "1.1.1.1", "port": 443}]
delays = {id(nodes[0]): 100, id(nodes[1]): 200}

st._GEO = {}
plain = st.select_nodes(nodes, delays, {}, 10)
assert [n["server"] for n in plain] == ["9.9.9.9", "1.1.1.1"], plain   # 纯按延迟

st._GEO = {"1.1.1.1": "HK", "9.9.9.9": "US"}
geo = st.select_nodes(nodes, delays, {}, 10)
assert [n["server"] for n in geo] == ["1.1.1.1", "9.9.9.9"], geo       # 亚洲机房优先
assert st.geo_country(nodes[1], st._GEO) == "HK"
st._GEO = {}

# CDN 前置的节点：探测延迟不可信，应标 [CDN] 且不参与证据排序
st._GEO = {
    "1.1.1.1": {"country": "HK", "asn": "AS999", "org": "Some HK Ltd"},
    "2.2.2.2": {"country": "CA", "asn": "AS13335", "org": "Cloudflare, Inc."},
}
assert st.is_cdn_fronted({"server": "2.2.2.2"}, st._GEO) is True
assert st.is_cdn_fronted({"server": "1.1.1.1"}, st._GEO) is False
assert st.is_cdn_fronted({"server": "3.3.3.3"}, st._GEO) is False   # 未知不算 CDN

nodes = [{"name": "cf", "type": "vless", "server": "2.2.2.2", "port": 443},
         {"name": "hk", "type": "vless", "server": "1.1.1.1", "port": 443}]
hk = {"2.2.2.2:443": {"ms": 2.2, "ts": __import__("time").time(), "node": "hk1.node.check-host.net"},
      "1.1.1.1:443": {"ms": 40.0, "ts": __import__("time").time(), "node": "hk1.node.check-host.net"}}
out = st.select_nodes(nodes, {}, hk, 10)
names = {n["server"]: n["name"] for n in out}
assert "[CDN]" in names["2.2.2.2"], names       # CDN 不标 2.2ms 这种假延迟
assert "[HK 40ms]" in names["1.1.1.1"], names
st._GEO = {}

# 中国大陆 Globalping 结果优先于境外 CI 延迟，但标签必须明确来源
sample = cnl.summarize_measurement({"results": [
    {"probe": {"city": "Beijing", "network": "China Mobile", "asn": 9808},
     "result": {"stats": {"avg": 28.0, "loss": 0, "rcv": 3}}},
    {"probe": {"city": "Guangzhou", "network": "China Telecom", "asn": 4134},
     "result": {"stats": {"avg": 40.0, "loss": 10, "rcv": 3}}},
]})
assert sample["ms"] == 34.0 and sample["loss"] == 5.0, sample
assert sample["reachable"] == 2 and sample["attempted"] == 2, sample

# 大陆三网中一个整点超时，不能被“只统计成功样本”伪装成零丢包
sample_timeout = cnl.summarize_measurement({"results": [
    {"probe": {"city": "Shanghai", "network": "Chinanet"},
     "result": {"status": "finished", "stats": {"avg": 20.0, "loss": 0, "rcv": 3}}},
    {"probe": {"city": "Changsha", "network": "China Unicom"},
     "result": {"status": "finished", "stats": {"avg": None, "loss": 100, "rcv": 0}}},
    {"probe": {"city": "Beijing", "network": "China Mobile"},
     "result": {"status": "finished", "stats": {"avg": 40.0, "loss": 0, "rcv": 3}}},
]})
assert sample_timeout["ms"] == 30.0, sample_timeout
assert sample_timeout["loss"] == 33.3, sample_timeout
assert sample_timeout["reachable"] == 2 and sample_timeout["attempted"] == 3, sample_timeout

# Globalping TCP Ping 必须测真实代理端口，而不是默认的 ICMP / TCP 80
captured = {}
real_request = cnl._request_json
real_poll_interval = cnl.POLL_INTERVAL

def fake_globalping(method, path, payload=None, timeout=12):
    if method == "POST":
        captured.update(payload)
        return {"id": "mock-measurement"}
    return {"status": "finished", "results": [
        {"probe": {"city": "Shanghai", "network": "Chinanet", "asn": 4134},
         "result": {"status": "finished",
                    "stats": {"avg": 31.0, "loss": 0, "rcv": 3}}},
    ]}

try:
    cnl._request_json = fake_globalping
    cnl.POLL_INTERVAL = 0
    measured = cnl._probe_target("2.2.2.2", 24443, 3,
                                 __import__("time").monotonic() + 2)
finally:
    cnl._request_json = real_request
    cnl.POLL_INTERVAL = real_poll_interval
assert captured["target"] == "2.2.2.2", captured
assert captured["measurementOptions"] == {
    "packets": 3, "protocol": "TCP", "port": 24443,
}, captured
assert [x["asn"] for x in captured["locations"]] == [4134, 4837, 9808], captured
assert measured["ms"] == 31.0, measured

nodes = [{"name": "us-fast", "type": "vless", "server": "9.9.9.9", "port": 443},
         {"name": "cn-good", "type": "vless", "server": "1.1.1.1", "port": 443}]
cn_delays = {"1.1.1.1:443": {"ms": 12.0, "loss": 0, "updated": __import__("time").time()}}
out = st.select_nodes(nodes, {id(nodes[0]): 5}, {}, 10, cn=cn_delays)
assert out[0]["server"] == "1.1.1.1", out
assert "[CN 12ms loss 0%]" in out[0]["name"], out[0]["name"]

# 大陆实测有丢包时，低 RTT 不能让节点排到零丢包节点前面
nodes = [{"name": "lossy-fast", "type": "vless", "server": "8.8.8.8", "port": 443},
         {"name": "stable-slow", "type": "vless", "server": "9.9.9.9", "port": 443}]
cn_quality = {
    "8.8.8.8:443": {"ms": 5.0, "loss": 33.3, "reachable": 2, "attempted": 3},
    "9.9.9.9:443": {"ms": 80.0, "loss": 0.0, "reachable": 3, "attempted": 3},
}
out = st.select_nodes(nodes, {}, {}, 10, cn=cn_quality)
assert out[0]["server"] == "9.9.9.9", out
assert st.cn_quality_ok(cn_quality["9.9.9.9:443"])
assert not st.cn_quality_ok({"ms": 430.0, "loss": 0.0,
                             "reachable": 3, "attempted": 3})

# 大陆三网都明确连不上时，必须排在“没测过”之后，并标成超时
nodes = [{"name": "cn-timeout", "type": "vless", "server": "7.7.7.7", "port": 443},
         {"name": "unmeasured", "type": "vless", "server": "6.6.6.6", "port": 443}]
cn_timeout = {
    "7.7.7.7:443": {"ms": None, "loss": 100.0, "reachable": 0, "attempted": 3},
}
out = st.select_nodes(nodes, {id(nodes[1]): 30}, {}, 10, cn=cn_timeout)
assert out[0]["server"] == "6.6.6.6", out
assert out[1]["name"].endswith("[CN 超时]"), out[1]["name"]

# 客户端实测白名单只按端点保存，并能保留同一端点上的多个完整节点身份
feedback_path = "client_verified_test.json"
json.dump({
    "updated": 123,
    "full": [{"server": "202.50.253.18", "port": 19999},
             {"server": "Example.COM", "port": 443}],
    "hk": [{"server": "202.50.253.18", "port": 19999}],
}, open(feedback_path, "w", encoding="utf-8"))
full_keys, hk_keys, feedback_updated = st.load_client_verified(feedback_path)
assert full_keys == {"202.50.253.18:19999", "example.com:443"}, full_keys
assert hk_keys == {"202.50.253.18:19999"} and feedback_updated == 123
same_endpoint = [node("202.50.253.18", 19999, "first"),
                 node("202.50.253.18", 19999, "second"),
                 node("10.0.0.1", 443, "other")]
kept_nodes = st.filter_nodes_by_endpoints(same_endpoint, full_keys)
assert [n["name"] for n in kept_nodes] == ["first", "second"], kept_nodes

print("\n全部断言通过")
