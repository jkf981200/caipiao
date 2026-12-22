#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从中国福利彩票官方网站同步双色球开奖数据。

运行：python update_data.py
输出：data/draws.json 与 seed-data.js（给 index.html 离线首屏使用）

数据只做字段精简，不改动开奖号码和奖金。数据源：
https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice?name=ssq&issueCount=
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice?name=ssq&issueCount="
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Referer": "https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/",
    "Accept": "application/json, text/plain, */*",
}
SOURCE = "中国福利彩票官网（cwl.gov.cn）开奖公告接口"


def fetch() -> list[dict]:
    req = urllib.request.Request(API, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if payload.get("state") != 0:
        raise RuntimeError(f"接口返回失败: {payload.get('message')!r}")
    rows = payload.get("result") or []
    if not rows:
        raise RuntimeError("接口没有返回任何开奖记录")
    return rows


def to_int(value, default: int = 0) -> int:
    try:
        return int(str(value).strip() or default)
    except (TypeError, ValueError):
        return default


def to_row(item: dict) -> list:
    """精简为一行数组，字段顺序见 FIELDS。"""
    issue = str(item["code"]).strip()
    date = str(item["date"]).strip()[:10]
    red = [int(x) for x in str(item["red"]).split(",") if x.strip()]
    blue = int(str(item["blue"]).strip())
    if len(red) != 6 or len(set(red)) != 6 or not all(1 <= n <= 33 for n in red):
        raise ValueError(f"{issue} 红球数据异常: {red!r}")
    if not 1 <= blue <= 16:
        raise ValueError(f"{issue} 蓝球数据异常: {blue!r}")
    if len(date) != 10:
        raise ValueError(f"{issue} 日期异常: {date!r}")

    p1n = p1m = p2n = p2m = 0
    for grade in item.get("prizegrades") or []:
        if grade.get("type") == 1:
            p1n, p1m = to_int(grade.get("typenum")), to_int(grade.get("typemoney"))
        elif grade.get("type") == 2:
            p2n, p2m = to_int(grade.get("typenum")), to_int(grade.get("typemoney"))

    # 2026 年新规则：特别规定期间设置“福运奖”，单注固定 5 元。
    # 官方接口用单独的 fyjMoney/fyjCount 字段返回；为空表示当期未执行特别规定。
    fuyun = 1 if str(item.get("fyjMoney") or "").strip() == "5" else 0

    return [
        issue, date, red, blue,
        to_int(item.get("sales")), to_int(item.get("poolmoney")),
        fuyun, p1n, p1m, p2n, p2m,
    ]


FIELDS = ["issue", "date", "red", "blue", "sales", "pool", "fuyun", "p1n", "p1m", "p2n", "p2m"]


def load_existing() -> dict:
    path = ROOT / "data" / "draws.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main() -> int:
    print("正在请求中国福利彩票官网开奖接口 ...")
    rows = fetch()
    by_issue: dict[str, list] = {}
    for item in rows:
        try:
            row = to_row(item)
        except Exception as exc:  # 单条异常不拖垮整次同步
            print(f"跳过异常记录: {exc}", file=sys.stderr)
            continue
        by_issue[row[0]] = row
    if not by_issue:
        raise RuntimeError("没有可用的开奖记录")
    draws = sorted(by_issue.values(), key=lambda r: int(r[0]), reverse=True)

    old = load_existing()
    old_draws = old.get("draws") or []
    changed = old_draws != draws
    if changed or not old.get("updatedAt"):
        updated_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        payload = {
            "name": "双色球",
            "source": SOURCE,
            "sourceUrl": "https://www.cwl.gov.cn/ygkj/wqkjgg/ssq/",
            "fields": FIELDS,
            "updatedAt": updated_at,
            "draws": draws,
        }
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        (ROOT / "data").mkdir(parents=True, exist_ok=True)
        (ROOT / "data" / "draws.json").write_text(text, encoding="utf-8")
        (ROOT / "seed-data.js").write_text(
            "/* 由 update_data.py 自动生成：官方开奖数据快照，供 index.html 离线首屏使用 */\n"
            "window.SSQ_SEED=" + text + ";\n",
            encoding="utf-8",
        )
        print(f"已更新：{len(draws)} 期，最新 {draws[0][0]}（{draws[0][1]}）")
        print(f"文件：{ROOT / 'data' / 'draws.json'}")
    else:
        print(f"没有新数据：{len(draws)} 期，最新 {draws[0][0]}（{draws[0][1]}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
