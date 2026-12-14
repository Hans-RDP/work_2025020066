#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极简 YAML 子集校验（离线环境用，无第三方依赖）。

只支持 .rviz 需要的子集：缩进嵌套的 key: value、key:、列表项 "- xxx"、内联 "{}" "~"、
以及含冒号/分号/中文的裸字符串。足以确认「层级错了 / 少了固定项 / Fixed Frame 写错」。

用法： python check_rviz_yaml.py <file.rviz>
"""
import sys


def _utf8_console():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _scalar(v):
    v = v.strip()
    if v in ("~", "null", ""):
        return None
    if v == "{}":
        return {}
    if v == "[]":
        return []
    return v


def parse(text):
    lines = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        lines.append((len(raw) - len(raw.lstrip(" ")), raw.strip()))

    root = {}
    # 每个栈项：(indent, container)。空值键到底是 dict 还是 list，用下一行判断。
    stack = [(-1, root)]

    for idx, (indent, line) in enumerate(lines):
        while stack and indent <= stack[-1][0]:
            stack.pop()
        if not stack:
            raise ValueError("缩进异常：%r" % line)
        parent = stack[-1][1]

        if line.startswith("- "):
            if not isinstance(parent, list):
                raise ValueError("列表项出现在非列表上下文：%r" % line)
            body = line[2:]
            if ":" in body:
                k, v = body.split(":", 1)
                d = {k.strip(): _scalar(v)}
                parent.append(d)
                # 用列表项自身的缩进入栈：同级后续键（如 "- Class:" 之后的 "Splitter Ratio:"）
                # 要能落回这个字典
                stack.append((indent, d))
            else:
                parent.append(_scalar(body))
            continue

        if not isinstance(parent, dict):
            raise ValueError("键值对出现在非字典上下文：%r" % line)
        if ":" not in line:
            # RViz 会写出 "Tree:\n  {}" 这种空流式集合，是上一行键的「续行」，不是新键
            if line in ("{}", "[]") and stack:
                continue
            raise ValueError("缺少冒号：%r" % line)
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v:
            parent[k] = _scalar(v)
            stack.append((indent, parent))
            continue

        # 空值：看下一行是「更深缩进」还是「同级内容」
        nxt = lines[idx + 1] if idx + 1 < len(lines) else None
        if nxt is not None and nxt[0] > indent:
            child = [] if nxt[1].startswith("- ") else {}
            parent[k] = child
            stack.append((indent, child))
        else:
            parent[k] = None
            stack.append((indent, parent))
    return root


def check(path):
    data = parse(open(path, encoding="utf-8").read())
    problems = []

    gm = data.get("Visualization Manager")
    if not isinstance(gm, dict):
        problems.append("缺少顶层键 'Visualization Manager'")
        return problems

    go = gm.get("Global Options", {})
    if go.get("Fixed Frame") != "odom":
        problems.append("Global Options/Fixed Frame 应为 odom，实际 %r" % go.get("Fixed Frame"))

    displays = gm.get("Displays", [])
    if not isinstance(displays, list):
        problems.append("Visualization Manager/Displays 应是列表")
        displays = []
    names = [d.get("Name") for d in displays if isinstance(d, dict)]
    for need in ("Grid", "TF", "Odometry", "RobotModel"):
        if need not in names:
            problems.append("缺少显示项 %s（现有：%s）" % (need, names))

    for d in displays:
        if not isinstance(d, dict) or d.get("Name") != "Odometry":
            continue
        try:
            keep_i = int(d.get("Keep"))
        except (TypeError, ValueError):
            problems.append("Odometry/Keep 不是整数：%r" % d.get("Keep"))
            keep_i = 0
        if keep_i < 200:
            problems.append("Odometry/Keep=%s 太小，轨迹会很短（建议 ≥ 500）" % d.get("Keep"))
        if d.get("Topic", {}).get("Value") != "/odom":
            problems.append("Odometry 的 Topic 应为 /odom，实际 %r"
                            % d.get("Topic", {}).get("Value"))
    return problems


if __name__ == "__main__":
    _utf8_console()
    p = sys.argv[1]
    try:
        probs = check(p)
    except Exception as e:
        print("[FAIL] YAML 结构解析失败：%s" % e)
        sys.exit(1)
    if probs:
        for x in probs:
            print("[FAIL] " + x)
        sys.exit(1)
    print("[OK] .rviz 结构正确：Fixed Frame=odom，含 Grid/TF/Odometry/RobotModel，"
          "Odometry 订阅 /odom 且 Keep 足够")
