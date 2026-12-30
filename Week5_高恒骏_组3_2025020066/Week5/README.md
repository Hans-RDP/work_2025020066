# Week 5｜用射线观测更新一块占据栅格

仓库地址：<https://github.com/Hans-RDP/work_2025020066/tree/main/Week5_高恒骏_组3_2025020066>

本目录保存源码、运行说明、配置、结果和日志。建图输入是本人真实的 Week 4 表 `../Week4/points_base.csv`（66 束）和安装记录 `../Week4/install.json`；`../week5_laser.bag` 是组内 Week 6 实车采集的原始包，本目录只用它生成交接盘点，不参与本周建图。

## 1. 运行

环境：Python 3.14.3，NumPy 2.4.5，Matplotlib 3.10.9。无需安装 ROS 或 `rosbags`；`src/lz4_frame.py` 是纯 Python LZ4 帧解码器，`src/bag_reader.py` 读取 ROS1 bag 的 `/scan`、`/tf`、`/odom`、`/tf_static`。

在本目录执行：

```powershell
python -m pip install -r requirements.txt
python run_all.py
```

`run_all.py` 依次启动独立进程：

1. 运行 13 个单元测试；
2. 盘点 `../week5_laser.bag`，写 `handoff/bag_inventory.json`，并判断有效时段与回访段；
3. 用同一张 Week 4 表建立 5 cm 与 10 cm 两张图；
4. 分别做单束评分、重复/冲突测试；
5. 另起进程读回并验证；
6. 比较两种分辨率和路径长度。

输出保存在 `logs/run_all.log`。如果 `../Week4/points_base.csv` 或 `../Week4/install.json` 不存在，程序会直接报错，提示补输入，而不会擅自用 bag 代替。

## 2. 目录

| 路径 | 说明 |
|---|---|
| `config/res_0p05.json` | 5 cm 建图参数 |
| `config/res_0p10.json` | 10 cm 单变量复测参数 |
| `config/scoring.json` | 单束评分的原位置与偏移位置 |
| `src/grid_geometry.py` | 米制坐标↔行列、边界判断、Amanatides–Woo 射线遍历 |
| `src/occupancy.py` | 对数几率更新、观测标记、计数、保存/读回 |
| `src/build_map.py` | 建图、起终格对照、边界/安装/同格/未知检查、绘图 |
| `src/scoring.py` | 单束命中/空闲两项评分及偏移对照 |
| `src/repeat_conflict.py` | 同一格重复命中和相反证据 |
| `src/verify_reload.py` | 独立进程读回和继续更新检查 |
| `src/compare_resolution.py` | 5 cm/10 cm 对照 |
| `src/bag_inventory.py`、`src/handoff_validation.py`、`src/bag_reader.py`、`src/lz4_frame.py` | bag 盘点、有效时段与回访判定；无 ROS 依赖 |
| `src/tests/test_core.py` | 13 个单元测试 |
| `results/res_0p05/` | 5 cm 结果及所有检查 |
| `results/res_0p10/` | 10 cm 复测结果；5 cm 首轮未覆盖 |
| `results/resolution_comparison.*` | 分辨率对照表 |
| `handoff/bag_inventory.json` | Week 6 交接用 bag 话题、帧名、时间覆盖、外参 |
| `handoff/valid_period_and_revisit.json` | 有效时段、回访段、odom 轨迹和激光相关性依据 |
| `handoff/fig_trajectory_revisit.png`、`fig_revisit_scans.png` | 轨迹和激光回访证据图 |
| `logs/run_all.log` | 一次完整运行的命令和输出 |

## 3. 网格与更新约定

- 坐标系：`base_link`，输入已经是 Week 4 的 `points_base.csv`；不再重复施加 `install.json` 的 15° 偏航，只用安装记录核对帧名与激光原点 `(0.25,0.10)`。
- 数组顺序：`[row, col] = [y, x]`；`col = floor((x-origin_x)/resolution)`，`row = floor((y-origin_y)/resolution)`。`row=0` 在最低 y，图像用 `origin='lower'` 显示。
- 原点：地图左下角；右上边界 `origin + n*resolution` 是开区间，越界先判断，不环绕。
- 5 cm：原点 `(-0.75, -3.75)`，尺寸 `97 × 165`，四边留 `1.0 m`；10 cm：原点 `(-0.80, -3.80)`，尺寸 `49 × 83`。
- 更新：初始对数几率 0；空闲增量 `-0.4`；命中增量 `+0.8`；截断 `[-4.0, +4.0]`；`p = 1/(1+exp(-l))`；初值 0.5，理论上限/下限约 `0.9820/0.0180`。
- 一条射线：最后一个格子是命中，只加占用证据；前面所有格子是空闲，只加空闲证据；起终同格时只有一个命中，不加空闲。遍历若有角点接触，按对角格前进，不插入只接触角的侧格。
- 未知标记：`known.npy` 为 False 的格子从未更新；即使某格命中/空闲证据相抵后 `p=0.5`，它仍是 `known=True`。实际 5 cm 的 Week 4 数据中没有恰好相抵的已知格（`known_with_zero_log_odds=0`），相抵情形由独立小图测试验证。

## 4. 关键结果

5 cm 图：

