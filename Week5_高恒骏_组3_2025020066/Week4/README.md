# Week 4 输入（高恒骏的原始周次文件）

本目录复制自本人真实的 Week 4 提交，不是从 Week 5 的 bag 反推的：

| 来源文件 | 本目录副本 |
|---|---|
| `Week4/results/points_base.csv` | `points_base.csv` |
| `Week4/input/install.json` | `install.json` |
| `Week4/input/scan_settings.json` | `scan_settings.json` |
| `Week4/results/scan.json` | `scan.json` |
| `Week4/results/points_laser.csv` | `points_laser.csv` |

学生：高恒骏；第 3 组；学号 2025020066。

## 实际输入参数

- Week 4 扫描：71 束，首束 `-70°`、角间隔 `2°`、量程 `0.2–4.0 m`；原始有效 66 束（束号 5–70），5 束因超过量程被剔除。
- Week 4 安装：`base_link -> laser`，平移 `(0.25, 0.10, 0.0)` m，偏航 `+15.0°`；`install.json` 记录 `p_base = R_z(yaw) * p_laser + t`。
- `points_base.csv` 的 66 行已经是 `base_link` 下的起终射线，所有行的起点均为 `(0.25, 0.10)`，命中点为 Week 4 已算好的 `hit_x_m,hit_y_m`。**Week 5 直接读取这两列，不再重复旋转/平移**，否则会二次施加安装变换。
- Week 5 的 `build_map.py` 会读取 `install.json` 并核对 `base_frame_id=base_link`、激光平移是否与表中 66 个共同起点一致；安装检查结果写入每张图的 `checks.json`。

Week 4 的原始记录、手算和自检见同工作区的 `Week4/` 完整交付包；本目录只保留 Week 5 需要的输入及最简来源副本。

## 替换

Week 5 默认读取本目录的 `points_base.csv`。如果改用另一份 Week 4 表，替换该文件与 `install.json`，回到 `Week5/` 执行 `python run_all.py` 即可；`run_all.py` 不会再从 `week5_laser.bag` 生成 Week 4 表。
