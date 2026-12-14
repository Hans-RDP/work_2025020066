#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week3 任务 1：AddTwoInts 服务端

职责：注册 /add_two_ints 服务，收到 AddTwoInts 请求后计算 a + b，
      把结果放进响应的 sum 字段返回给客户端；然后继续等待下一次请求。

运行：
    rosrun beginner_tutorials add_two_ints_server.py
"""
import rospy

# 这两个类型由 catkin 在编译时根据 srv/AddTwoInts.srv 自动生成
from beginner_tutorials.srv import AddTwoInts, AddTwoIntsResponse


def handle_add_two_ints(req):
    """服务回调：每收到一次请求执行一次。

    req 是 AddTwoIntsRequest，字段 req.a / req.b；
    返回值必须是 AddTwoIntsResponse（这里用 sum 关键字构造）。
    """
    result = req.a + req.b
    rospy.loginfo("收到请求：a=%d, b=%d  ->  返回 sum=%d", req.a, req.b, result)
    return AddTwoIntsResponse(sum=result)


def main():
    rospy.init_node("add_two_ints_server")          # 节点名
    rospy.loginfo("服务端已启动，等待 /add_two_ints 请求……")

    # Service(服务名, 服务类型, 回调函数)
    # 服务名不加斜杠时是相对名，解析为 /add_two_ints
    rospy.Service("add_two_ints", AddTwoInts, handle_add_two_ints)

    # spin() 让节点进入等待循环：不退出、持续接收请求
    rospy.spin()


if __name__ == "__main__":
    try:
        main()
    except rospy.ROSInterruptException:
        pass
