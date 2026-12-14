#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week3 任务 1：AddTwoInts 客户端

职责：从命令行接收两个整数 -> 等待 /add_two_ints 服务可用 -> 发送请求 -> 打印返回结果。

运行：
    rosrun beginner_tutorials add_two_ints_client.py 7 5
    rosrun beginner_tutorials add_two_ints_client.py -3 10

若不传参数，会交互式提示输入两个整数（方便手工测试）。
"""
import sys

import rospy
from beginner_tutorials.srv import AddTwoInts


def read_ints_from_cli():
    """支持三种调用方式，返回 (a, b)；解析失败时抛出 ValueError。

    1) rosrun 方式：rosrun 把额外参数以 argv 形式传给脚本 -> sys.argv[1:] = ['7','5']
    2) 直接执行：python3 add_two_ints_client.py 7 5        -> sys.argv[1:] = ['7','5']
    3) remap 后残留的 __name:= / __log:= 等参数需要先过滤掉
    """
    args = [a for a in sys.argv[1:] if not a.startswith("__")]
    if len(args) >= 2:
        return int(args[0]), int(args[1])
    # 交互式兜底
    return int(input("请输入第一个整数 a：")), int(input("请输入第二个整数 b："))


def main():
    # 先解析参数：即使参数有错，也不该去连服务
    try:
        a, b = read_ints_from_cli()
    except ValueError:
        rospy.logerr("参数必须是整数，例如：rosrun beginner_tutorials add_two_ints_client.py 7 5")
        return 1

    rospy.init_node("add_two_ints_client")

    service_name = "add_two_ints"
    rospy.loginfo("正在等待服务 %s 上线……", service_name)

    # wait_for_service：阻塞直到服务端注册完成（默认无限等待；可加 timeout=rospy.Duration(10)）
    # 这一步是「服务通信」与「话题通信」的关键差别：客户端必须先确认服务存在，否则调用会抛异常
    try:
        rospy.wait_for_service(service_name, timeout=30.0)
    except rospy.ROSException:
        rospy.logerr("30 秒内没有等到 %s，请确认服务端已启动（rosrun beginner_tutorials add_two_ints_server.py）",
                     service_name)
        return 1

    # ServiceProxy(服务名, 服务类型)：创建客户端句柄
    try:
        add_two_ints = rospy.ServiceProxy(service_name, AddTwoInts)
        # 调用服务：参数顺序与 .srv 中请求字段顺序一致（a, b），同步阻塞直到收到响应
        resp = add_two_ints(a, b)
    except rospy.ServiceException as e:
        rospy.logerr("服务调用失败：%s", e)
        return 1

    # 任务书要求的输出
    rospy.loginfo("%d + %d = %d", a, b, resp.sum)
    print("结果：%d + %d = %d" % (a, b, resp.sum))
    return 0


if __name__ == "__main__":
    sys.exit(main())
