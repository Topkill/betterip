#!/usr/bin/env python3
"""Offline preferred IP filtering from raw/*.csv and raw/*.txt."""
from __future__ import annotations

import argparse
import csv
import ipaddress
import json
import os
import re
import sys
import tempfile
from collections import Counter
from decimal import Decimal, DecimalException
from pathlib import Path

# 地区展示顺序与中文名称
REGION_CN = {
    "HK": "香港", "TW": "台湾", "JP": "日本", "KR": "韩国", "SG": "新加坡",
    "US": "美国", "CA": "加拿大", "UK": "英国", "DE": "德国", "NL": "荷兰",
    "FR": "法国", "CH": "瑞士", "AU": "澳大利亚", "NZ": "新西兰",
    "MY": "马来西亚", "TH": "泰国", "VN": "越南", "PH": "菲律宾", "ID": "印尼",
    "IN": "印度", "MX": "墨西哥", "SE": "瑞典", "FI": "芬兰", "NO": "挪威",
    "DK": "丹麦", "IT": "意大利", "ES": "西班牙", "PT": "葡萄牙", "IE": "爱尔兰",
    "AT": "奥地利", "BE": "比利时", "PL": "波兰", "CZ": "捷克", "RO": "罗马尼亚",
    "HU": "匈牙利", "GR": "希腊", "TR": "土耳其", "RU": "俄罗斯",
    "BR": "巴西", "AR": "阿根廷", "CL": "智利", "CO": "哥伦比亚",
    "AE": "阿联酋", "IL": "以色列", "SA": "沙特", "ZA": "南非",
}
REGIONS = tuple(REGION_CN.keys())

ALIASES = {
    "HK": ("HK", "HONGKONG", "香港", "中国香港", "香港特别行政区"),
    "TW": ("TW", "TAIWAN", "台湾", "中国台湾", "臺灣"),
    "JP": ("JP", "JAPAN", "日本"),
    "KR": ("KR", "KOREA", "SOUTHKOREA", "韩国", "韓國", "大韩民国"),
    "SG": ("SG", "SINGAPORE", "新加坡", "狮城"),
    "US": ("US", "USA", "UNITEDSTATES", "UNITEDSTATESOFAMERICA", "美国", "美國"),
    "CA": ("CA", "CANADA", "加拿大"),
    "UK": ("UK", "GB", "UNITEDKINGDOM", "GREATBRITAIN", "BRITAIN", "ENGLAND", "英国", "英國"),
    "DE": ("DE", "GERMANY", "德国", "德國"),
    "NL": ("NL", "NETHERLANDS", "HOLLAND", "荷兰", "荷蘭"),
    "FR": ("FR", "FRANCE", "法国", "法國"),
    "CH": ("CH", "SWITZERLAND", "瑞士"),
    "AU": ("AU", "AUSTRALIA", "澳大利亚", "澳洲"),
    "NZ": ("NZ", "NEWZEALAND", "新西兰"),
    "MY": ("MY", "MALAYSIA", "马来西亚", "馬來西亞"),
    "TH": ("TH", "THAILAND", "泰国", "泰國"),
    "VN": ("VN", "VIETNAM", "越南"),
    "PH": ("PH", "PHILIPPINES", "菲律宾", "菲律賓"),
    "ID": ("ID", "INDONESIA", "印尼", "印度尼西亚"),
    "IN": ("IN", "INDIA", "印度"),
    "MX": ("MX", "MEXICO", "墨西哥"),
    "SE": ("SE", "SWEDEN", "瑞典"),
    "FI": ("FI", "FINLAND", "芬兰"),
    "NO": ("NO", "NORWAY", "挪威"),
    "DK": ("DK", "DENMARK", "丹麦"),
    "IT": ("IT", "ITALY", "意大利"),
    "ES": ("ES", "SPAIN", "西班牙"),
    "PT": ("PT", "PORTUGAL", "葡萄牙"),
    "IE": ("IE", "IRELAND", "爱尔兰"),
    "AT": ("AT", "AUSTRIA", "奥地利"),
    "BE": ("BE", "BELGIUM", "比利时"),
    "PL": ("PL", "POLAND", "波兰"),
    "CZ": ("CZ", "CZECH", "CZECHIA", "捷克"),
    "RO": ("RO", "ROMANIA", "罗马尼亚"),
    "HU": ("HU", "HUNGARY", "匈牙利"),
    "GR": ("GR", "GREECE", "希腊"),
    "TR": ("TR", "TURKEY", "TURKIYE", "土耳其"),
    "RU": ("RU", "RUSSIA", "俄罗斯"),
    "BR": ("BR", "BRAZIL", "巴西"),
    "AR": ("AR", "ARGENTINA", "阿根廷"),
    "CL": ("CL", "CHILE", "智利"),
    "CO": ("CO", "COLOMBIA", "哥伦比亚"),
    "AE": ("AE", "UAE", "阿联酋"),
    "IL": ("IL", "ISRAEL", "以色列"),
    "SA": ("SA", "SAUDIARABIA", "沙特", "沙特阿拉伯"),
    "ZA": ("ZA", "SOUTHAFRICA", "南非"),
}

