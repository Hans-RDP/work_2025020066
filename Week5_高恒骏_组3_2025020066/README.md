# 项目 3 · Week 5 提交包（高恒骏，第 3 组，2025020066）

仓库地址：<https://github.com/Hans-RDP/work_2025020066/tree/main/Week5_高恒骏_组3_2025020066>

## 先看哪里

- 最终报告：`team_高恒骏_week5_final.md`
- 中英对照本周报告：`项目3_Week5_本周报告_中英对照_高恒骏.docx` / `.pdf`
- 3 分钟汇报 PPT：`项目3_Week5_3分钟汇报_中英对照_高恒骏.pptx` / `.pdf`
- 3 分钟讲稿：`项目3_Week5_3分钟汇报讲稿_中英对照_高恒骏.docx` / `.pdf`
- 草稿：`team_高恒骏_week5_draft.md`
- 源码、运行说明、配置、结果与日志：`Week5/`（入口 `Week5/README.md`）
- 真实 Week 4 输入与安装记录：`Week4/`（入口 `Week4/README.md`）
- 原始实车录包：`week5_laser.bag`（用于本周的 Week 6 交接记录，不用于 Week 5 建图）
- 课程任务书：`Week5任务要求.md`

## 一键复现

```powershell
cd Week5
python -m pip install -r requirements.txt
python run_all.py
```

Week 5 使用本人真实的 Week 4 表：66 束有效射线（束号 5–70），安装平移 `(0.25,0.10,0)` m、偏航 `+15°`。所有数值由这张表重建；10 cm 结果作为单变量复测与 5 cm 首轮并列保留。

## 统一录包说明

本包采用课程统一录包，采集人和场地不填。实车录包有效时段 **0.0–58.2 s**（整包连续；严格动态 TF 覆盖从第 2 帧 0.243 s 起、580/582 帧），回访段 **49.0–58.2 s**；判定依据和轨迹/激光证据见 `Week5/handoff/valid_period_and_revisit.json`、`README.md` 和两张 handoff 图。

## 说明

`week5_laser.bag` 的 `base_link -> laser_frame` 实车外参为 `(0.19,0,0.25)` m、yaw `0.06 rad`，与 Week 4 合成安装条件不同；Week 5 只用 Week 4 表，Week 6 使用实车扫描时必须改用 bag 里的 TF。详见最终报告第 1、5 节。
