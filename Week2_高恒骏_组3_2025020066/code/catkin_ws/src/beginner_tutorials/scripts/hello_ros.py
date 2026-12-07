#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""任务 4-3：HelloWorld 节点（Python，ROS1 Noetic）。

运行：
    rosrun beginner_tutorials hello_ros.py

说明：
    1) 首行 shebang 必须是 python3（Noetic 的 rospy 只装在 Python 3 上，
       写成 #!/usr/bin/env python 会在没装 python-is-python3 的机器上报语法错误）。
    2) rospy.init_node 之后才能使用 rospy.loginfo / rospy.get_name。
    3) loginfo 会同时输出到：终端、~/.ros/log 下的日志文件、/rosout 话题。
"""
import rospy


def main():
    rospy.init_node("hello_ros", anonymous=True)
    rospy.loginfo("Hello World from ROS!")
    rospy.loginfo("本节点名称：%s", rospy.get_name())
    rospy.loginfo("3 秒后自动退出，可按 Ctrl+C 提前结束。")
    rospy.sleep(3.0)


if __name__ == "__main__":
    try:
        main()
    except rospy.ROSInterruptException:
        pass
