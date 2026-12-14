#!/usr/bin/env bash
# Week3 截图助手：按清单逐张引导，可选自动抓屏
#
# 用法：
#     chmod +x screenshots.sh
#     ./screenshots.sh                 # 交互：每张图提示 → 回车 → 延时抓屏（若装了抓屏工具）
#     ./screenshots.sh --plan          # 只打印计划，不交互
#     ./screenshots.sh --from 任务2    # 从「任务2-01」开始（前面已完成）
#     DELAY=8 ./screenshots.sh         # 改抓屏前的等待秒数（默认 5）
#
# 输出目录：默认 <本脚本上级>/03_截图，可用 WEEK3_SHOTS 覆盖。
# 注意：交互模式下抓屏前有倒计时，抓紧把要截的窗口切到前台。
#      没有图形抓屏工具时会退化为「只提示文件名」，你手动截并保存即可。

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${WEEK3_SHOTS:-$(dirname "$HERE")/03_截图}"
DELAY="${DELAY:-5}"
MODE="interactive"
FROM=""

while [ $# -gt 0 ]; do
  case "$1" in
    --plan) MODE="plan"; shift ;;
    --from) FROM="$2"; shift 2 ;;
    *) shift ;;
  esac
done

mkdir -p "$OUT"

# ---------------------------------------------------------------- 抓屏工具
CAPTURE=""
detect_capture() {
  for c in "gnome-screenshot:gnome-screenshot -f" "scrot:scrot -o" \
           "import:import -window root" "spectacle:spectacle -b -n -f -o" \
           "flameshot:flameshot full -p"; do
    tool="${c%%:*}"
    if command -v "$tool" >/dev/null 2>&1; then CAPTURE="$c"; return; fi
  done
}
detect_capture

do_capture() {
  local file="$1"
  [ -z "$CAPTURE" ] && return 1
  local tool="${CAPTURE%%:*}" cmd="${CAPTURE#*:}"
  # spectacle / flameshot 需要把输出传给 -o / -p
  case "$tool" in
    spectacle) $cmd "$file" ;;
    flameshot) $cmd "$file" ;;
    *)         $cmd "$file" ;;
  esac
}

# ---------------------------------------------------------------- 清单
# 格式：文件名前缀|前置条件|画面必须包含
SHOTS=(
"任务0-01-环境确认|已在终端执行 source|rosversion -d 输出 noetic + rospack find beginner_tutorials 输出路径"
"任务0-02-依赖检查|无|tf2_tools/rviz/gazebo_ros/gazebo_plugins/xacro 的 rospack find 结果"
"任务0-03-编译成功|已 catkin_make|结尾 [100%] Built target beginner_tutorials"
"任务1-01-srv与CMakeLists|用编辑器打开两个文件|AddTwoInts.srv 内容 + CMakeLists 的 add_service_files 段"
"任务1-02-服务端与客户端|服务端已启动并跑过一次客户端|服务端『收到请求：a=7, b=5 -> 返回 sum=12』+ 客户端『结果：7 + 5 = 12』"
"任务1-03-两次请求|同上|同一服务端连续两行请求日志（7 5 与 -2 9）"
"任务1-04-rosservice与rossrv|服务端在跑|rosservice list / rosservice info（Type 行）/ rossrv show 三段"
"任务2-01-tf_echo-odom-base_link|turtle1_tf.launch 已起|tf_echo odom base_link；最好两张：未动时全 0、移动后非 0"
"任务2-02-tf_echo-base_link-camera|static_sensors 已起|Translation [0.200, 0.000, 0.300]"
"任务2-03-tf_echo-odom-camera_optical|同上|tf_echo odom camera_optical_frame，移动前后数值变化"
"任务2-04-view_frames|已跑 view_frames.py|运行输出 Done Listening + frames.pdf 首页树图（同屏或两张）"
"任务2-05-光学坐标系四元数|static_sensors 已起|tf_echo camera_link camera_optical_frame，quaternion [0.500, -0.500, 0.500, -0.500]"
"任务3-01-FixedFrame-odom|rviz 已起，Fixed Frame=odom|左上 Global Options 能看到 odom；车体与相机坐标系同屏"
"任务3-02-FixedFrame-base_link|改成 base_link|左上 Fixed Frame: base_link；odom 轴反向、camera 与车体不动"
"任务3-03-对比图|两张图都有|两张 RViz 并排，能辨认车体与相机坐标系"
"任务4-01-Gazebo车模|gazebo_four_wheel.launch 已起|Gazebo 窗口：地面+太阳+路标锥体+四轮车（蓝底盘黑轮红传感器）"
"任务4-02-键盘控制|同上，已按 i 前进过|teleop 按键说明 + 车已偏离原点"
"任务4-03-rosbag录制与info|已录完 bag|record 命令（含 /tf_static /clock）+ rosbag info 的 topics 列表"
"任务4-04-RViz回放轨迹|已关 Gazebo，rosbag play --clock 在跑|Fixed Frame=odom + TF + 橙色 Odometry 连成轨迹（能量出直行+转弯）"
"任务4-05-话题与时钟|Gazebo 在跑|rostopic list | grep -E 'cmd_vel|odom|clock|joint_states' + rostopic echo /clock 一帧"
)