COLOS = {
    "HKG": "HK", "TPE": "TW", "KHH": "TW",
    "NRT": "JP", "KIX": "JP", "HND": "JP", "FUK": "JP", "OKA": "JP",
    "ICN": "KR", "GMP": "KR", "PUS": "KR",
    "SIN": "SG",
    "KUL": "MY", "JHB": "MY", "PEN": "MY",
    "BKK": "TH", "CNX": "TH", "HKT": "TH",
    "SGN": "VN", "HAN": "VN", "DAD": "VN",
    "MNL": "PH", "CEB": "PH",
    "CGK": "ID", "DPS": "ID", "SUB": "ID",
    "BOM": "IN", "DEL": "IN", "MAA": "IN", "BLR": "IN", "HYD": "IN", "CCU": "IN",
    "SYD": "AU", "MEL": "AU", "BNE": "AU", "PER": "AU", "ADL": "AU",
    "AKL": "NZ", "CHC": "NZ",
    "LAX": "US", "SJC": "US", "SFO": "US", "SEA": "US", "IAD": "US",
    "DFW": "US", "ORD": "US", "ATL": "US", "EWR": "US", "JFK": "US", "LGA": "US",
    "MIA": "US", "BOS": "US", "DEN": "US", "PHX": "US", "CLT": "US", "IAH": "US",
    "LAS": "US", "PDX": "US", "SLC": "US", "SAN": "US", "MSP": "US", "DTW": "US",
    "MCO": "US", "TPA": "US", "HNL": "US",
    "YYZ": "CA", "YVR": "CA", "YUL": "CA", "YYC": "CA", "YEG": "CA", "YOW": "CA",
    "MEX": "MX", "QRO": "MX", "GDL": "MX", "MTY": "MX",
    "LHR": "UK", "LGW": "UK", "MAN": "UK", "EDI": "UK",
    "FRA": "DE", "MUC": "DE", "DUS": "DE", "BER": "DE", "TXL": "DE", "HAM": "DE",
    "AMS": "NL", "CDG": "FR", "MRS": "FR", "LYS": "FR",
    "ZRH": "CH", "GVA": "CH", "ARN": "SE", "GOT": "SE", "HEL": "FI",
    "OSL": "NO", "CPH": "DK", "MXP": "IT", "FCO": "IT", "VCE": "IT",
    "MAD": "ES", "BCN": "ES", "LIS": "PT", "DUB": "IE", "VIE": "AT",
    "BRU": "BE", "WAW": "PL", "KRK": "PL", "PRG": "CZ", "OTP": "RO",
    "BUD": "HU", "ATH": "GR", "IST": "TR", "ADB": "TR", "ESB": "TR",
    "DME": "RU", "LED": "RU", "SVX": "RU", "VVO": "RU",
    "GRU": "BR", "GIG": "BR", "FOR": "BR", "BSB": "BR", "POA": "BR",
    "EZE": "AR", "SCL": "CL", "BOG": "CO",
    "DXB": "AE", "AUH": "AE", "TLV": "IL", "RUH": "SA", "JED": "SA",
    "JNB": "ZA", "CPT": "ZA",
}

