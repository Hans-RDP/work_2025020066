#!/usr/bin/env bash
# Week3 提交前自检脚本（Ubuntu 端）
#
# 用法：
#     chmod +x check_week3.sh
#     ./check_week3.sh
# 可选环境变量：
#     WEEK3_ROOT    默认 ~/Week3          （提交目录，含 01_报告/02_源码/03_截图）
#     CATKIN_WS     默认 ~/Week2/catkin_ws （Week2 的工作空间）
#
# 说明：只读检查，不修改任何文件。分「离线检查」与「运行时检查」两部分：
#       运行时检查需要 master（roscore）在跑，没有就自动跳过并提示。

set -u

PASS=0; FAIL=0; WARN=0; SKIP=0
ok()   { printf '  \033[32m[PASS]\033[0m %s\n' "$1"; PASS=$((PASS+1)); }
bad()  { printf '  \033[31m[FAIL]\033[0m %s\n' "$1"; FAIL=$((FAIL+1)); }
warn() { printf '  \033[33m[WARN]\033[0m %s\n' "$1"; WARN=$((WARN+1)); }
skip() { printf '  \033[90m[SKIP]\033[0m %s\n' "$1"; SKIP=$((SKIP+1)); }
js()   { printf '\n== %s ==\n' "$1"; }

ROOT="${WEEK3_ROOT:-$HOME/Week3}"
WS="${CATKIN_WS:-$HOME/Week2/catkin_ws}"
PKG="$WS/src/beginner_tutorials"
SHOTS="$ROOT/03_截图"

printf '\nWeek3 自检  root=%s  ws=%s\n' "$ROOT" "$WS"

# ================================================================ 1. 环境
js "1. 系统与 ROS 环境"
if [ "$(lsb_release -cs 2>/dev/null)" = "focal" ]; then
  ok "Ubuntu 20.04 (focal)"
else
  bad "不是 Ubuntu 20.04 (focal)：$(lsb_release -ds 2>/dev/null || echo 未知) —— Noetic 会装不上"
fi

if [ -f /opt/ros/noetic/setup.bash ]; then
  ok "/opt/ros/noetic/setup.bash 存在"
else
  bad "未找到 /opt/ros/noetic/setup.bash，ROS 没装好"
fi

if [ "${ROS_DISTRO:-}" = "noetic" ]; then
  ok "ROS_DISTRO=noetic"
else
  bad "ROS_DISTRO 不是 noetic（当前：${ROS_DISTRO:-空}）—— 请先 source /opt/ros/noetic/setup.bash"
fi

case ":$ROS_PACKAGE_PATH:" in
  *":$WS/src:"*) ok "ROS_PACKAGE_PATH 已包含 $WS/src" ;;
  *) warn "ROS_PACKAGE_PATH 不含 $WS/src —— 请 source $WS/devel/setup.bash" ;;
esac

for p in tf2_tools rviz gazebo_ros gazebo_plugins teleop_twist_keyboard xacro; do
  if rospack find "$p" >/dev/null 2>&1; then ok "软件包 $p 已安装"; else bad "缺少软件包 $p（按任务书 apt 安装）"; fi
done
if command -v dot >/dev/null 2>&1; then ok "graphviz(dot) 可用，view_frames 能出 PDF"; else bad "缺少 dot：sudo apt install graphviz（否则 frames.pdf 生成失败）"; fi

# ================================================================ 2. 包结构
js "2. 包结构（任务书提交项）"
[ -d "$PKG" ] && ok "功能包目录存在：$PKG" || bad "找不到功能包：$PKG"

need_files=(
  "srv/AddTwoInts.srv"
  "scripts/add_two_ints_server.py"
  "scripts/add_two_ints_client.py"
  "scripts/pose_to_tf.py"
  "launch/turtle1_tf.launch"
  "launch/static_sensors.launch"
  "launch/gazebo_four_wheel.launch"
  "launch/replay_rviz.launch"
  "urdf/four_wheel_robot.urdf.xacro"
  "worlds/week3.world"
  "rviz/week3_odom.rviz"
  "CMakeLists.txt"
  "package.xml"
)
for f in "${need_files[@]}"; do
  if [ -f "$PKG/$f" ]; then ok "存在 $f"; else bad "缺少 $f"; fi
done

# ================================================================ 3. 脚本权限
js "3. Python 脚本（权限 + shebang + 语法）"
for s in add_two_ints_server.py add_two_ints_client.py pose_to_tf.py; do
  f="$PKG/scripts/$s"
  if [ ! -f "$f" ]; then bad "缺少 scripts/$s"; continue; fi
  [ -x "$f" ] && ok "$s 可执行" || bad "$s 没有执行权限：chmod +x $f"
  head -1 "$f" | grep -q '/usr/bin/env python3' && ok "$s shebang 正确" || bad "$s 首行不是 #!/usr/bin/env python3"
  python3 -m py_compile "$f" 2>/dev/null && ok "$s 语法正确" || bad "$s 语法错误"