TOTAL=${#SHOTS[@]}
IDX=0
STARTED=0

printf '\n\033[1mWeek3 截图助手\033[0m  输出目录：%s\n' "$OUT"
if [ -n "$CAPTURE" ]; then
  printf '抓屏工具：%s（回车后等 %s 秒自动截全屏）\n' "${CAPTURE%%:*}" "$DELAY"
else
  printf '\033[33m没找到抓屏工具\033[0m（gnome-screenshot/scrot/import/spectacle/flameshot 任意一个）\n'
  printf '→ 会只提示文件名，你用系统截图键截好、存成提示的文件名即可。\n'
  printf '  也可安装：sudo apt install gnome-screenshot\n'
fi

for entry in "${SHOTS[@]}"; do
  IDX=$((IDX+1))
  NAME="${entry%%|*}"
  REST="${entry#*|}"
  PRE="${REST%%|*}"
  NEED="${REST#*|}"

  # --from 支持：从匹配项开始
  if [ -n "$FROM" ] && [ "$STARTED" -eq 0 ]; then
    case "$NAME" in
      *"$FROM"*) STARTED=1 ;;
      *) continue ;;
    esac
  fi
  [ -z "$FROM" ] && STARTED=1

  EXIST=""
  [ -f "$OUT/$NAME.png" ] && EXIST="  \033[32m（已存在，可跳过）\033[0m"

  printf '\n\033[1m[%d/%d] %s\033[0m%b\n' "$IDX" "$TOTAL" "$NAME.png" "$EXIST"
  printf '   前置：%s\n' "$PRE"
  printf '   画面：%s\n' "$NEED"

  if [ "$MODE" = "plan" ]; then
    continue
  fi

  if [ -f "$OUT/$NAME.png" ]; then
    printf '   \033[90m已存在，跳过（要重拍先删掉它）\033[0m\n'
    continue
  fi

  printf '   回车截图 / s 跳过 / q 退出：'
  read -r ans
  case "$ans" in
    q|Q) printf '已退出。\n'; exit 0 ;;
    s|S) continue ;;
  esac

  if [ -n "$CAPTURE" ]; then
    printf '   \033[33m%d 秒后抓屏，快切窗口……\033[0m\n' "$DELAY"
    for ((k=DELAY; k>0; k--)); do printf '\r   %d ... ' "$k"; sleep 1; done
    printf '\r'
    if do_capture "$OUT/$NAME.png" && [ -s "$OUT/$NAME.png" ]; then
      printf '   \033[32m已保存 %s\033[0m\n' "$NAME.png"
    else
      printf '   \033[31m抓屏失败\033[0m，请手动截并保存为 %s.png\n' "$NAME"
    fi
  else
    printf '   请手动截图并保存为：\033[1m%s.png\033[0m\n' "$OUT/$NAME"
    printf '   完成后按回车继续……'
    read -r _
  fi
done

printf '\n\033[1m========== 完成 ==========\033[0m\n'
n=$(find "$OUT" -maxdepth 1 -name '任务*.png' | wc -l)
printf '当前 %s/20 张实拍图已就位（ref_*.png 是示意图，不计入）\n' "$n"
if [ "$n" -lt 20 ]; then
  printf '\033[33m还有 %d 张没拍。\033[0m 用 --from 任务2 之类从中途继续。\n' $((20-n))
else
  printf '\033[32m齐全了。下一步：填报告 → 导 docx/pdf → check_week3.sh → 打包。\033[0m\n'
fi
