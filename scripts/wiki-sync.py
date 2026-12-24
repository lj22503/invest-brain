#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""wiki-sync.py v2 — 把飞书知识库**递归到底**镜像成本地 md（只读，不改飞书）。

v1 只走两层，漏掉了「行业类目的投资逻辑」下面 236 个子节点。
v2 递归全深度，目录按祖先标题建。

用法：
    python wiki-sync.py --dry
    python wiki-sync.py
    python wiki-sync.py --only 行业
"""

import argparse
import json
import os
import re
import subprocess
import time

SPACE = "7619682976598592737"
OUT = r"D:\ObsidianVault\03-Resources\Feishu\投资框架知识库"
STATE = os.path.join(OUT, "_sync_state.json")


def cli(*args):
    p = subprocess.run(["lark-cli", *args, "--as", "user", "--format", "json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", shell=True)
    try:
        return json.loads(p.stdout.strip())
    except Exception:
        return {}


def children(parent=""):
    args = ["wiki", "+node-list", "--space-id", SPACE]
    if parent:
        args += ["--parent-node-token", parent]
    return cli(*args).get("data", {}).get("nodes", [])


def fetch(tok):
    d = cli("docs", "+fetch", "--doc", tok, "--doc-format", "markdown")
    doc = (d.get("data", {}) or {}).get("document", {}) or {}
    return doc.get("content", ""), doc.get("revision_id")


def safe(s):
    s = re.sub(r'[\\/:*?"<>|]', "_", s).strip()
    return s[:70] or "untitled"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    state = {}
    if os.path.exists(STATE):
        try:
            state = json.load(open(STATE, encoding="utf-8"))
        except Exception:
            state = {}

    stats = {"seen": 0, "written": 0, "unchanged": 0, "empty": 0, "nondoc": 0}

    def walk(parent, path):
        for n in children(parent):
            stats["seen"] += 1
            title = n["title"]
            typ = n.get("obj_type", "")
            sub = path + [safe(title)]
            if typ != "docx":
                stats["nondoc"] += 1
            else:
                if not (args.only and args.only not in "/".join(sub)):
                    content, rev = fetch(n["node_token"])
                    body = content.split("\n", 1)[1].strip() if "\n" in content else content.strip()
                    if len(body) <= 20:
                        stats["empty"] += 1
                    elif state.get(n["node_token"]) == rev:
                        stats["unchanged"] += 1
                    elif args.dry:
                        print("  will sync:", "/".join(sub))
                        stats["written"] += 1
                    else:
                        d = os.path.join(OUT, *sub[:-1])
                        os.makedirs(d, exist_ok=True)
                        fn = os.path.join(d, sub[-1] + ".md")
                        if os.path.exists(fn):
                            fn = os.path.join(d, f"{sub[-1]}__{n['node_token'][:6]}.md")
                        fm = ["---", "type: feishu-mirror", f"title: {title}",
                              f"node_token: {n['node_token']}", f"revision: {rev}",
                              f"synced: {time.strftime('%Y-%m-%d %H:%M')}",
                              "source: 飞书知识库 · 燃冰的投资框架实战知识库", "---", ""]
                        with open(fn, "w", encoding="utf-8") as f:
                            f.write("\n".join(fm) + content)
                        state[n["node_token"]] = rev
                        stats["written"] += 1
                        print(f"  + {'/'.join(sub)}  ({len(body)} 字)")
            if n.get("has_child"):
                walk(n["node_token"], sub)

    walk("", [])

    if not args.dry:
        os.makedirs(OUT, exist_ok=True)
        json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n遍历 {stats['seen']} ｜ 写入 {stats['written']} ｜ 未变 {stats['unchanged']} ｜ 空壳 {stats['empty']} ｜ 非文档 {stats['nondoc']}")


if __name__ == "__main__":
    main()
