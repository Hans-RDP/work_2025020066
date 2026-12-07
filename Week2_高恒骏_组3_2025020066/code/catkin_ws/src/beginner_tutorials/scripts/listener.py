#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 4-4：订阅者 Subscriber（listener）。

运行（需先启动 roscore 与 talker.py）：
    rosrun beginner_tutorials listener.py

行为：
    订阅 chatter 话题，每收到一条就用 rospy.loginfo 打印 "I heard: [...]"。

关于 anonymous=True（任务书要求的一句话说明见实验报告 4.4）：
    True 时节点名会被追加随机后缀（如 listener_12345_1680000000000），
    因此可以同时开多个 listener；改成 False（或删掉该参数）后节点固定叫 /listener，
    ROS1 不允许同名节点共存，第二个启动时 master 会通知第一个关闭，
    第一个 listener 打印 "shutdown request received ... new node registered with same name" 后退出。
"""
import rospy
from std_msgs.msg import String


def callback(data):
    rospy.loginfo("I heard: [%s]", data.data)


def listener():
    rospy.init_node("listener", anonymous=True)
    # queue_size=10：订阅端最多缓存 10 条待处理消息，处理不过来时最早的消息被丢弃
    rospy.Subscriber("chatter", String, callback, queue_size=10)
    # rospy.spin() 让回调持续执行，直到节点被关闭
    rospy.spin()


if __name__ == "__main__":
    listener()