- 66 束有效射线；遍历格数合计 4,358；已观测 2,837；未知 13,168；整图 16,005 格。
- 已知空闲 2,771；已知占据 66；每条射线命中格互不重合。
- 所查射线为 `beam_id=45`（Week 4 的手算束，20°、2.128356 m），路径 59 格（58 个空闲 + 1 个命中），命中格 `(row=101,col=54)`，原位置命中概率 `0.689974`，原位置空闲平均分 `0.734561`。
- 独立进程读回 20/20 项通过；在内存副本上再给命中格加一次命中，`p` 从 `0.689974` 变为 `0.832018`，未改动磁盘图。
- 重复命中 4 次达到 `+4` 上限（`p≈0.9820`）；再施加 20 次相反空闲证据达到 `-4` 下限（`p≈0.0180`）。

10 cm 单变量复测：

- 网格变为 `49 × 83`（4,067 格），已观测 861、未知 3,206；同一射线路径由 59 格变为 30 格。
- 命中评分 `0.832018`（该粗格合入了两次命中），空闲评分 `0.839408`；5 cm 分别为 `0.689974` 和 `0.734561`。
- 两组结果分别保留在 `results/res_0p05/` 和 `results/res_0p10/`。这是一次有理由的分辨率复测，地图大小、路径和分数不作优劣排名。

## 5. 手动逐项运行

```powershell
python -m unittest discover -s src/tests -t . -v

python -m src.bag_inventory --bag ../week5_laser.bag `
  --out handoff/bag_inventory.json
python -m src.handoff_validation --bag ../week5_laser.bag `
  --out-dir handoff

python -m src.build_map --config config/res_0p05.json
python -m src.scoring --map-dir results/res_0p05 `
  --points-csv ../Week4/points_base.csv --beam-id 45 `
  --offsets-config config/scoring.json
python -m src.repeat_conflict --map-dir results/res_0p05 --repetitions 20
python -m src.verify_reload --map-dir results/res_0p05 `
  --points-csv ../Week4/points_base.csv --beam-id 45

python -m src.build_map --config config/res_0p10.json
python -m src.scoring --map-dir results/res_0p10 `
  --points-csv ../Week4/points_base.csv --beam-id 45 `
  --offsets-config config/scoring.json
python -m src.repeat_conflict --map-dir results/res_0p10 --repetitions 20
python -m src.verify_reload --map-dir results/res_0p10 `
  --points-csv ../Week4/points_base.csv --beam-id 45

python -m src.compare_resolution --first results/res_0p05 `
  --second results/res_0p10 --out-dir results
```

## 6. 读回文件

每个结果目录都保存：

- `metadata.json`：坐标系、原点、尺寸、分辨率、更新参数、数组清单、安装检查、统计；
- `log_odds.npy`：证据数组（float64）；
- `known.npy`：观测标记（bool）；
- `probability.npy`：概率数组（float64）；
- `hit_count.npy`、`free_count.npy`：两类证据计数；
- `class_label.npy`：0 未知 / 1 已知空闲 / 2 已知占据；
- `start_end_cells.csv`：全部 66 束的起点/终点行列与格心误差；
- `ray_record.csv`：`beam 45` 逐格更新前后值；
- `checks.json`：安装、边界、同格、未知与相抵检查；
- `scores.csv`、`score_details.csv`、`score_summary.json`：单束评分；
- `repeat_conflict.csv`、`repeat_conflict.json`：重复/冲突记录；
- `reload_check.json`：独立进程读回结果；
- `fig_*.png`：地图、射线、评分、重复/冲突图。

## 7. 输入与交接提醒

- Week 4 表是 71 束中过滤后的 66 束（束号 5–70），安装为 `t=(0.25,0.10,0)`、`yaw=15°`。安装记录只用于核对，不重复变换。
- `week5_laser.bag` 是课程统一实车包：582 帧 `/scan`、5540 条 `/odom`、7568 条 `/tf`、3 条 `/tf_static`；采集人和场地不要求填写。有效时段为 **0.0–58.2 s**（整包连续；`/scan` 覆盖 0.039–58.109 s）。严格动态 TF 覆盖时，前两帧缺前置 `base_link -> laser_frame`，从第 2 帧 `seq=18933`（0.243 s）起共 580/582 帧可用，严格范围 0.243–58.109 s。
- 回访段为 **49.0–58.2 s**：全程里程计 12.375 m，起点/终点仅差 0.651 m；2.5 s 与 55/57/58 s 的激光 range 相关系数为 0.979/0.976/0.976，中段 35/45 s 接近 0。自动 0.70 m 距离阈值从 47.0 s 起检出回访，报告采用保守的 49.0–58.2 s 窗口；依据在 `handoff/valid_period_and_revisit.json`。
- 实车 `base_link -> laser_frame` 为 `(0.19,0,0.25)`、yaw `0.06 rad`，与 Week 4 的合成安装条件不同，**Week 6 使用实车扫描时以 bag 里的 TF 为准**，不要混用。
- bag 的 `/scan` 第一帧比第一条 `/tf` 和 `/odom` 早约 69.723 ms；Week 6 取动态变换时应从覆盖后的扫描开始，或显式插值/剔除。
- 本作业的单束评分使用建图观测作自查，不能据此推断独立定位精度。
