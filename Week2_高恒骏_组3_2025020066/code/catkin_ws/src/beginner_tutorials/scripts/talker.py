#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 4-4：发布者 Publisher（talker）。

运行（需先启动 roscore）：
    rosrun beginner_tutorials talker.py

行为：
    以 10 Hz 向话题 chatter 发布 std_msgs/String，内容形如 "hello world 1234.56"，
    同时用 rospy.loginfo 把同样的内容打印到终端。
"""
import rospy
from std_msgs.msg import String


def talker():
    # 话题名写相对名 'chatter'，最终解析为 /chatter（无命名空间时）
    pub = rospy.Publisher("chatter", String, queue_size=10)
    rospy.init_node("talker", anonymous=True)
    rate = rospy.Rate(10)  # 10 Hz

    # rospy.is_shutdown() 在节点收到关闭请求（Ctrl+C / 同名节点顶替 / 被 kill）后变为 True
    while not rospy.is_shutdown():
        hello_str = "hello world %s" % rospy.get_time()
        rospy.loginfo(hello_str)
        pub.publish(hello_str)
        rate.sleep()


if __name__ == "__main__":
    try:
        talker()
    except rospy.ROSInterruptException:
        pass
