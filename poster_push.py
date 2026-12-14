# -*- coding: utf-8 -*-
"""在 GitHub Actions 里运行：把当天生成的 4 张海报通过 Server 酱推到微信。

不改动原生成脚本。SendKey 从环境变量 SENDKEY 读取（在 GitHub 仓库的 Secrets 里配置）。
图片用 jsDelivr CDN 链接（国内手机可打开）：
https://cdn.jsdelivr.net/gh/<仓库>@<分支>/output_v4/<文件名>
"""
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

BASE = Path(__file__).resolve().parent
REPO = os.environ.get("GITHUB_REPOSITORY", "")
REF = os.environ.get("GITHUB_REF_NAME", "main")
SENDKEY = os.environ.get("SENDKEY", "")


def log(msg):
    print("[%s] %s" % (dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)


def main():
    if not REPO:
        raise RuntimeError("缺少环境变量 GITHUB_REPOSITORY，请在 GitHub Actions 中运行")
    if not SENDKEY:
        raise RuntimeError("缺少密钥 SENDKEY，请在仓库 Settings > Secrets > Actions 里添加")

    state_file = BASE / "state_v4.json"
    with open(state_file, encoding="utf-8") as f:
        st = json.load(f)
    date_str = st.get("last_date")
    serial = int(st.get("serial", 0))
    if not date_str:
        raise RuntimeError("state_v4.json 里没有 last_date")

    target = dt.date.fromisoformat(date_str)
    days = (dt.date(target.year, 12, 31) - target).days

    files = sorted((BASE / "output_v4").glob("%s_*.jpg" % date_str))
    if len(files) != 4:
        raise RuntimeError("期望 4 张海报，实际 %d 张：%s" % (len(files), files))

    branch = REF or "main"
    cdn_base = "https://cdn.jsdelivr.net/gh/%s@%s/output_v4" % (REPO, branch)

    lines = [
        "**%s 次日海报已生成**" % date_str,
        "",
        "- 倒计时：%d 天" % days,
        "- 每日书籍分享第 %d 讲" % serial,
        "",
    ]
    for p in files:
        url = "%s/%s?t=%d" % (cdn_base, quote(p.name), int(time.time()))
        lines.append("![%s](%s)" % (p.stem, url))
        lines.append("")

    desp = "\n".join(lines)
    title = "每日海报 %s" % date_str

    log("目标日期=%s 倒计时=%d 期数=%d" % (date_str, days, serial))
    log("推送到 Server 酱")
    r = requests.post(
        "https://sctapi.ftqq.com/%s.send" % SENDKEY,
        data={"title": title, "desp": desp},
        timeout=30,
    )
    r.raise_for_status()
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError("Server 酱返回非 JSON：%s" % r.text[:300])
    if data.get("code") != 0:
        raise RuntimeError("Server 酱推送失败：%s" % json.dumps(data, ensure_ascii=False))
    log("完成：4 张海报已推送到微信")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("失败：%s" % e)
        sys.exit(1)
