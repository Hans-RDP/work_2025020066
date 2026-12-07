#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 5-3：用 Python 程序控制小乌龟画圆。

前置条件：
    1) roscore 已启动；
    2) rosrun turtlesim turtlesim_node 已启动；
    3) 任务 5-2 里的 rostopic pub -r 2 ... 已经按 Ctrl+C 停止，
       否则两路速度指令会互相叠加。

运行：
    rosrun beginner_tutorials draw_circle.py
    # 或先用 rosrun 前确认可执行权限：chmod +x draw_circle.py

原理：
    线速度 linear.x = v 与角速度 angular.z = w 同时非零且恒定时，乌龟做匀速圆周运动，
    半径 r = v / w，周期 T = 2*pi / w。
    本例 v = 1.0 m/s, w = 1.0 rad/s -> r = 1.0 m, T ≈ 6.28 s。
"""
import rospy
from geometry_msgs.msg import Twist


def draw_circle():
    rospy.init_node("draw_circle", anonymous=True)

    # 速度话题的完整名称（绝对名，避免与命名空间混淆）
    pub = rospy.Publisher("/turtle1/cmd_vel", Twist, queue_size=10)
    rate = rospy.Rate(10)  # 10 Hz，持续发送

    v = rospy.get_param("~linear_speed", 1.0)   # 可 rosrun ... _linear_speed:=2.0 覆盖
    w = rospy.get_param("~angular_speed", 1.0)

    twist = Twist()
    twist.linear.x = v
    twist.linear.y = 0.0
    twist.linear.z = 0.0
    twist.angular.x = 0.0
    twist.angular.y = 0.0
    twist.angular.z = w

    rospy.loginfo("开始画圆：linear.x=%.2f m/s, angular.z=%.2f rad/s", v, w)
    rospy.loginfo("理论半径 r = v/w = %.2f m, 周期 T = 2*pi/w ≈ %.2f s", v / w, 6.283185307179586 / w)

    while not rospy.is_shutdown():
        pub.publish(twist)
        rate.sleep()


if __name__ == "__main__":
    try:
        draw_circle()
    except rospy.ROSInterruptException:
        pass
