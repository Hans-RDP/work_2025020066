#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week3 任务 2：订阅 /turtle1/pose，发布 odom -> base_link 动态 TF

物理含义：
    turtlesim 的 pose 给出小乌龟（= 车体 base_link）在仿真世界里的位置和朝向。
    本周以「第一帧 pose 的 (x, y)」作为 odom 原点，所以：
        odom 坐标系 = 起点坐标系（随时间不动）
        base_link 坐标系 = 车体坐标系（跟着乌龟走）
    TF 里的平移 = 当前位姿 - 第一帧位姿；旋转 = 乌龟当前偏航角（第一帧朝向视为 0）。

为什么平移要减原点、旋转不减：
    偏航角是「相对起点」的转角，第一帧假设朝向 0 即可；而位置必须相对起点，
    否则 odom 原点会被放在乌龟第一帧所在处之外的地方，读出来的坐标会整体偏移。

运行：
    rosrun beginner_tutorials pose_to_tf.py
    rosrun beginner_tutorials pose_to_tf.py _pose_topic:=/turtle1/pose   # 换订阅话题
"""
import math

import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped
from turtlesim.msg import Pose


class PoseToTf:
    def __init__(self):
        # ---------- 参数（私有参数，命令行用 _xxx:= 覆盖） ----------
        self.pose_topic = rospy.get_param("~pose_topic", "/turtle1/pose")
        self.parent_frame = rospy.get_param("~parent_frame", "odom")
        self.child_frame = rospy.get_param("~child_frame", "base_link")
        self.verbose = rospy.get_param("~verbose", False)

        # ---------- 原点（第一帧） ----------
        self.origin_x = None      # 第一帧的 x
        self.origin_y = None      # 第一帧的 y
        self.origin_yaw = None    # 第一帧的 yaw（本周固定按 0 处理，仅记录）

        # ---------- TF 广播器 ----------
        # TransformBroadcaster 内部维护一个 /tf 发布者，sendTransform() 每调一次发一条
        self.broadcaster = tf2_ros.TransformBroadcaster()
        self.tf_msg = TransformStamped()
        self.tf_msg.header.frame_id = self.parent_frame   # 父坐标系
        self.tf_msg.child_frame_id = self.child_frame     # 子坐标系

        # ---------- 订阅 ----------
        # queue_size=1：位姿只需要最新的，积压旧数据反而会让 TF 滞后
        self.sub = rospy.Subscriber(self.pose_topic, Pose, self.pose_callback, queue_size=1)

        rospy.loginfo("pose_to_tf 已启动：%s -> %s，订阅 %s",
                      self.parent_frame, self.child_frame, self.pose_topic)
        rospy.loginfo("等待第一帧位姿以确定 odom 原点……（请用 turtle_teleop_key 控制乌龟）")

    @staticmethod
    def yaw_to_quaternion(yaw):
        """绕 Z 轴偏航角 -> 四元数 (x, y, z, w)。

        平面运动只有 yaw，所以：
            qx = 0, qy = 0
            qz = sin(yaw/2)
            qw = cos(yaw/2)
        """
        return 0.0, 0.0, math.sin(yaw * 0.5), math.cos(yaw * 0.5)

    def pose_callback(self, msg):
        # ---------- 第一帧：锁存原点 ----------
        if self.origin_x is None:
            self.origin_x, self.origin_y, self.origin_yaw = msg.x, msg.y, msg.theta
            rospy.loginfo("已锁存 odom 原点：x=%.4f, y=%.4f, theta=%.4f",
                          msg.x, msg.y, msg.theta)

        # ---------- 相对起点的平面变换 ----------
        dx = msg.x - self.origin_x
        dy = msg.y - self.origin_y
        # theta 归一到 (-pi, pi]，避免连续转圈时数值越界
        yaw = math.atan2(math.sin(msg.theta - self.origin_yaw),
                         math.cos(msg.theta - self.origin_yaw))
        qx, qy, qz, qw = self.yaw_to_quaternion(yaw)

        # ---------- 时间戳：必须用当前 ROS 时间，否则 tf2 查询会报
        #            "Lookup would require extrapolation into the future" ----------
        self.tf_msg.header.stamp = rospy.Time.now()

        # ---------- 平移 ----------
        self.tf_msg.transform.translation.x = dx
        self.tf_msg.transform.translation.y = dy
        self.tf_msg.transform.translation.z = 0.0        # 平面运动，车体不上下动

        # ---------- 旋转 ----------
        self.tf_msg.transform.rotation.x = qx
        self.tf_msg.transform.rotation.y = qy
        self.tf_msg.transform.rotation.z = qz
        self.tf_msg.transform.rotation.w = qw

        self.broadcaster.sendTransform(self.tf_msg)

        # 可选：打印便于截图核对（默认关闭，避免刷屏）
        if self.verbose:
            rospy.loginfo("odom->base_link: dx=%.3f dy=%.3f yaw=%.1f deg",
                          dx, dy, math.degrees(yaw))


if __name__ == "__main__":
    rospy.init_node("pose_to_tf")
    PoseToTf()
    rospy.spin()
