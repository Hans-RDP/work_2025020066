#!/usr/bin/env bash
# Week3 任务 4：Gazebo 四轮车「运行时体检」——一条命令定位「车为什么不动」
#
# 用法（先 roslaunch 起仿真，再另开终端跑）：
#     chmod +x diagnose_four_wheel.sh
#     ./diagnose_four_wheel.sh
#     ./diagnose_four_wheel.sh --model my_robot    # 换了模型名
#
# 设计原则：每条都给出「现象 → 原因 → 该敲什么」，不做模糊判断。

set -u

PASS=0; FAIL=0; WARN=0
ok()   { printf '  \033[32m[OK]\033[0m   %s\n' "$1"; PASS=$((PASS+1)); }
bad()  { printf '  \033[31m[BAD]\033[0m  %s\n' "$1"; FAIL=$((FAIL+1)); }
warn() { printf '  \033[33m[WARN]\033[0m %s\n' "$1"; WARN=$((WARN+1)); }
fix()  { printf '         \033[36m→ 修复：%s\033[0m\n' "$1"; }
js()   { printf '\n\033[1m== %s ==\033[0m\n' "$1"; }

MODEL="four_wheel_robot"
while [ $# -gt 0 ]; do
  case "$1" in
    --model) MODEL="$2"; shift 2 ;;
    *) shift ;;
  esac
done

printf '\n\033[1mWeek3 任务 4 运行时体检\033[0m  模型=%s\n' "$MODEL"

# ---------------------------------------------------------------- 0. 基本环境
js "0. 环境"
if command -v rosnode >/dev/null 2>&1; then ok "ROS 命令在 PATH"; else
  bad "找不到 rosnode：没 source ROS"; fix "source /opt/ros/noetic/setup.bash && source ~/Week2/catkin_ws/devel/setup.bash"; exit 1
fi

if pgrep -f rosmaster >/dev/null 2>&1; then ok "master 在运行"; else
  bad "master 未运行"; fix "另开终端 roscore（本脚本的检查都依赖它）"; exit 1
fi

NODES="$(rosnode list 2>/dev/null || true)"
if echo "$NODES" | grep -qx '/gazebo'; then ok "/gazebo 节点在运行"; else
  bad "没有 /gazebo 节点：Gazebo 没起来或已关闭"
  fix "roslaunch beginner_tutorials gazebo_four_wheel.launch"
fi
if echo "$NODES" | grep -q "$MODEL"; then
  warn "节点列表里出现了 /$MODEL（通常是 spawn 的痕迹，不一定是节点）"
fi

if rosparam get /robot_description >/dev/null 2>&1; then
  RDLEN=$(rosparam get /robot_description | wc -c)
  ok "/robot_description 已加载（${RDLEN} 字节）"
else
  bad "/robot_description 为空：xacro 没加载成功"
  fix "看 roslaunch 终端里 xacro 的报错；手工验证：xacro <包>/urdf/four_wheel_robot.urdf.xacro | head"
fi

# ---------------------------------------------------------------- 1. 时钟
js "1. 仿真时钟（/use_sim_time 与 /clock）"
UST=$(rosparam get /use_sim_time 2>/dev/null || echo "未设置")
case "$UST" in
  true)  ok "/use_sim_time = true（Gazebo 场景正确）" ;;
  false) bad "/use_sim_time = false：Gazebo 里所有 TF 时间戳都会对不上"
         fix "rosparam set /use_sim_time true，然后重启 gazebo launch（参数只在节点启动时读）" ;;
  *)     warn "/use_sim_time = $UST（多半没设）"
         fix "rosparam set /use_sim_time true 后重启 launch" ;;
esac

if timeout 5 rostopic hz /clock --window=10 2>/dev/null | grep -q "average rate"; then
  RATE=$(timeout 5 rostopic hz /clock --window=10 2>/dev/null | grep "average rate" | head -1)
  ok "/clock 在发布（$RATE）"
else
  bad "/clock 没有数据：Gazebo 没在发时钟，或已关闭"
  fix "确认 gazebo 进程在跑；任务 4 必须用 Gazebo 发的 /clock"
fi

# ---------------------------------------------------------------- 2. 指令通路
js "2. 速度指令通路（键盘 → /cmd_vel → 插件）"
if rostopic list 2>/dev/null | grep -qx '/cmd_vel'; then
  ok "/cmd_vel 存在"
  INFO=$(rostopic info /cmd_vel 2>/dev/null || true)
  echo "$INFO" | sed -n '1,2p' | sed 's/^/         /'
  # 只在 "Subscribers:" 之后数 " * xxx" 行，避免把空行或标题行误判成订阅者
  SUBS=$(echo "$INFO" | sed -n '/Subscribers/,$p' | grep -c '^[[:space:]]*\*' || true)
  PUBS=$(echo "$INFO" | sed -n '/Publishers/,/Subscribers/p' | grep -c '^[[:space:]]*\*' || true)
  if [ "${SUBS:-0}" -gt 0 ]; then
    ok "/cmd_vel 有 $SUBS 个订阅者（驱动插件收到了指令通路）"
    echo "$INFO" | sed -n '/Subscribers/,$p' | grep '^[[:space:]]*\*' | sed 's/^/         /'
  else
    bad "/cmd_vel 没有订阅者：驱动插件没订阅这个话题（发布者 $PUBS 个）"
    fix "看真实话题名：rostopic list | grep cmd_vel；插件可能用 /$MODEL/cmd_vel"
    fix "对照 URDF 的 <commandTopic> 与 <robotNamespace>"
  fi
