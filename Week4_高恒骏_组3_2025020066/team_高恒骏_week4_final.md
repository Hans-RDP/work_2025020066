# 项目 3 Week4 实验报告

> **课程阶段**：Week 4 —— 由激光测距计算车体坐标
> **报告类型**：最终版（final）　　**对应任务书**：`Week4任务要求.pdf`（2026-12-13）
> **实验环境**：Windows 11（NT 10.0.26300）+ Python 3.14.3；绘图使用 matplotlib 3.10.9，数据与校验只用 Python 标准库
> **说明**：本周是纯 Python 3 的坐标计算，不依赖 ROS；脚本兼容 Python 3.8 语法，可在 Ubuntu 20.04 直接运行

| 项目 | 内容 |
|---|---|
| 团队 | 第 3 组 |
| 姓名 | 高恒骏 |
| 学号 | 2025020066 |
| 分工 | 全部任务独立完成（扫描生成与过滤、雷达点、车体射线、图表与自检均由本人实现） |
| 实验日期 | 2026-12-21 |
| 仓库路径 | `Week4_高恒骏_组3_2025020066/`（内容同提交包 `Week4/`） |
| 仓库地址 | https://github.com/Hans-RDP/work_2025020066/tree/main/Week4_高恒骏_组3_2025020066 |
| 输入 / 代码 / 结果 | `input/`、`code/`、`results/` |
| 运行入口 | `python code/run_all.py` |

---

## 目录

