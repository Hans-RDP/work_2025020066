#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 2-2：计算两个整数之和。

运行方式（在 task2 目录下）：
    python3 sum.py

两组验收输入：
    2 3    -> 5
    -2 5   -> 3
"""

# input() 拿到的是字符串，必须用 int() 转成整数才能做加法
a = int(input("请输入第一个整数："))
b = int(input("请输入第二个整数："))

total = a + b
print("两数之和为：{}".format(total))