else
  bad "没有 /cmd_vel：插件没起来，或话题名被加了命名空间"
  fix "rostopic list | grep cmd_vel 看真实话题名；对照 URDF 里的 <commandTopic>"
fi

# ---------------------------------------------------------------- 3. 里程计与关节
js "3. 里程计与关节状态"
for t in /odom /joint_states; do
  if rostopic list 2>/dev/null | grep -qx "$t"; then
    if timeout 5 rostopic echo -n1 "$t" >/dev/null 2>&1; then
      ok "$t 有数据"
    else
      bad "$t 存在但收不到消息"
      fix "看 gazebo 终端里插件的报错；/joint_states 需要 gazebo_ros_joint_state_publisher 插件"
    fi
  else
    bad "$t 不存在"
    if [ "$t" = "/odom" ]; then
      fix "驱动插件没加载：确认 URDF 里 libgazebo_ros_skid_steer_drive.so 存在且路径正确"
    else
      fix "缺 gazebo_ros_joint_state_publisher 插件，或话题在 /$MODEL/joint_states（可用 topic_tools relay 中继）"
    fi
  fi
done

if rostopic list 2>/dev/null | grep -q "$MODEL/cmd_vel"; then
  warn "发现 /$MODEL/cmd_vel：插件用了默认命名空间（不是全局 /cmd_vel）"
  fix "URDF 里加 <robotNamespace>/</robotNamespace>，或把键盘话题 remap 过去"
fi

# ---------------------------------------------------------------- 4. TF 树
js "4. TF 树（odom → base_footprint → base_link → 轮/传感器）"
check_tf() {
  local parent="$1" child="$2"
  if timeout 6 rosrun tf tf_echo "$parent" "$child" 2>/dev/null | grep -q "Translation"; then
    local line
    line=$(timeout 6 rosrun tf tf_echo "$parent" "$child" 2>/dev/null | grep -m1 "Translation")
    ok "$parent → $child  $line"
    return 0
  else
    bad "$parent → $child 查不到"
    return 1
  fi
}

check_tf odom base_footprint || fix "插件的 <broadcastTF> 必须为 true（默认 false！），且 <robotBaseFrame> 与 URDF 里的 link 名一致"
check_tf base_footprint base_link || fix "URDF 里缺 base_footprint → base_link 的 fixed 关节"
check_tf base_link camera_link   || fix "检查 static_sensors 或 URDF 里的 camera 关节"
for w in wheel_front_left wheel_front_right wheel_rear_left wheel_rear_right; do
  check_tf base_link "$w" >/dev/null 2>&1 && ok "base_link → $w" || warn "base_link → $w 查不到（/joint_states 没到时会这样）"
done

# ---------------------------------------------------------------- 5. 模型状态
js "5. 模型位姿（车到底动了没有）"
if rosservice list 2>/dev/null | grep -q "/gazebo/get_model_state"; then
  OUT=$(timeout 5 rosservice call /gazebo/get_model_state "{model_name: '$MODEL'}" 2>/dev/null || true)
  if echo "$OUT" | grep -q "position"; then
    echo "$OUT" | grep -E "position|orientation" | sed 's/^/         /'
    ok "取到 $MODEL 的位姿（记下 position 前后对比，就能判断车动没动）"
  else
    bad "服务在但取不到 $MODEL：模型没 spawn 成功"
    fix "看 roslaunch 终端里 spawn_model 的返回；模型名要与你 -model 参数一致"
  fi
else
  warn "没有 /gazebo/get_model_state 服务（Gazebo 没起来？）"
fi

# ---------------------------------------------------------------- 汇总
printf '\n\033[1m=========================================\033[0m\n'
printf '通过 %d  问题 %d  警告 %d\n' "$PASS" "$FAIL" "$WARN"
if [ "$FAIL" -gt 0 ]; then
  printf '\033[31m结论：还有 %d 个硬问题，按上面的「修复」逐条处理。\033[0m\n\n' "$FAIL"
  exit 1
fi
printf '\033[32m结论：链路是通的。如果车还是不动，重点看：\033[0m\n'
printf '  1) xterm 键盘窗口有没有焦点（点一下再按键）\n'
printf '  2) 轮子摩擦：URDF 里 <mu1>/<mu2> 是否 ≥ 1.0\n'
printf '  3) 键盘发的是 /cmd_vel，插件订阅的是不是同一个（上面的「订阅者」一行）\n\n'
exit 0