COMMON_PORTS = {80, 443, 2052, 2053, 2082, 2083, 2086, 2087, 2095, 2096, 8080, 8443, 8880}
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
LATENCY_RE = re.compile(rf"^\s*({NUMBER})\s*(ms|us|µs|μs|s|毫秒|微秒|秒)?\s*$", re.I)
TIMED_LABEL_RE = re.compile(rf"^(.+?)-\s*({NUMBER}\s*(?:ms|us|µs|μs|s|毫秒|微秒|秒))$", re.I)
LINE_HEAD_RE = re.compile(r"^(?P<ep>(?:\d{1,3}(?:\.\d{1,3}){3}|\[[0-9a-fA-F:]+\])(?::\d+)?)#(?P<annot>.+)$")
UNIT_FACTORS = {
    "ms": Decimal(1), "毫秒": Decimal(1),
    "s": Decimal(1000), "秒": Decimal(1000),
    "us": Decimal(".001"), "µs": Decimal(".001"), "μs": Decimal(".001"), "微秒": Decimal(".001"),
}


def norm_text(value: str) -> str:
    return re.sub(r"[\s_\-:：/()（）]+", "", value).upper()


COUNTRIES = {norm_text(alias): r for r, aliases in ALIASES.items() for alias in aliases}


def parse_latency(value: str, *, allow_bare: bool = True, default_unit: str = "ms") -> Decimal | None:
    m = LATENCY_RE.fullmatch(value)
    if not m or (not allow_bare and not m[2]):
        return None
    try:
        num = Decimal(m[1])
        if num <= 0:
            return None
        res = num * UNIT_FACTORS[(m[2] or default_unit).lower()]
    except (DecimalException, KeyError):
        return None
    if not res.is_finite() or res <= 0 or res > Decimal("1e12") or res.adjusted() < -12:
        return None
    return res


def format_latency(value: Decimal) -> str:
    return format(value, "f").rstrip("0").rstrip(".") if value != value.to_integral() else str(int(value))


def parse_region(value: str, *, allow_colo: bool = True) -> str | None:
    value = value.strip()
    if not value:
        return None
    m = TIMED_LABEL_RE.fullmatch(value)
    if m:
        value = m[1]
    country = COUNTRIES.get(norm_text(value))
    if country:
        return country
    tokens = [t for t in re.split(r"[-/#|]+", value.upper()) if t]
    if not tokens or any(norm_text(t) not in COUNTRIES and norm_text(t) not in COLOS
                         and parse_latency(t, allow_bare=False) is None for t in tokens):
        return None
    ntokens = [norm_text(t) for t in tokens]
    cs = {COUNTRIES[t] for t in ntokens if t in COUNTRIES}
    if len(cs) == 1:
        return next(iter(cs))
    if len(cs) > 1:
        return None
    if allow_colo:
        rs = {COLOS[t] for t in ntokens if t in COLOS}
        if len(rs) == 1:
            return next(iter(rs))
    return None


def parse_annotation(annot: str) -> tuple[str | None, Decimal | None, bool]:
    annot = annot.strip()
    m = TIMED_LABEL_RE.fullmatch(annot)
    if m:
        return parse_region(m[1]), parse_latency(m[2], allow_bare=False), True
    return parse_region(annot), None, False


def parse_port(value: str) -> int:
    v = value.strip()
    if not re.fullmatch(r"[0-9]{1,5}", v):
        raise ValueError("invalid_port")
    p = int(v)
    if not 1 <= p <= 65535:
        raise ValueError("invalid_port")
    return p


def parse_ip(value: str):
    v = value.strip()
    if v.startswith("[") and v.endswith("]"):
        v = v[1:-1]
    if "%" in v:
        raise ValueError("invalid_ip")
    try:
        ip = ipaddress.ip_address(v)
    except ValueError:
        raise ValueError("invalid_ip") from None
    if not ip.is_global or ip.is_multicast or ip.is_unspecified or ip.is_loopback:
        raise ValueError("non_public_ip")
    return ip