- [一、实验环境与运行方法](#一实验环境与运行方法)
- [二、坐标约定与实验目标](#二坐标约定与实验目标)
- [三、任务 1：生成并过滤测距](#三任务-1生成并过滤测距)
- [四、任务 2：计算并核对雷达点](#四任务-2计算并核对雷达点)
- [五、任务 3：生成车体坐标下的射线](#五任务-3生成车体坐标下的射线)
- [六、调整记录与复测](#六调整记录与复测)
- [七、核对与测试](#七核对与测试)
- [八、问题与解决](#八问题与解决)
- [九、实验总结](#九实验总结)
- [附录 A：文件清单](#附录-a文件清单)
- [附录 B：两次有效束号与剔除记录](#附录-b两次有效束号与剔除记录)
- [附录 C：复现命令与字段说明](#附录-c复现命令与字段说明)
- [附录 D：提交信息](#附录-d提交信息)

---

## 一、实验环境与运行方法

| 项目 | 版本 / 说明 |
|---|---|
| 操作系统 | Windows 11（NT 10.0.26300） |
| Python | 3.14.3（标准库 `json`、`csv`、`math`、`pathlib`、`subprocess`） |
| 绘图 | matplotlib 3.10.9 + numpy 2.4.5（仅 `code/make_diagrams.py` 需要） |
| 中文字体 | Microsoft YaHei（Windows）；程序同时声明 SimHei / Noto Sans CJK SC / DejaVu Sans 回退 |
| ROS | 本周不需要 |

**一键运行**（在 `Week4/` 目录下）：

```bash
cd Week4
python code/run_all.py
```

`run_all.py` 依次执行任务 1～3 的生成脚本、复测脚本、画图脚本和自检脚本，
把每一步的输出汇总到 `run_log.txt`，最后调用 `code/check_week4.py`。
数据与公式的自检结果同时保存在 `results/check_week4_report.txt`。

也可以单独运行每一步：

```bash
python code/task1_generate_scan.py     # 生成原始 scan.json
python code/task1_make_anomaly.py      # 生成异常副本 scan_anomaly.json
python code/task1_filter_scan.py       # 逐束过滤原始/异常扫描
python code/task2_points_laser.py      # 生成 points_laser.csv
python code/task3_base_transform.py    # 生成 points_base.csv 并反算
python code/retest_adjustment.py       # 复测视场调整前后的结果
python code/make_diagrams.py           # 生成 images/ 下 6 张图
python code/check_week4.py             # 独立自检
```

> 所有脚本都以「`code/` 的上一级目录」为项目根目录定位 `input/` 与 `results/`，
> 因此从任意当前目录启动都可以；`run_all.py` 会自动设置工作目录。

---

## 二、坐标约定与实验目标

### 2.1 坐标系

- **laser 系**：原点在雷达，`+x` 向前，`+y` 向左，角度从 `+x` 转向 `+y` 为正。
- **base_link 系**：车体坐标系；雷达相对车体有安装平移和偏航角，见任务 3。
- 第 `i` 束角度按**原束号**还原：

```text
theta_i = angle_min_deg + i * angle_increment_deg     (i = 0, 1, ..., N-1)
```

- 本周 JSON 中的角度用**度**；ROS `sensor_msgs/LaserScan` 的角度字段用**弧度**，
  两者换算为 `rad = deg * pi / 180`，不要混用。

### 2.2 三个目标

1. **任务 1**：用两面直角墙生成一帧扫描，按「有限且 `range_min <= r <= range_max`」
   逐束过滤；缺测、超量程都不能重新编号。
2. **任务 2**：只用原始 `scan.json`，按原束号算角度并投影成雷达点，核对点到墙线的偏差。
3. **任务 3**：把每条射线的起点（雷达原点）和命中点换到 `base_link`，
   再用「先平移、后转负偏航」的反算检查一束。

---

## 三、任务 1：生成并过滤测距

### 3.1 场景与尺寸图

俯视图取前墙 `x = a`、左墙 `y = b` 相交，两墙在 (2.00, 3.00) 处形成直角；
激光雷达位于原点 (0, 0)，`+x` 指向画面右侧，`+y` 指向画面上方。

![](images/01_scene_dimensions.png)

*图 1：前墙 `x = a = 2.00 m`，左墙 `y = b = 3.00 m`；红线为墙距标注，蓝/绿线是任务 2 取的两束手算束。*

最终扫描参数如下（`input/scan_settings.json`）：

| 字段 | 取值 | 说明 |
|---|---|---|
| `frame_id` | `laser` | 雷达坐标系 |
| `angle_min_deg` | `-70.0` | 首束角 |
| `angle_increment_deg` | `2.0` | 固定角间隔 |
| 束数 | `71` | 角度 `-70° ~ +70°`，含两端 |
| `range_min_m` | `0.2` | 下量程，端点有效 |
| `range_max_m` | `4.0` | 上量程，端点有效 |
| 墙距（`input/walls.json`） | `a=2.0 m`，`b=3.0 m` | 前墙 x、左墙 y |

**为什么选这组参数：**

- 左墙要成为「最近交点」，需满足 `b/sinθ < a/cosθ`，即
  `tanθ > b/a = 1.5`，所以 `θ > 56.31°`。步长 2° 时，`58° ~ 70°` 共 7 束命中左墙，
  满足「每面墙至少两个独立有效点」；视场若只到 30°，左墙一束也看不到（见第六节复测）。
- 量程上限取 4.0 m，使 `-60°` 的前墙距离恰好为 `4.0 m`，可在原始扫描中直接检验
  「上端点有效」；更斜的 `-62° ~ -70°` 束几何距离超过 4 m，会被过滤掉，正好覆盖超量程情形。
- 站在原点、最远的前墙点 `(2.0, -3.46)` 仍在坐标图内，等比例图不会拉得过长。

### 3.2 射线求交与原始扫描

对每一束，按任务书分别算候选距离：

```text
front = a / cos(theta)     (cos(theta) > 0 时可用)
left  = b / sin(theta)     (sin(theta) > 0 时可用)
r     = min(可用候选)；无可用候选填 null
```

程序用 `1e-12` 判断「与墙平行」：当 `cosθ <= 1e-12` 时跳过前墙，
当 `sinθ <= 1e-12` 时跳过左墙。这样可以避免 `cos(90°) ≈ 6.1e-17` 被当成一个
「很小但非零」的除数，从而错误地产生一个天文数字距离。

生成脚本：`code/task1_generate_scan.py`；逐束候选轨迹：`results/scan_generation_trace.csv`。
原始 `scan.json` 严格只含任务书要求的六个字段，`ranges_m` 数组长度 71，
元素保存**几何距离**（即使超过 `range_max_m` 也保留），由过滤步骤统一判定。

![](images/02_raw_scan.png)

*图 2：71 束中 66 束在 `[0.2, 4.0] m` 内；红色虚线为 5 束超量程读数，橙色圈出的 5 号束刚好为 `4.00 m`，保留。*

原始扫描的统计：

| 指标 | 数量 | 束号 / 说明 |
|---|---|---|
| 总束数 | 71 | 0 ~ 70，角度 `-70° ~ +70°` |
| 几何上命中前墙的束 | 64 | 含 5 束超量程 |
| 几何上命中左墙的束 | 7 | 58° ~ 70°，束号 64 ~ 70 |
| 无交点（`null`） | 0 | 本视场全部 `cosθ > 0`，前墙总有候选 |
| 过滤后有效束 | **66** | **束号 5 ~ 70** |
| 过滤后前墙有效点 | **59** | 束号 5 ~ 63 |
| 过滤后左墙有效点 | **7** | 束号 64 ~ 70（58°, 60°, ..., 70°） |
| 被剔除 | **5** | 束号 0 ~ 4，均为 `above_max` |

被剔除的原始束：

| 束号 | 角度 / ° | 几何距离 / m | 剔除原因 |
|---:|---:|---:|---|
| 0 | -70 | 5.847609 | above_max（> 4.0） |
| 1 | -68 | 5.338934 | above_max |
| 2 | -66 | 4.917187 | above_max |
| 3 | -64 | 4.562344 | above_max |
| 4 | -62 | 4.260109 | above_max |

5 号束角度 `-60°`、距离 `2.0 / cos60° = 4.000000 m`，属于 `range_max = 4.0` 的上端点，
按「两个端点均有效」保留。它是 `points_laser.csv` 的第一行。

### 3.3 异常副本与逐束过滤

异常副本生成脚本：`code/task1_make_anomaly.py`；注入计划：`input/anomaly_plan.csv`。
计划只修改 `ranges_m` 中被点名的元素，**不删除元素、不移动位置、不改束号**；
缺测用 JSON `null` 表示。

| 束号 | 角度 / ° | 原距离 / m | 新值 / m | 注入类型 | 过滤结果 |
|---:|---:|---:|---:|---|---|
| 5 | -60 | 4.000000 | null | `missing` | 剔除（missing） |
| 10 | -50 | 3.111448 | 9.500000 | `above_max` | 剔除（above_max） |
| 20 | -30 | 2.309401 | 0.120000 | `below_min` | 剔除（below_min） |
| 25 | -20 | 2.128356 | 0.200000 | `boundary_min_keep` | **保留（下端点）** |
| 30 | -10 | 2.030853 | 0.150000 | `below_min` | 剔除（below_min） |
| 35 | 0 | 2.000000 | 12.000000 | `above_max` | 剔除（above_max） |
| 45 | 20 | 2.128356 | null | `missing` | 剔除（missing） |
| 50 | 30 | 2.309401 | 5.005000 | `above_max` | 剔除（above_max） |
| 55 | 40 | 2.610815 | null | `missing` | 剔除（missing） |
| 60 | 50 | 3.111448 | -0.500000 | `below_min` | 剔除（below_min） |
| 65 | 60 | 3.464102 | 4.000000 | `boundary_max_keep` | **保留（上端点）** |

过滤规则（`code/task1_filter_scan.py`）：

```text
value 为 null                          -> missing
value 不是数值（含 bool/字符串）        -> invalid_type
value 为 NaN / Inf                     -> not_finite
value < range_min_m                    -> below_min
value > range_max_m                    -> above_max
否则                                    -> 保留
```

规则先判断「有限」，再比较量程；因为任务要求「保留**有限**且在量程内的值」，
`NaN`、`Inf` 无论落在哪个区间都不能保留。两端点用 `<=` / `>=`，所以 `0.2` 和 `4.0` 都有效。

![](images/03_anomaly_filter.png)

*图 3：异常副本逐束过滤。缺失 null 画在 12.6 m 处仅用于可视化，不代表真实测距；黑圈标出 25 号（0.20 m）与 65 号（4.00 m）两个端点探针，均保留。*

过滤后的异常副本：

| 指标 | 数量 / 束号 |
|---|---|
| 总束数 | 71 |
| 有效 | **57** |
| 剔除 | **14** |
| 剔除原因：`above_max` | 8 束：0, 1, 2, 3, 4, 10, 35, 50 |
| 剔除原因：`below_min` | 3 束：20, 30, 60 |
| 剔除原因：`missing` | 3 束：5, 45, 55 |
| 有效束号（区间记法） | 6–9, 11–19, 21–29, 31–34, 36–44, 46–49, 51–54, 56–59, 61–70 |
| 两个端点探针 | 25 号（0.20 m）、65 号（4.00 m）均保留 |

异常副本里，45 号束被改成 `null`；但任务 2 只重读**原始** `scan.json`，
所以任务 2 的 45 号束仍然是 20°、2.128356 m。把两份扫描分开保存、分别过滤，
正是为了不让「异常副本」污染后续的点表。

### 3.4 任务 1 输出文件

| 文件 | 内容 |
|---|---|
| `results/scan.json` | 原始扫描，71 束，严格六字段 |
| `results/scan_anomaly.json` | 异常副本（含 null 与超/低量程） |
| `results/scan_generation_trace.csv` | 每束的前/左候选、胜出墙与几何距离 |
| `results/anomaly_injections_applied.csv` | 11 处注入的实际应用记录 |
| `results/filter_records_raw.csv` | 原始扫描逐束 `kept` / `reason` |
| `results/filter_records_anomaly.csv` | 异常副本逐束 `kept` / `reason` |
| `results/valid_beam_ids_raw.txt` | 原始有效束号，每行一个，共 66 行 |
| `results/valid_beam_ids_anomaly.txt` | 异常副本有效束号，每行一个，共 57 行 |
| `results/rejected_beams_raw.csv` | 原始 5 条剔除记录 |
| `results/rejected_beams_anomaly.csv` | 异常副本 14 条剔除记录 |
| `results/filter_summary.json` | 两次过滤的计数、原因分布、有效/剔除束号 |

**不重新编号的依据：** 所有角度都通过 `angle_min_deg + beam_id * angle_increment_deg`
计算，`beam_id` 直接取自数组下标，而不是「过滤后第几行」。任务 2、任务 3 的点表也继续沿用这个原束号。

---

## 四、任务 2：计算并核对雷达点

### 4.1 点的计算

重读**原始** `results/scan.json`，只为过滤后保留的 66 束生成点
（脚本：`code/task2_points_laser.py`）：

```text
theta = radians(angle_min_deg + beam_id * angle_increment_deg)
x_laser_m = r * cos(theta)
y_laser_m = r * sin(theta)
```

输出 `results/points_laser.csv`，表头严格为：

```text
beam_id,angle_deg,range_m,x_laser_m,y_laser_m
```

共 66 行数据，束号仍为 5 ~ 70，没有按 0 ~ 65 重新编号。例如：

| beam_id | angle_deg | range_m | x_laser_m | y_laser_m |
|---:|---:|---:|---:|---:|
| 5 | -60.000 | 4.000000000 | 2.000000000 | -3.464101615 |
| 6 | -58.000 | 3.774159830 | 2.000000000 | -3.200669058 |
| 45 | 20.000 | 2.128355545 | 2.000000000 | 0.727940469 |
| 65 | 60.000 | 3.464101615 | 1.732050808 | 3.000000000 |
| 70 | 70.000 | 3.192533317 | 1.091910703 | 3.000000000 |

（表内只列了首尾和手算束，完整 66 行见 `results/points_laser.csv`。）

所有有效点中，前墙点 59 个（束号 5 ~ 63），左墙点 7 个（束号 64 ~ 70）。
用 CSV 中的舍入值反算墙面偏差：

| 墙面 | 有效点数 | 最大绝对偏差 / m |
|---|---:|---:|
| 前墙 `x = 2.0` | 59 | `4.83e-13` |
| 左墙 `y = 3.0` | 7 | `3.89e-13` |

最大偏差远小于任务书要求的 `0.001 m`，量级来自 JSON 距离保留 12 位小数。

### 4.2 等比例墙面图与两束手算

![](images/04_points_laser.png)

*图 4：`x` 与 `y` 使用相同比例（`axis_equal`），蓝色为前墙点、绿色为左墙点；星形标出两束手算束。*

**手算束 45（前墙，20°）**

```text
θ    = -70° + 45 × 2° = 20°
cos20° = 0.939693，sin20° = 0.342020
前墙候选 a/cosθ = 2.0 / 0.939693 = 2.128356 m
左墙候选 b/sinθ = 3.0 / 0.342020 = 8.771413 m
取较小者 -> 前墙, r = 2.128356 m
x = r·cos20° = 2.128356 × 0.939693 = 2.000000 m
y = r·sin20° = 2.128356 × 0.342020 = 0.727940 m
|x - 2.0| = 0.000000 m
```

**手算束 65（左墙，60°）**

```text
θ    = -70° + 65 × 2° = 60°
cos60° = 0.500000，sin60° = 0.866025
前墙候选 a/cosθ = 2.0 / 0.500000 = 4.000000 m
左墙候选 b/sinθ = 3.0 / 0.866025 = 3.464102 m
取较小者 -> 左墙, r = 3.464102 m
x = r·cos60° = 3.464102 × 0.500000 = 1.732051 m
y = r·sin60° = 3.464102 × 0.866025 = 3.000000 m
|y - 3.0| = 0.000000 m
```

注意 65 号束的前墙候选正好是 `4.0 m`，它虽然落在量程上端点，但并不是最近交点；
按「取可用候选中的最小值」规则，应选左墙的 `3.464102 m`。这也说明「端点在量程内」
和「哪个墙是最近交点」是两个独立判断：前者只影响保留/剔除，后者在候选中取最小。

两束手算记录保存在 `results/laser_points_checks.json`，并与 CSV 数值一致。
图中两束的投影点都精确落在对应墙线上，视觉上重合不是画图误差。

---

## 五、任务 3：生成车体坐标下的射线

### 5.1 安装参数与坐标系

在 `base_link` 下自行标注雷达安装平移与偏航（`input/install.json`）：

| 参数 | 取值 |
|---|---|
| `base_frame_id` | `base_link` |
| `laser_frame_id` | `laser` |
| 平移 `t` | `x = 0.25 m`，`y = 0.10 m`，`z = 0.00 m` |
| 偏航 `yaw` | **+15.0°**（`0.261799388 rad`） |
| 正变换约定 | `p_base = R_z(yaw) · p_laser + t` |
| ROS 发布方式 | `base_link -> laser`，平移 `(0.25, 0.10, 0)`，yaw `15°`，pitch/roll 为 0 |

![](images/05_frames_install.png)

*图 5：黑色为 `base_link`，红色为 `laser`；`yaw=+15°` 表示 laser 的 `+x` 相对 base 的 `+x`
逆时针转 15°（ROS REP-103 的右手系、逆时针为正）。*

> ROS 的 `tf2` 命令行以弧度为单位；如果写成 `static_transform_publisher 0.25 0.10 0 0.261799 0 0 base_link laser`
> 才是 15°。本周 `scan.json` 和 `install.json` 中显示的是度，脚本内部转换后再参与三角函数计算。

### 5.2 正变换与 `points_base.csv`

每条有效射线的**起点**都是雷达原点在 base 下的位置 `t = (0.25, 0.10)`，
命中点按下面的二维旋转平移计算（脚本：`code/task3_base_transform.py`）：

```text
hit_x = tx + cos(yaw) * x_laser - sin(yaw) * y_laser
hit_y = ty + sin(yaw) * x_laser + cos(yaw) * y_laser
```

输出 `results/points_base.csv`，表头为
`beam_id,origin_x_m,origin_y_m,hit_x_m,hit_y_m`，共 66 行，束号 5 ~ 70。
所有行的起点都是 `(0.250000000, 0.100000000)`；例如：

| beam_id | origin_x_m | origin_y_m | hit_x_m | hit_y_m |
|---:|---:|---:|---:|---:|
| 5 | 0.250000000 | 0.100000000 | 3.078427125 | -2.728427125 |
| 6 | 0.250000000 | 0.100000000 | 3.010245762 | -2.473970814 |
| 45 | 0.250000000 | 0.100000000 | 1.993446796 | 1.320774589 |
| 65 | 0.250000000 | 0.100000000 | 1.146575473 | 3.446065215 |
| 70 | 0.250000000 | 0.100000000 | 0.528247613 | 3.280384764 |

**为什么起点不是 base 原点：** 任务 3 说的是「将每束起点与命中点换到车体坐标」，
激光射线的物理起点就是雷达，所以把 `(0, 0)` 从 laser 系换到 base 系得到 `t`。
在 `base_link` 下仍然画从 `base_link` 原点出发的线，会把安装平移重复加两次，
也会让下一周的栅格更新把射线起点算错。

![](images/06_base_rays.png)

*图 6：每条射线从红色圆点 `t=(0.25,0.10)` 出发，到各自的命中点；
两面墙也已经按同一变换转进 base 系。*

### 5.3 反算核对一束（beam 65）

按任务书要求「先减安装平移，再按负偏航旋转」：

```text
p_laser = R_z(-yaw) · (p_base - t)
```

取 65 号束（与任务 2 的左墙手算束同一束）：

| 步骤 | x / m | y / m |
|---|---:|---:|
| laser 系原始点 `p_laser` | 1.732050808 | 3.000000000 |
| 安装平移 `t` | 0.250000000 | 0.100000000 |
| `p_base`（来自 `points_base.csv`） | 1.146575473 | 3.446065215 |
| 减去平移 `p_base - t` | 0.896575473 | 3.346065215 |
| 旋转 `-15°` 后 | 1.732050808385098 | 2.999999999831783 |
| 与原始点比较的绝对误差 | `3.85e-10` | `1.68e-10` |

欧氏误差 `4.20e-10 m`，远小于 `0.001 m`；`results/base_checks.json` 的
`inverse_check.pass` 为 `true`。全 66 束逐束做同样反算，最大往返误差为
`6.74e-10 m`（来自 CSV 只保留 9 位小数），也在容差内。

行数与束号检查：

```text
points_laser.csv 行数 = 66
points_base.csv  行数 = 66
两表 beam_id 列表完全相同（5..70）
所有 origin_x_m = 0.25，origin_y_m = 0.10
```

---

## 六、调整记录与复测

这是本周任务书要求记录的「一处调整」。

**调整对象：首角视场（`angle_min_deg` / 束数）。**
初版参数（`input/scan_settings_v0.json`）为 `[-30°, +30°]`、2° 步长、31 束、量程 0.2–4.0 m。
运行后发现：

```text
v0：总束数 31，有效 31，前墙 31，左墙 0，剔除 0
```

左墙为 0 的原因不是代码或公式错误，而是几何上没有到达左墙的射线：
左墙胜出需要 `θ > arctan(b/a) = arctan(1.5) ≈ 56.31°`，而初版最大角度只有 30°。
因此把视场扩大到 `[-70°, +70°]`（2° 步长、71 束），**角间隔与量程保持不变**，
只改变首角与束数，做受控复测。

| 指标 | 调整前（v0） | 调整后（最终） |
|---|---:|---:|
| 首束角 / 末束角 | `-30° / +30°` | `-70° / +70°` |
| 束数 | 31 | 71 |
| 角间隔 | 2° | 2° |
| 量程 | 0.2–4.0 m | 0.2–4.0 m |
| 有效束数 | 31 | **66** |
| 前墙有效点 | 31 | **59** |
| 左墙有效点 | **0** | **7** |
| 剔除束数 | 0 | 5（均为 above_max） |
| 每面墙 ≥ 2 个有效点 | **不通过** | **通过** |

复测脚本：`code/retest_adjustment.py`；结果：`results/adjustment_retest.json`。
扩大视场后，不仅左墙出现了 7 个点，还自然产生了 5 束斜前方超量程读数，
使「逐束过滤」在原始扫描上也有了实际作用；这说明调整后的参数既能覆盖两面墙，
也能检验量程过滤规则。

---

## 七、核对与测试

### 7.1 独立自检

`code/check_week4.py` 不调用生成脚本的核心函数，而是用独立实现重新算一遍公式与数据规则，
再对照交付文件。运行：

```bash
python code/check_week4.py
```

数据与公式部分共 122 项检查、报告图片/文档引用 7 项检查，合计 129 项全部 `PASS`。
检查结果保存在 `results/check_week4_report.txt`，完整运行日志在 `run_log.txt`。

### 7.2 核对清单

| 检查项 | 结果 |
|---|---|
| `scan.json` 恰好包含任务书六字段，长度 71 | PASS |
| 71 束距离与独立重算一致（容差 1e-9 m） | PASS |
| 原始过滤：66 保留 / 5 剔除，全为 `above_max` | PASS |
| 异常副本：57 保留 / 14 剔除（above 8、below 3、missing 3） | PASS |
| 0.2 m、4.0 m 端点保留；0.199999、4.000001 被剔除 | PASS |
| `None` / `NaN` / `Inf` / bool / 字符串均按规则拒绝 | PASS |
| θ=0° 跳过左墙；θ=±90° 跳过前墙；无候选返回 `null` | PASS |
| `points_laser.csv` 66 行，束号 5..70 未重编号 | PASS |
| 前墙点 59、左墙点 7，均 ≥ 2；墙面最大偏差 < 1e-6 m | PASS |
| 两束手算（45 / 65）与 CSV、JSON 一致，偏差 ≤ 0.001 m | PASS |
| `points_base.csv` 66 行，与 laser 表束号完全一致 | PASS |
| 所有起点等于 `(0.25, 0.10)`，正变换误差 < 1e-6 m | PASS |
| 65 号束反算误差 `4.20e-10 m` ≤ 0.001 m | PASS |
| 全 66 束最大往返误差 `6.74e-10 m` ≤ 0.001 m | PASS |
| 调整前后复测：31/31/0 → 66/59/7 | PASS |
| 报告所需 6 张图存在，图片路径全部可解析 | PASS |

### 7.3 边界与鲁棒性测试

除了自身数据，`check_week4.py` 还直接测试了过滤函数的边界输入：

```text
0.2      -> 保留（下端点）
4.0      -> 保留（上端点）
0.199999 -> below_min
4.000001 -> above_max
null     -> missing
NaN      -> not_finite
Inf      -> not_finite
True     -> invalid_type
"4.0"    -> invalid_type
```

这组单测正是为了避免只对「当前这份数据」碰巧正确：下一周如果输入变成别的量程或别的墙距，
端点、非有限值和类型错误的处理仍然有明确依据。

---

## 八、问题与解决

| # | 现象 | 原因 | 解决 |
|---:|---|---|---|
| 1 | 初版 31 束全部命中前墙，左墙 0 点 | 视场最大 30° 小于左墙胜出阈值 56.31° | 视场扩到 `±70°`，复测得到左墙 7 点（第六节） |
| 2 | 原始 `scan.json` 中为什么有 > 4.0 m 的距离 | 生成脚本保存的是几何距离，量程约束留给过滤统一处理 | 过滤时按 `range_min <= r <= range_max` 剔除 5 束，并保留上端点 4.0 m 的 5 号束 |
| 3 | `cos(90°)` 在 Python 里不是精确 0 | 浮点三角函数误差约 `6.1e-17` | 用 `eps = 1e-12` 判定平行，避免产生巨大候选距离 |
| 4 | 反算误差不是绝对 0 | CSV 坐标保留 9 位小数，反算用到的是舍入后的值 | 保留 9 位小数，最大往返误差 `6.74e-10 m`；任务容差为 `1e-3 m`，余量充足 |
| 5 | 异常副本把 45 号束改成 null、65 号束改成 4.0，会不会影响任务 2 的手算 | 任务 2 要求重读**原始** `scan.json`，不是异常副本 | 两份扫描分开存；任务 2 只读 `results/scan.json`，任务 1 的异常副本只在过滤演示中使用 |
| 6 | 图 2/图 3 图例曾遮住数据点 | 数据区域较满，图例放在坐标区内部 | 把图例移到坐标区右侧，所有缺测点和端点探针都可见 |

---

## 九、实验总结

本周完成了从「墙面几何」到「车体射线」的完整链条：

1. 用两面直角墙生成了 71 束扫描，原始扫描 66 束有效、5 束超量程剔除；
   异常副本 57 束有效、14 束剔除（含 3 处缺测），两个量程端点均保留，束号全程未重编号。
2. 只用原始扫描重算了 66 个雷达点，前墙 59 点、左墙 7 点，
   墙面最大偏差为 `4.83e-13 m`，两束手算与程序结果一致。
3. 在 `base_link` 下标注了雷达平移 `(0.25, 0.10) m`、偏航 `+15°`，
   生成 `points_base.csv`；65 号束反算误差 `4.20e-10 m`，
   全表最大往返误差 `6.74e-10 m`，均在 `0.001 m` 内。
4. 记录了一次有数据支撑的参数调整：把视场从 `±30°` 扩大到 `±70°`，
   左墙有效点从 0 增至 7，复测通过。

下周「沿每条有效射线更新栅格」可以直接使用 `results/points_base.csv`：
`origin_x_m`、`origin_y_m` 是每条射线的起点，`hit_x_m`、`hit_y_m` 是终点；
两表的 `beam_id` 与原始扫描一致，便于在栅格中回溯到具体束号。

---

## 附录 A：文件清单

```text
Week4/（提交目录）
├─ README.md
├─ team_高恒骏_week4_draft.md
├─ team_高恒骏_week4_final.md / .docx / .pdf
├─ run_log.txt
├─ input/
│  ├─ walls.json
│  ├─ scan_settings.json
│  ├─ scan_settings_v0.json
│  ├─ anomaly_plan.csv
│  └─ install.json
├─ code/
│  ├─ laser_common.py
│  ├─ task1_generate_scan.py
│  ├─ task1_make_anomaly.py
│  ├─ task1_filter_scan.py
│  ├─ task2_points_laser.py
│  ├─ task3_base_transform.py
│  ├─ retest_adjustment.py
│  ├─ make_diagrams.py
│  ├─ check_week4.py
│  └─ run_all.py
├─ results/
│  ├─ scan.json / scan_anomaly.json
│  ├─ scan_generation_trace.csv
│  ├─ anomaly_injections_applied.csv
│  ├─ filter_records_raw.csv / filter_records_anomaly.csv
│  ├─ valid_beam_ids_raw.txt / valid_beam_ids_anomaly.txt
│  ├─ rejected_beams_raw.csv / rejected_beams_anomaly.csv
│  ├─ filter_summary.json
│  ├─ points_laser.csv / points_base.csv
│  ├─ laser_points_checks.json / base_checks.json
│  ├─ adjustment_retest.json
│  └─ check_week4_report.txt
├─ images/
│  ├─ 01_scene_dimensions.png
│  ├─ 02_raw_scan.png
│  ├─ 03_anomaly_filter.png
│  ├─ 04_points_laser.png
│  ├─ 05_frames_install.png
│  ├─ 06_base_rays.png
│  └─ 截图清单.md
```

> 完整交付包另含 `00_完整流程.md / .docx / .pdf` 和 `_windows/`（md→docx、docx→pdf、打包脚本），
> 它们是本机辅助工具，不随提交 zip 上传；提交目录以 `dist/Week4/` 为准。
> 上传 GitHub 时目录名沿用前几周命名：`Week4_高恒骏_组3_2025020066/`（内容与 `dist/Week4/` 相同）。

---

## 附录 B：两次有效束号与剔除记录

### B.1 两次过滤的有效束号

| 过滤对象 | 有效束号 | 数量 |
|---|---|---:|
| 原始 `scan.json` | 5, 6, 7, ..., 70（连续） | 66 |
| 异常副本 `scan_anomaly.json` | 6–9, 11–19, 21–29, 31–34, 36–44, 46–49, 51–54, 56–59, 61–70 | 57 |

### B.2 异常副本的 14 条剔除记录

| 束号 | 角度 / ° | 距离值 / m | 原因 |
|---:|---:|---:|---|
| 0 | -70 | 5.847609 | above_max |
| 1 | -68 | 5.338934 | above_max |
| 2 | -66 | 4.917187 | above_max |
| 3 | -64 | 4.562344 | above_max |
| 4 | -62 | 4.260109 | above_max |
| 5 | -60 | null | missing |
| 10 | -50 | 9.500000 | above_max |
| 20 | -30 | 0.120000 | below_min |
| 30 | -10 | 0.150000 | below_min |
| 35 | 0 | 12.000000 | above_max |
| 45 | 20 | null | missing |
| 50 | 30 | 5.005000 | above_max |
| 55 | 40 | null | missing |
| 60 | 50 | -0.500000 | below_min |

原始扫描的剔除记录为其中 0–4 号束（5 条，原因均为 `above_max`）。
完整、逐束、机器可读的记录见 `results/filter_records_*.csv`、`rejected_beams_*.csv`
和 `valid_beam_ids_*.txt`。

---

## 附录 C：复现命令与字段说明

### C.1 最小复现命令

```bash
cd Week4
python code/run_all.py
```

预期最后几行包含：

```text
[retest] after: FOV=[-70.0, 70.0] beams=71, valid=66 (front=59, left=7), rejected=5 {'above_max': 5}, pass=True
...
SUMMARY: ...
ALL CHECKS PASSED
```

### C.2 字段说明

| 文件 | 字段 | 含义 |
|---|---|---|
| `results/scan.json` | `frame_id` | 坐标系，取 `laser` |
|  | `angle_min_deg` | 第 0 束角度（度） |
|  | `angle_increment_deg` | 束间角间隔（度） |
|  | `range_min_m` / `range_max_m` | 量程，端点有效 |
|  | `ranges_m` | 每束几何距离，允许 `null` |
| `results/points_laser.csv` | `beam_id` | 原束号 |
|  | `angle_deg` | 由原束号还原的角度（度） |
|  | `range_m` | 原始距离（米） |
|  | `x_laser_m` / `y_laser_m` | laser 系投影坐标（米） |
| `results/points_base.csv` | `beam_id` | 与原始扫描一致的原束号 |
|  | `origin_x_m` / `origin_y_m` | 射线起点（雷达在 base_link 下的安装位置） |
|  | `hit_x_m` / `hit_y_m` | 命中点在 base_link 下的坐标 |

---

## 附录 D：提交信息

- 组号：3　姓名：高恒骏　学号：2025020066
- 仓库地址：https://github.com/Hans-RDP/work_2025020066/tree/main/Week4_高恒骏_组3_2025020066
- 仓库目录：`Week4_高恒骏_组3_2025020066/`
- 报告命名：`team_高恒骏_week4_final.md`（草稿：`team_高恒骏_week4_draft.md`）
- 提交方式：个人 GitHub 仓库 → 打包发给组长 → 组长汇总发到老师邮箱
