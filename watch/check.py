#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JEPA 交付监控（GitHub Actions 版）

监控对象：浙江大学 JEPA 方向博士生 Junhan Sun
        X: @DavidSunok47   GitHub: DavidSunok   HuggingFace: DavidSunok

监控目标：他 2026-12-13 承诺的「彻底解决 JEPA 并开源」是否已真实交付。
判据（任一命中即推送）：
  1. GitHub 出现新仓库
  2. 任一已有仓库的 pushed_at 晚于基线（= 有新代码推送）
  3. HuggingFace 出现新模型 / 新数据集
  4. arXiv 出现他署名的新论文

只用 Python 标准库，无需 pip install。
"""

import datetime
import json
import os
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

GH_USER = "DavidSunok"
STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
TOKEN = os.environ.get("DINGTALK_TOKEN", "").strip()
UA = {"User-Agent": "jepa-watch/1.0 (+https://github.com)"}
TIMEOUT = 25


# ---------------------------------------------------------------- 基础工具
def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def fetch_json(url):
    return json.loads(fetch(url).decode("utf-8", "replace"))


def push_dingtalk(text):
    """发钉钉。消息必须含关键词 JEPA，否则机器人关键词校验会拒发。"""
    if not TOKEN:
        print("[dingtalk] 未配置 DINGTALK_TOKEN，跳过发送")
        return False
    body = json.dumps(
        {"msgtype": "text", "text": {"content": text}}, ensure_ascii=False
    ).encode("utf-8")
    url = "https://oapi.dingtalk.com/robot/send?access_token=" + TOKEN
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json;charset=utf-8", **UA}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.loads(r.read().decode("utf-8", "replace"))
        print("[dingtalk]", res)
        return res.get("errcode") == 0
    except Exception as e:  # 网络抖动时重试一次
        print("[dingtalk] 首次失败:", e, "重试中")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                res = json.loads(r.read().decode("utf-8", "replace"))
            print("[dingtalk] 重试结果:", res)
            return res.get("errcode") == 0
        except Exception as e2:
            print("[dingtalk] 重试仍失败:", e2)
            return False


# ---------------------------------------------------------------- 各项检查
def check_github(state, alerts):
    """返回 True 表示基线有变化（需要写回 state）。"""
    changed = False
    try:
        repos = fetch_json(
            "https://api.github.com/users/%s/repos?sort=pushed&per_page=100" % GH_USER
        )
    except Exception as e:
        print("[github] 拉取失败:", e)
        return False

    if not isinstance(repos, list):
        print("[github] 返回异常:", str(repos)[:200])
        return False

    known = state.setdefault("repos", {})

    for r in repos:
        name = r.get("full_name", "")
        pushed = r.get("pushed_at") or ""
        if not name:
            continue

        if name not in known:
            alerts.append(
                "【新仓库】%s\n创建于 %s，最后推送 %s\n%s"
                % (name, r.get("created_at", "?"), pushed or "?", r.get("html_url", ""))
            )
            known[name] = pushed
            changed = True
        elif pushed and pushed > known[name]:
            alerts.append(
                "【新代码推送】%s\npushed_at %s → %s\nhttps://github.com/%s"
                % (name, known[name] or "?", pushed, name)
            )
            known[name] = pushed
            changed = True

    print("[github] 检查 %d 个仓库，最新 push: %s" % (
        len(repos), max((r.get("pushed_at") or "") for r in repos) if repos else "-"))
    return changed


def check_huggingface(state, alerts):
    changed = False
    for kind, label in (("models", "模型"), ("datasets", "数据集")):
        key = "hf_" + kind
        try:
            items = fetch_json(
                "https://huggingface.co/api/%s?author=%s" % (kind, GH_USER)
            )
        except Exception as e:
            print("[hf/%s] 跳过（%s）" % (kind, e))
            continue

        ids = []
        if isinstance(items, list):
            for it in items:
                if isinstance(it, dict) and it.get("id"):
                    ids.append(it["id"])

        old = state.get(key)
        if old is None:  # 首次运行只记录基线，不报警
            state[key] = ids
            changed = True
            print("[hf/%s] 建立基线 %d 条" % (kind, len(ids)))
            continue

        for i in ids:
            if i not in old:
                alerts.append(
                    "【HuggingFace 新%s】%s\nhttps://huggingface.co/%s"
                    % (label, i, i)
                )
                changed = True
        if ids != old:
            state[key] = ids
            changed = True
        print("[hf/%s] 当前 %d 条" % (kind, len(ids)))
    return changed


def check_arxiv(state, alerts):
    changed = False
    seeded = state.get("seeded_at", "2026-12-14T06:18:00Z")
    seen = state.setdefault("arxiv_ids", [])

    queries = [
        'au:"Junhan Sun"',
        'au:"Sun, Junhan"',
    ]
    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

    for q in queries:
        url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode(
            {
                "search_query": q,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
                "max_results": "20",
            }
        )
        try:
            raw = fetch(url)
        except Exception as e:
            print("[arxiv] 跳过 %s（%s）" % (q, e))
            continue

        try:
            root = ET.fromstring(raw)
        except Exception as e:
            print("[arxiv] 解析失败:", e)
            continue

        entries = root.findall("a:entry", ns)
        print("[arxiv] 查询 %s 命中 %d 条" % (q, len(entries)))

        for e in entries:
            id_url = (e.findtext("a:id", default="", namespaces=ns) or "").strip()
            pub = (e.findtext("a:published", default="", namespaces=ns) or "").strip()
            title = " ".join(
                (e.findtext("a:title", default="", namespaces=ns) or "").split()
            )
            if not id_url:
                continue
            # 只报 seeded_at 之后发布的新论文，避免把历史论文当成新闻
            if pub and pub > seeded and id_url not in seen:
                alerts.append("【arXiv 新论文】%s\n发布于 %s\n%s" % (title, pub, id_url))
                seen.append(id_url)
                changed = True

    return changed


# ---------------------------------------------------------------- 主流程
def main():
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            state = json.load(f)
    except Exception as e:
        print("state.json 读取失败:", e)
        sys.exit(1)

    alerts = []
    changed = False

    changed |= check_github(state, alerts) or False
    changed |= check_huggingface(state, alerts) or False
    changed |= check_arxiv(state, alerts) or False

    if alerts:
        body = "【JEPA 监控】检测到新进展\n\n" + "\n\n".join(alerts[:6])
        if len(alerts) > 6:
            body += "\n\n…另有 %d 条，见仓库 state.json" % (len(alerts) - 6)
        body += "\n\n—— 自动巡检，只报「有没有」，不做技术判断。"
        body += "\n要分析这批东西是真实突破还是局部改进，回 WorkBuddy 问一句就行。"
        ok = push_dingtalk(body)
        print("[result] 命中 %d 条，推送%s" % (len(alerts), "成功" if ok else "失败"))
        if not ok:
            # 推送失败时不写回基线，下一轮会重试，避免漏报
            print("[result] 基线未更新，下轮重试")
            return
    else:
        print("[result] 无新进展")

    if changed:
        state["last_change"] = datetime.datetime.now(
            datetime.timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
        print("[result] state.json 已更新")


if __name__ == "__main__":
    main()