def parse_endpoint(value: str, port_value: str | None = None) -> tuple[str, str]:
    address, _, annotation = value.strip().partition("#")
    if port_value is not None and str(port_value).strip():
        port = parse_port(str(port_value))
        try:
            combined, _ = parse_endpoint(address)
        except ValueError:
            combined = None
        if combined is not None:
            if int(combined.rsplit(":", 1)[1]) != port:
                raise ValueError("port_conflict")
            return combined, annotation
        ip = parse_ip(address)
    else:
        if address.startswith("["):
            m = re.fullmatch(r"\[([^\]]+)\]:([^:]+)", address)
            if not m:
                raise ValueError("invalid_endpoint")
            host, port_text = m.groups()
        else:
            if address.count(":") != 1:
                raise ValueError("missing_or_invalid_port")
            host, port_text = address.split(":")
        ip = parse_ip(host)
        port = parse_port(port_text)
    return (f"[{ip}]:{port}" if ip.version == 6 else f"{ip}:{port}"), annotation


def header_kind(value: str) -> str | None:
    name = norm_text(value)
    if name in {"IPPORT", "ENDPOINT", "ADDRESSPORT", "地址端口", "IP端口"}:
        return "endpoint"
    if name in {"IP", "IPADDRESS", "ADDRESS", "IP地址", "地址"}:
        return "ip"
    if name in {"PORT", "端口", "端口号"}:
        return "port"
    if name in {"源IP位置", "源IP地区", "源IP国家", "源IP归属地", "IP所属地区", "IP位置", "IP地区", "IP国家",
                "SOURCEIPLOCATION", "SOURCEIPCOUNTRY", "SOURCEIPREGION", "SOURCECOUNTRY", "源地址地区"}:
        return "source_region"
    if name in {"REGION", "REGIONCODE", "COUNTRY", "COUNTRYCODE", "COUNTRYREGION", "国家", "国家代码", "地区", "国家地区", "位置", "地理位置"}:
        return "region"
    if name in {"COLO", "COLOCATION", "DATACENTER", "DATACENTRE", "数据中心", "机房", "落地", "落地地区", "落地位置", "落地国家", "落地COLO"}:
        return "colo"
    if any(t in name for t in ("LATENCY", "DELAY", "RTT", "延迟", "时延")):
        return "latency"
    if any(t in name for t in ("SPEED", "DOWNLOAD", "UPLOAD", "LOSS", "PERCENT", "速度", "速率", "丢包", "百分比", "成功率", "带宽")):
        return "ignore"
    return None


def header_unit(value: str) -> str:
    m = re.search(r"[（(\[]\s*(ms|us|µs|μs|s|毫秒|微秒|秒)\s*[）)\]]", value, re.I)
    return m[1].lower() if m else "ms"


def read_lines_auto(path: Path) -> list[str]:
    for enc in ("utf-8-sig", "gb18030"):
        try:
            with path.open(encoding=enc) as f:
                return [ln.strip() for ln in f if ln.strip()]
        except UnicodeDecodeError:
            continue
    with path.open(encoding="utf-8", errors="ignore") as f:
        return [ln.strip() for ln in f if ln.strip()]


def split_table(lines: list[str]) -> tuple[list[list[str]], str]:
    sample = "\n".join(lines[:20])
    for delim in (",", ";", "\t", "|"):
        if delim in sample:
            try:
                rows = [r for r in csv.reader(lines, delimiter=delim) if any(c.strip() for c in r)]
                if rows:
                    return rows, delim
            except csv.Error:
                continue
    rows = [re.split(r"\s+", ln.strip()) for ln in lines if ln.strip()]
    return rows, "whitespace"


