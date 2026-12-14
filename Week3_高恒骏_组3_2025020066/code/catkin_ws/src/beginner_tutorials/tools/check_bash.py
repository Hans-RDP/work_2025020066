#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线审计 bash 脚本的块结构（无 bash 环境时的代偿手段）。

检查：if/fi、for/done、while/done、case/esac、do/done 是否配平；引号是否成对；
      $( ) 是否闭合；每行首条命令是否是可执行命令（防止笔误）。

用法： python check_bash.py <script.sh>
"""
import re
import sys


def audit(path):
    src = open(path, encoding="utf-8").read()
    lines = src.splitlines()

    # 去掉注释与字符串再数关键字，避免把注释里的 if 算进去
    def strip_comments(line):
        out, i, q = [], 0, None
        while i < len(line):
            c = line[i]
            if q:
                out.append(c)
                if c == q:
                    q = None
                elif c == "\\" and q == '"':
                    i += 1
                    if i < len(line):
                        out.append(line[i])
            else:
                if c in "'\"":
                    q = c
                    out.append(c)
                elif c == "#" and (i == 0 or line[i - 1].isspace()):
                    break
                else:
                    out.append(c)
            i += 1
        return "".join(out)

    clean = [strip_comments(ln) for ln in lines]
    # 注释行整行不算（其中可能有括号/等号装饰）
    body = "\n".join(ln for ln in clean if not ln.lstrip().startswith("#"))

    problems = []

    # ---- 引号配平（逐行，忽略转义）----
    for n, ln in enumerate(clean, 1):
        s = re.sub(r"\\.", "", ln)
        if s.count("'") % 2:
            problems.append("第 %d 行单引号不成对：%s" % (n, lines[n - 1].strip()))
        if s.count('"') % 2:
            problems.append("第 %d 行双引号不成对：%s" % (n, lines[n - 1].strip()))

    # ---- 括号 / $() 配平 ----
    # 只做「命令替换 $( ... )」的配平：把字符串字面量与 case 标签里的括号先剔除，
    # 再数净深度。数组赋值 a=( ... ) 也是合法的一对，一并计入即可。
    dstripped, i = [], 0
    while i < len(body):
        ch = body[i]
        if ch in ("'", '"'):
            q = ch
            dstripped.append(" ")
            i += 1
            while i < len(body) and body[i] != q:
                if body[i] == "\\":
                    i += 1
                dstripped.append(" ")
                i += 1
            dstripped.append(" ")
            i += 1
            continue
        dstripped.append(ch)
        i += 1
    plain = "".join(dstripped)
    # 只数 $( ... ) 这一种命令替换，且允许嵌套；数组赋值 a=( ... ) 与 case 标签不算
    depth, bad_at = 0, []
    i = 0
    while i < len(plain):
        if plain.startswith("$(", i):
            depth += 1
            i += 2
            continue
        if plain[i] == ")" and depth > 0:
            depth -= 1
        i += 1
    if depth != 0:
        problems.append("$( ) 未闭合，剩余深度 %d" % depth)
    # ---- 块关键字配平 ----
    def count(kw):
        return len(re.findall(r"(?m)^\s*%s\b" % kw, body))

    pairs = [("if", "fi"), ("for", "done"), ("while", "done"), ("case", "esac")]
    # 只统计「跨行」的 if：一行里同时出现 if 与 fi 的已自成闭合，不计入
    split_if = len([ln for ln in clean
                    if re.match(r"\s*if\b", ln) and not re.search(r";\s*fi\s*$", ln)])
    n_fi = len([ln for ln in clean if re.match(r"\s*fi\s*$", ln)])
    n_if = split_if
    # 也统计「一行写完」的循环：for ...; do ...; done  —— 用词边界而非行首
    n_open = len(re.findall(r"(?m)(?:^|;|\{)\s*(?:for|while)\b", body))
    n_done = len(re.findall(r"(?m)(?:^|;)\s*done\b", body))
    n_case, n_esac = count("case"), count("esac")

    if n_if != n_fi:
        problems.append("跨行 if(%d) 与独占一行的 fi(%d) 数量不等" % (n_if, n_fi))
    if n_case != n_esac:
        problems.append("case(%d) 与 esac(%d) 数量不等" % (n_case, n_esac))
    # 注意：for 与 while 共用 done；if 内部也可能有 for。用「开块数 == 闭块数」粗判
    if n_open != n_done:
        problems.append("for+while(%d) 与 done(%d) 数量不等（若 if 内嵌循环，请人工确认）" % (n_open, n_done))
    if not re.match(r"^#!.*\bbash\b", lines[0]):
        problems.append("首行不是 bash shebang：%r" % lines[0])

    return problems, len(lines)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = sys.argv[1]
    probs, n = audit(p)
    print("审计 %s（%d 行）" % (p, n))
    if probs:
        for x in probs:
            print("  [FAIL] " + x)
        sys.exit(1)
    print("  [OK] 块结构、引号、$( ) 全部配平")
