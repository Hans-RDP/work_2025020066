# Week4 提交说明

- 组号：3　姓名：高恒骏　学号：2025020066
- 仓库目录：Week4_高恒骏_组3_2025020066（与前几周一致；本包内容直接放入该目录）
- 对应任务书：Week4任务要求.pdf（2026-12-13）
- 报告：`team_高恒骏_week4_final.md`（同目录另有 `.docx` / `.pdf`）；草稿：`team_高恒骏_week4_draft.md`
- 输入：`input/`（墙距、扫描参数、异常注入计划、安装参数）
- 代码：`code/`（任务 1–3、复测、画图、自检、一键运行）
- 结果：`results/`（`scan.json`、`scan_anomaly.json`、`points_laser.csv`、`points_base.csv` 等）
- 图片：`images/`（报告用相对路径引用）
- 运行日志：`run_log.txt`
- 自检：`python code/run_all.py`

## 一键复现

```bash
cd Week4
python code/run_all.py
```

## 关键参数

- 前墙 x = a = 2.00 m，左墙 y = b = 3.00 m
- 首束角 -70°，角间隔 2°，71 束，量程 0.2–4.0 m（端点有效）
- 原始扫描：有效 66 束（前墙 59、左墙 7），剔除 5 束（超上量程）
- 异常副本：有效 57 束，剔除 14 束（above_max 8、below_min 3、missing 3）
- 安装：t = (0.25, 0.10) m，yaw = +15°
- 65 号束反算误差 4.20e-10 m；全表最大往返误差 6.74e-10 m

## 一次调整

视场由 [-30°, +30°] 扩大到 [-70°, +70°]：左墙有效点 0 → 7，
详见 `results/adjustment_retest.json` 与终稿第六节。

完整操作流程（本机工具、转换、打包）见完整包中的 `00_完整流程.md`。