done

# ================================================================ 4. CMake/package 配置
js "4. 构建配置（服务类型能否生成）"
cm="$PKG/CMakeLists.txt"
if [ -f "$cm" ]; then
  grep -q 'find_package(catkin' "$cm" && grep -q 'message_generation' "$cm" \
    && ok "CMakeLists 有 message_generation" || bad "CMakeLists 缺 message_generation"
  grep -q 'add_service_files' "$cm" && grep -q 'AddTwoInts.srv' "$cm" \
    && ok "CMakeLists 有 add_service_files(AddTwoInts.srv)" || bad "CMakeLists 缺 add_service_files"
  grep -q 'generate_messages' "$cm" && ok "CMakeLists 有 generate_messages" || bad "CMakeLists 缺 generate_messages"
  grep -q 'message_runtime' "$cm" && ok "catkin_package 里有 message_runtime" || bad "catkin_package 缺 message_runtime"
  for s in add_two_ints_server.py add_two_ints_client.py pose_to_tf.py; do
    grep -q "$s" "$cm" && ok "CMakeLists 注册了 $s" || bad "CMakeLists 未注册 $s（rosrun 会找不到）"
  done
fi

if [ -f "$PKG/package.xml" ]; then
  for t in message_generation message_runtime tf2_ros gazebo_ros gazebo_plugins xacro; do
    grep -q "<\(build\|exec\)_depend>$t<" "$PKG/package.xml" \
      && ok "package.xml 声明了 $t" || warn "package.xml 没声明 $t"
  done
fi

# ================================================================ 5. TF 关键内容
js "5. TF 关键数值（任务书指定）"
if [ -f "$PKG/launch/static_sensors.launch" ]; then
  grep -q '0.20 0 0.30 0 0 0 base_link camera_link' "$PKG/launch/static_sensors.launch" \
    && ok "相机安装位姿 = (0.20, 0, 0.30)，方向与车体一致" \
    || bad "相机安装位姿不是 (0.20, 0, 0.30) 或方向不为 0"
  grep -q '0.5 -0.5 0.5 -0.5 camera_link camera_optical_frame' "$PKG/launch/static_sensors.launch" \
    && ok "光学坐标系四元数 (0.5,-0.5,0.5,-0.5) 正确" \
    || bad "光学坐标系四元数不对（REP 103 应为 0.5 -0.5 0.5 -0.5）"
  for fr in laser imu_link camera_link camera_optical_frame; do
    grep -q " $fr\"" "$PKG/launch/static_sensors.launch" \
      && ok "静态 TF 含 $fr" || warn "静态 TF 里没找到 $fr"
  done
fi
[ -f "$PKG/scripts/pose_to_tf.py" ] && grep -q 'sendTransform' "$PKG/scripts/pose_to_tf.py" \
  && ok "pose_to_tf.py 调用了 sendTransform（真正在发 TF）" || bad "pose_to_tf.py 没有 sendTransform"

# ================================================================ 6. Gazebo / URDF
js "6. Gazebo 车模与插件"
x="$PKG/urdf/four_wheel_robot.urdf.xacro"
if [ -f "$x" ]; then
  grep -q 'libgazebo_ros_skid_steer_drive.so' "$x" && ok "使用四轮驱动插件 skid_steer_drive" || bad "没有四轮驱动插件"
  grep -q 'libgazebo_ros_joint_state_publisher.so' "$x" && ok "有 joint_state_publisher 插件（否则轮子无 TF）" || warn "缺 joint_state_publisher 插件"
  for p in leftFrontJoint rightFrontJoint leftRearJoint rightRearJoint wheelSeparation wheelDiameter broadcastTF; do
    grep -q "<$p>" "$x" && ok "skid_steer 参数 $p 已配置" || bad "skid_steer 缺参数 $p"
  done
  # 这些是 diff_drive 的参数，出现在 skid_steer 里说明抄错了
  for p in left_joint right_joint wheelTorque publishOdomTF publishWheelTF publishWheelJointState legacyMode; do
    grep -q "<$p>" "$x" && bad "出现了 diff_drive 的参数 <$p>，skid_steer 不认" || ok "没有误用 diff_drive 参数 <$p>"
  done
  grep -q 'name="base_footprint"' "$x" && ok "有 base_footprint（插件的 robotBaseFrame 默认值）" || bad "缺 base_footprint，TF 树会断"
  grep -q '<inertial>' "$x" && ok "含惯性块（Gazebo 必需）" || bad "没有 inertial，Gazebo 会报 has no inertia"
