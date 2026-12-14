cmake_minimum_required(VERSION 3.0.2)
project(beginner_tutorials)

## 编译时如果使用 C++14 及以上，加上这一行（本周只用 Python，可保留）
# add_compile_options(-std=c++14)

find_package(catkin REQUIRED COMPONENTS
  rospy
  std_msgs
  message_generation      # ← 任务 1 新增：把 .srv 编译成 Python/C++ 服务类型
  tf2_ros                 # ← 任务 2 新增（Python 脚本运行时用，写成依赖便于统一管理）
)

################################################
## 1) 服务定义：生成 AddTwoIntsRequest / AddTwoIntsResponse
################################################
add_service_files(
  FILES
  AddTwoInts.srv
)

## 生成依赖：.srv 里用到了 std_msgs 的类型（本例是内置 int64，仍需声明）
generate_messages(
  DEPENDENCIES
  std_msgs
)

################################################
## 2) catkin 包配置
################################################
catkin_package(
  CATKIN_DEPENDS rospy std_msgs message_runtime
  # 本周没有导出 C++ 头文件；若以后要给别的包用，再加 INCLUDE_DIRS include / LIBRARIES xxx
)

################################################
## 3) Python 脚本安装（关键一步：让 rosrun 能找到它们）
################################################
catkin_install_python(PROGRAMS
  scripts/add_two_ints_server.py
  scripts/add_two_ints_client.py
  scripts/pose_to_tf.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

## 安装 launch / srv / urdf / worlds 等资源（可选，devel 空间调试时不需要）
install(DIRECTORY launch srv urdf worlds
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)