def parse_file(filepath: Path, dropped: Counter) -> list[tuple[str, str, Decimal | None]]:
    raw_lines = read_lines_auto(filepath)
    if not raw_lines:
        print(f"[{filepath}] 空文件，已跳过")
        return []

    records = []
    sample_lines = raw_lines[:20]
    has_col_delim = any(d in "\n".join(sample_lines) for d in (",", ";", "\t", "|"))
    line_hits = sum(1 for ln in sample_lines if LINE_HEAD_RE.match(ln))

    # 1. 纯单行拼接格式: IP:PORT#地区-延迟ms
    if not has_col_delim and line_hits >= max(1, (len(sample_lines) + 1) // 2):
        print(f"[{filepath}] 识别格式: 单行文本 (IP:端口#地区-延迟)")
        for ln in raw_lines:
            try:
                ep, annot = parse_endpoint(ln)
            except ValueError as e:
                dropped[str(e)] += 1
                continue
            region, latency, has_lat = parse_annotation(annot)
            if region is None:
                dropped["unknown_region"] += 1
                continue
            if has_lat and latency is None:
                dropped["invalid_latency"] += 1
                continue
            records.append((ep, region, latency))
        return records

    # 2. 多列表格格式
    rows, delim = split_table(raw_lines)
    if not rows:
        return []
    kinds0 = [header_kind(c) for c in rows[0]]
    has_header = any(k in {"endpoint", "ip"} for k in kinds0) or sum(k is not None for k in kinds0) >= 2
    header = [c.strip() for c in rows[0]] if has_header else None
    data_rows = rows[1:] if has_header else rows
    if not data_rows:
        return []

    width = max([len(header or [])] + [len(r) for r in data_rows])
    kinds = {i: header_kind(name) for i, name in enumerate(header or [])}
    cols = {i: [r[i].strip() for r in data_rows if i < len(r) and r[i].strip()] for i in range(width)}

    def count_valid(idx: int, fn) -> int:
        ok = 0
        for v in cols[idx]:
            try:
                ok += fn(v) is not None
            except ValueError:
                pass
        return ok

    def best_col(candidates: list[int], scorer) -> int | None:
        scored = [(scorer(i), i) for i in candidates]
        scored = [(s, i) for s, i in scored if s > 0]
        return max(scored)[1] if scored else None

    ep_col = next((i for i, k in kinds.items() if k == "endpoint"), None)
    if ep_col is None:
        ep_col = next((i for i, k in kinds.items() if k == "ip"), None)
    if ep_col is None:
        avail = [i for i in cols if not kinds.get(i)]
        ep_col = best_col(avail, lambda i: count_valid(i, parse_endpoint))
        if ep_col is None:
            ep_col = best_col(avail, lambda i: count_valid(i, parse_ip))
    if ep_col is None:
        print(f"[{filepath}] 未识别到有效的 IP 列，已跳过")
        return []

    used = {ep_col}
    port_col = next((i for i, k in kinds.items() if k == "port" and i not in used), None)
    if port_col is None and count_valid(ep_col, parse_endpoint) == 0:
        avail = [i for i in cols if i not in used and not kinds.get(i)]
        port_col = best_col(avail, lambda i: count_valid(i, parse_port))
    if port_col is not None:
        used.add(port_col)

    reg_col = None
    for rk in ("source_region", "region", "colo"):
        reg_col = next((i for i, k in kinds.items() if k == rk and i not in used), None)
        if reg_col is not None:
            break
    if reg_col is None:
        avail = [i for i in cols if i not in used and not kinds.get(i)]
        reg_col = best_col(avail, lambda i: count_valid(i, lambda x: parse_region(x, allow_colo=False)))
        if reg_col is None and not any("#" in v and parse_region(v.partition("#")[2], allow_colo=False) for v in cols[ep_col][:20]):
            reg_col = best_col(avail, lambda i: count_valid(i, parse_region))
    if reg_col is not None:
        used.add(reg_col)

    lat_col = next((i for i, k in kinds.items() if k == "latency" and i not in used), None)
    if lat_col is None:
        avail = [i for i in cols if i not in used and not kinds.get(i)]
        lat_col = best_col(avail, lambda i: count_valid(i, lambda x: parse_latency(x, allow_bare=False)))
        if lat_col is None:
            def bare_lat_score(i: int) -> int:
                vals = cols[i]
                if not vals:
                    return 0
                non_port = sum(1 for v in vals if parse_latency(v) is not None and not (v.isdigit() and int(v) in COMMON_PORTS))
                return non_port if non_port * 2 >= len(vals) else 0
            lat_col = best_col(avail, bare_lat_score)

    lat_unit = header_unit(header[lat_col]) if header and lat_col is not None and lat_col < len(header) else "ms"
    print(f"[{filepath}] 分隔符: {repr(delim)} | 表头: {has_header} | 列映射 -> EP:{ep_col} Port:{port_col} Region:{reg_col} Latency:{lat_col}({lat_unit})")

    for row in data_rows:
        if ep_col >= len(row) or not row[ep_col].strip():
            continue
        try:
            p_val = row[port_col] if port_col is not None and port_col < len(row) else None
            ep, annot = parse_endpoint(row[ep_col], p_val)
        except ValueError as e:
            dropped[str(e)] += 1
            continue

        annot_reg, annot_lat, has_annot_lat = parse_annotation(annot) if annot else (None, None, False)

        if reg_col is not None:
            raw_reg = row[reg_col] if reg_col < len(row) else ""
            region = parse_region(raw_reg)
        else:
            region = annot_reg
        if region is None:
            dropped["unknown_region"] += 1
            continue

        if lat_col is not None:
            raw_lat = row[lat_col] if lat_col < len(row) else ""
            latency = parse_latency(raw_lat, default_unit=lat_unit)
            if latency is None:
                dropped["invalid_or_missing_latency"] += 1
                continue
        elif has_annot_lat:
            if annot_lat is None:
                dropped["invalid_or_missing_latency"] += 1
                continue
            latency = annot_lat
        else:
            latency = None

        records.append((ep, region, latency))
    return records


def atomic_write(output: Path, lines: list[str]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            prefix=f".{output.name}.", suffix=".tmp",
            dir=output.parent, delete=False,
        ) as f:
            tmp_path = Path(f.name)
            f.write("\n".join(lines) + ("\n" if lines else ""))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, output)
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("raw"))
    parser.add_argument("--output", type=Path, default=Path("api/preferred.txt"))
    parser.add_argument("--per-region", type=int, default=10)
    args = parser.parse_args(argv)

    per_region = args.per_region if args.per_region > 0 else 10
    if not args.input_dir.exists():
        print(f"错误: 目录 {args.input_dir} 不存在", file=sys.stderr)
        return 1

    input_files = sorted(
        p for p in args.input_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".csv", ".txt"}
    )
    if not input_files:
        print(f"错误: {args.input_dir}/ 下未找到任何 .csv 或 .txt 文件", file=sys.stderr)
        return 1

    dropped = Counter()
    all_records = []
    for fp in input_files:
        all_records.extend(parse_file(fp, dropped))

    best = {}
    conflicts = set()
    for ep, region, latency in all_records:
        if ep in best:
            prev_reg, prev_lat = best[ep]
            if prev_reg != region:
                conflicts.add(ep)
            new_key = (0, latency) if latency is not None else (1, Decimal(0))
            old_key = (0, prev_lat) if prev_lat is not None else (1, Decimal(0))
            if new_key < old_key:
                best[ep] = (region, latency)
            dropped["duplicate_endpoint"] += 1
        else:
            best[ep] = (region, latency)

    if conflicts:
        dropped["region_conflict_endpoints"] = len(conflicts)

    usable = [(ep, reg, lat) for ep, (reg, lat) in best.items() if ep not in conflicts]

    lines_out = []
    region_counts = {}
    for reg in REGIONS:
        group = sorted(
            (item for item in usable if item[1] == reg),
            key=lambda x: ((0, x[2]) if x[2] is not None else (1, Decimal(0)), x[0]),
        )[:per_region]
        if not group:
            continue
        cn = REGION_CN[reg]
        region_counts[f"{cn}({reg})"] = len(group)
        for ep, _, lat in group:
            if lat is not None:
                lines_out.append(f"{ep}#{cn}-{format_latency(lat)}ms")
            else:
                lines_out.append(f"{ep}#{cn}")

    if not lines_out:
        summary = {
            "files": [str(p) for p in input_files],
            "parsed": len(all_records),
            "selected": 0,
            "dropped": dict(dropped),
        }
        print("错误: 没有筛选出任何有效节点，已保留原订阅文件不做覆盖。", file=sys.stderr)
        print(json.dumps(summary, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    atomic_write(args.output, lines_out)

    summary = {
        "per_region_limit": per_region,
        "files": [str(p) for p in input_files],
        "parsed_total": len(all_records),
        "unique_usable": len(usable),
        "selected_total": len(lines_out),
        "regions": region_counts,
        "dropped": dict(dropped),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())