fi

w="$PKG/worlds/week3.world"
if [ -f "$w" ]; then
  grep -q 'model://sun' "$w" && ok "world 含太阳" || bad "world 缺 model://sun（场景会全黑）"
  grep -q 'model://ground_plane' "$w" && ok "world 含地面" || bad "world 缺 model://ground_plane（车会一直下坠）"
  grep -q 'week3_world\|<world name=' "$w" && ok "world 有 <world name>" || bad "world 文件不完整"
fi

# ================================================================ 7. xacro 能否展开
js "7. xacro 语法（静态展开）"
if command -v xacro >/dev/null 2>&1 && [ -f "$x" ]; then
  if xacro "$x" > /tmp/week3_robot.urdf 2>/tmp/week3_xacro.err; then
    ok "xacro 展开成功（$(wc -l < /tmp/week3_robot.urdf) 行 URDF）"
    grep -q 'wheel_front_left' /tmp/week3_robot.urdf && ok "展开结果含四个车轮" || warn "展开结果里没找到 wheel_front_left"
  else
    bad "xacro 展开失败："; sed 's/^/        /' /tmp/week3_xacro.err | head -5
  fi
else
  skip "xacro 不在 PATH 或文件缺失，跳过"
fi

# ================================================================ 8. 运行时检查
js "8. 运行时检查（需要 roscore）"
if ! rospack find beginner_tutorials >/dev/null 2>&1; then
  skip "当前终端没 source 工作空间，跳过运行时检查"
elif ! pgrep -f rosmaster >/dev/null 2>&1; then
  skip "master 未运行（先开 roscore），跳过运行时检查"
else
  # 服务类型
  if rossrv show beginner_tutorials/AddTwoInts >/dev/null 2>&1; then
    ok "服务类型 beginner_tutorials/AddTwoInts 已生成"
  else
    bad "服务类型没生成：先 catkin_make 再 source devel/setup.bash"
  fi
  # 编译产物
  [ -d "$WS/devel/lib/python3/dist-packages/beginner_tutorials/srv" ] \
    && ok "Python 服务类型文件已生成（devel/.../srv/）" || warn "devel 下没有 srv 目录，可能还没编译"
fi

# ================================================================ 9. 截图与报告
js "9. 截图与报告"
if [ -d "$SHOTS" ]; then
  n_png=$(find "$SHOTS" -maxdepth 1 -name '*.png' | wc -l)
  ok "截图目录存在，共 $n_png 张 PNG"
  required=(
    任务0-01-环境确认 任务0-02-依赖检查 任务0-03-编译成功
    任务1-02-服务端与客户端 任务1-04-rosservice与rossrv
    任务2-01-tf_echo-odom-base_link 任务2-02-tf_echo-base_link-camera
    任务2-04-view_frames
    任务3-01-FixedFrame-odom 任务3-02-FixedFrame-base_link
    任务4-01-Gazebo车模 任务4-03-rosbag录制与info 任务4-04-RViz回放轨迹
  )
  missing=0
  for r in "${required[@]}"; do
    if ! ls "$SHOTS/$r"*.png >/dev/null 2>&1; then
      warn "缺少截图：$r*.png"; missing=$((missing+1))
    fi
  done
  [ "$missing" -eq 0 ] && ok "必备截图齐全"
else
  bad "缺少截图目录 $SHOTS"
fi

[ -f "$ROOT/frames.pdf" ] && ok "frames.pdf 在 Week3 根目录" || warn "frames.pdf 还没放进来（任务书要求放在 week3/ 下）"
[ -f "$ROOT/bags/four_wheel_motion.bag" ] && ok "录制包 four_wheel_motion.bag 存在" || warn "还没录 bag（任务 4.3）"

rep=$(ls "$ROOT/01_报告"/*week3_final.md 2>/dev/null | head -1)
if [ -n "$rep" ]; then
  ok "终稿存在：$(basename "$rep")"
  grep -q '【' "$rep" && warn "报告里还有未填的【】占位符：$(grep -o '【[^】]*】' "$rep" | sort -u | tr '\n' ' ')" \
                    || ok "报告占位符已全部填写"
else
  bad "缺少 01_报告/*week3_final.md"
fi

# ================================================================ 汇总
printf '\n=========================================\n'
printf '通过 %d  失败 %d  警告 %d  跳过 %d\n' "$PASS" "$FAIL" "$WARN" "$SKIP"
if [ "$FAIL" -gt 0 ]; then
  printf '\033[31m结论：还有必须修的问题，先处理 FAIL 项。\033[0m\n\n'
  exit 1
fi
printf '\033[32m结论：检查通过（WARN 项建议看一眼）。\033[0m\n\n'
exit 0
