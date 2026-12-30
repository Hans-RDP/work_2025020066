# Week 5 任务书｜用射线观测更新一块占据栅格

项目 3 · 基于小车的二维激光雷达的建图与定位

## 一、课程目标

读取本人 Week4 的 `points_base.csv` 与安装记录，在车体坐标中建立一块可以保存、读回和评分的占据栅格。每束已经有起点和命中点，本周要解释沿途各格发生了什么变化。

## 二、教学内容

1. **分辨率、原点与数组索引。** 将米制坐标换为格号，区分负坐标、越界和数组行列。
2. **射线遍历与概率更新。** 分开处理经过、命中和从未观测的格子，解释重复证据怎样累积。
3. **地图存储与单束评分。** 用同一条射线检验墙面与空闲位置的评分，验证读回后能否继续更新。

## 三、三项必做任务

### 任务 1｜把实际射线转换到网格

使用本人表中的全部 `beam_id,origin_x_m,origin_y_m,hit_x_m,hit_y_m`。坐标已在 `base_link` 下，保留原束号。统计起点与命中点的范围，选择分辨率（米/格），在四周留边，确定左下角原点、宽和高。写明 x、y 对应哪一列、哪一行。

每轴按 `floor((坐标−原点)/分辨率)` 求格号。用格子中心反算米制位置，检查原点、右上边界及负方向越界，访问数组前完成判断。选一束手算，说明负的车体坐标何时仍在地图内。

**提交与自查**　提交网格参数、转换代码、按实际束数生成的起终格对照表及边界测试。逐轴核对原坐标与格心之差不超过半格，边界外的格子不能绕到数组另一端。

### 任务 2｜实现概率更新

自行实现一条线段的逐格遍历，包含起点与终点。经过格增加空闲证据，命中格单独增加占用证据。起终同格时只计一次命中。保留观测标记，使从未观测的格子可与证据相抵的格子区分。

选择更新方法，记录初值、两种增量、概率换算和上下限。逐束插入，按实际坐标方向绘图。在图中区分未知、空闲和命中，标出所查射线。回查一束经过的所有格，核对每次更新前后数值与终点处理。

**提交与自查**　提交遍历和更新函数、逐格记录、占据图、同格检查与未知格检查。统计整图已观测与未知格数，解释多束经过同一格时为什么不能把各束遍历长度直接相加作为已观测格数。

### 任务 3｜读回栅格并做单束评分

保存参考系、原点、尺寸、分辨率、更新参数、证据数组与观测标记。另开进程读回，核对几何参数、格号、已知范围和概率。用同一束真实计算所得的命中格及沿途已观察到的空闲格，比较原位置与偏移位置的占用评分。解释未知或越界时如何处理。

在独立副本上给同一格重复施加命中，再加入相反证据，记录概率变化与饱和情况。将其标为算法边界测试。另改一次分辨率，从原表重建，比较网格大小、同一束的路径长度（格数）和两项评分，保留首轮。

**提交与自查**　提交可重载栅格、读回程序、重复与冲突记录、评分对照和复测说明。单束评分使用建图观测作自查，不能据此推断独立定位精度。

**Week6 交接**　教师统一组织 DT-mini 录制，组内轮值核对墙角、通道与回访时段。附本组 `/scan`、`/odom`、`/tf`、`/tf_static` 的采集人、场地、帧名、时间覆盖与外参核查记录。动态变换要覆盖所用时刻，静态变换核对父子帧。下一周用实车扫描重新建立空白子图，复用本周的更新和评分函数。无需个人另采素材。

## 四、提交与评价

按格号与边界、更新证据、读回与评分三项评价。使用自己的有效束数与安装条件，说明选参依据。地图大小、命中格总量和图片外观不作排名。

1. 三项均由本人独立完成。个人 GitHub 仓库的 `Week5/` 保存源码、运行说明、必要配置、结果和日志。原始录包保留在组内共享位置，仓库写明文件名、使用时段与本地放置方法。
2. 提交 `team_姓名_week5_draft.md` 和 `team_姓名_week5_final.md`。报告用相对路径引用图表，说明输入来自哪里、怎样复现、怎样核对。保留一处有理由的单变量复测，分目录保存前后结果。
3. 本人把完整作业包交组长，组长收齐后统一发到老师指定的邮箱。

## 五、参考资料

- **任务 1**　[地图原点、尺寸与分辨率](https://raw.githubusercontent.com/ros/common_msgs/noetic-devel/nav_msgs/msg/MapMetaData.msg) · [向下取整](https://docs.python.org/3/library/math.html#math.floor)
- **任务 2**　[Costmap2D 射线遍历](https://raw.githubusercontent.com/ros-planning/navigation/noetic-devel/costmap_2d/include/costmap_2d/costmap_2d.h) · [未知格与存储顺序](https://raw.githubusercontent.com/ros/common_msgs/noetic-devel/nav_msgs/msg/OccupancyGrid.msg) · [Cartographer 局部建图](https://google-cartographer-ros.readthedocs.io/en/latest/algo_walkthrough.html#local-slam)
- **任务 3**　[概率栅格与匹配](https://google-cartographer-ros.readthedocs.io/en/latest/algo_walkthrough.html#local-slam) · [存储数组](https://numpy.org/doc/stable/reference/generated/numpy.savez.html) · [读回与关闭归档](https://numpy.org/doc/stable/reference/generated/numpy.load.html) · [下周扫描字段](https://raw.githubusercontent.com/ros/common_msgs/noetic-devel/sensor_msgs/msg/LaserScan.msg)
