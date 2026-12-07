# beginner_tutorials（Week2 任务 4/5/附加题）

本目录是 `catkin_ws/src/beginner_tutorials` 的可直接拷贝版本，只保留了本周用到的文件。

## 目录

```
beginner_tutorials/
├── CMakeLists.txt              # 由 catkin_create_pkg 生成，需在末尾追加 catkin_install_python
├── package.xml                 # 由 catkin_create_pkg 生成（依赖 rospy、std_msgs）
├── launch/
│   └── two_turtles.launch      # 附加题：两个带命名空间的 turtlesim 实例
└── scripts/
    ├── hello_ros.py            # 任务 4.3 HelloWorld 节点
    ├── talker.py               # 任务 4.4 发布者
    ├── listener.py             # 任务 4.4 订阅者
    └── draw_circle.py          # 任务 5.3 画圆
```

## 从零创建（Ubuntu 20.04 + ROS Noetic）

```bash
mkdir -p ~/catkin_ws/src
cd ~/catkin_ws/src
catkin_create_pkg beginner_tutorials rospy std_msgs
mkdir -p ~/catkin_ws/src/beginner_tutorials/scripts
mkdir -p ~/catkin_ws/src/beginner_tutorials/launch
# 把本目录 scripts/ 与 launch/ 下的文件复制到对应位置
chmod +x ~/catkin_ws/src/beginner_tutorials/scripts/*.py
cd ~/catkin_ws && catkin_make && source devel/setup.bash
```

## 运行

```bash
roscore                                   # 终端 1
rosrun beginner_tutorials talker.py       # 终端 2
rosrun beginner_tutorials listener.py     # 终端 3

rosrun turtlesim turtlesim_node           # 终端 4
rosrun beginner_tutorials draw_circle.py  # 终端 5

roslaunch beginner_tutorials two_turtles.launch   # 附加题
```

> 所有 `.py` 首行 shebang 均为 `#!/usr/bin/env python3`（Noetic 必须 python3）。
> 若报 `permission denied`，补执行 `chmod +x`。
