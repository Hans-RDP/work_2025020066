#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 Week3 报告用的图示（PNG，Pillow 绘制，离线可跑）。

产出（输出到 Week3/03_截图/）：
    ref_TF树.png              —— 任务 2 的坐标系树（带每段变换的数值）
    ref_RViz两种FixedFrame.png —— 任务 3 的两种参考系对比（示意，报告里请换成真实截图）
    ref_相机坐标系约定.png      —— REP 103 光学坐标系轴向
    ref_四轮车俯视图.png        —— 任务 4 的车模尺寸与插件参数对应关系

用法：
    python make_diagrams.py [输出目录]
依赖：Pillow（本机 DSH 自带 python 已安装）
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONT_CN = r"C:\Windows\Fonts\msyh.ttc"
FONT_CN_BD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_MONO = r"C:\Windows\Fonts\consola.ttf"

BG = (255, 255, 255)
INK = (30, 34, 40)
GRAY = (110, 118, 128)
BLUE = (31, 78, 121)
BLUE_L = (226, 237, 247)
ORANGE = (198, 93, 20)
ORANGE_L = (252, 235, 220)
GREEN = (26, 122, 74)
GREEN_L = (225, 243, 233)
RED = (176, 42, 42)
RED_L = (250, 230, 230)
PURPLE = (94, 63, 148)
PURPLE_L = (235, 229, 246)


def f(path, size):
    return ImageFont.truetype(path, size)


def text_size(d, s, font):
    box = d.textbbox((0, 0), s, font=font)
    return box[2] - box[0], box[3] - box[1]


def box(d, xy, fill, outline, width=2, radius=10):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def center_text(d, cx, cy, s, font, fill=INK):
    w, h = text_size(d, s, font)
    d.text((cx - w / 2, cy - h / 2 - 2), s, font=font, fill=fill)


def arrow(d, p1, p2, color=GRAY, width=2, head=9):
    d.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    for s in (+0.45, -0.45):
        d.line([p2, (p2[0] - head * math.cos(ang - s), p2[1] - head * math.sin(ang - s))],
               fill=color, width=width)


# --------------------------------------------------------------- 1) TF 树
def tf_tree(out):
    W, H = 1600, 1130
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    f_title = f(FONT_CN_BD, 34)
    f_node = f(FONT_MONO, 26)
    f_small = f(FONT_MONO, 17)
    f_lbl = f(FONT_CN, 20)
    f_lbl_s = f(FONT_CN, 18)
    f_note = f(FONT_CN, 19)

    d.text((50, 34), "Week3 任务 2：TF 坐标树（odom 为根）", font=f_title, fill=BLUE)
    d.line([(50, 84), (W - 50, 84)], fill=(220, 224, 230), width=2)

    def node(cx, cy, label, sub, fill, outline, w=210, h=76, fnt=None):
        box(d, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), fill, outline, 2)
        center_text(d, cx, cy - 12, label, fnt or f_node, INK)
        center_text(d, cx, cy + 16, sub, f_lbl_s, GRAY)

    # ---------- 主干（左列） ----------
    TRUNK = 360
    node(TRUNK, 170, "odom", "根坐标系 / 固定", BLUE_L, BLUE)
    node(TRUNK, 350, "base_footprint", "车体在地面的投影", ORANGE_L, ORANGE, w=250)
    node(TRUNK, 530, "base_link", "车体中心", GREEN_L, GREEN)

    # ---------- 传感器分支 ----------
    node(760, 530, "imu_link", "IMU", PURPLE_L, PURPLE, w=170, h=72)
    node(1080, 530, "camera_link", "相机本体", PURPLE_L, PURPLE, w=200, h=72)
    node(1080, 700, "camera_optical_frame", "光学坐标系", RED_L, RED, w=310, h=74)
    node(760, 700, "laser", "2D 雷达", PURPLE_L, PURPLE, w=170, h=72)

    # ---------- 车轮（底行，水平居中） ----------
    wheel_info = [("wheel_front_left", "前左"), ("wheel_front_right", "前右"),
                  ("wheel_rear_left", "后左"), ("wheel_rear_right", "后右")]
    wx0, gap, ww = 300, 260, 245
    for i, (nm, cn) in enumerate(wheel_info):
        node(wx0 + i * gap, 900, nm, cn + " / continuous", GRAY, GRAY, w=ww, h=74, fnt=f_small)

    # ---------- 主干箭头 ----------
    arrow(d, (TRUNK, 208), (TRUNK, 312), ORANGE, 3)
    d.text((TRUNK + 16, 222), "Gazebo 驱动插件广播", font=f_lbl, fill=ORANGE)
    d.text((TRUNK + 16, 248), "broadcastTF=true，50 Hz", font=f_lbl_s, fill=GRAY)

    arrow(d, (TRUNK, 388), (TRUNK, 492), GREEN, 3)
    d.text((TRUNK + 16, 400), "URDF fixed 关节", font=f_lbl, fill=GREEN)
    d.text((TRUNK + 16, 426), "xyz = 0 0 +0.05（轮半径）", font=f_lbl_s, fill=GRAY)

    # base_link -> imu_link
    arrow(d, (TRUNK + 105, 530), (760 - 85, 530), PURPLE, 2)
    d.text((TRUNK + 112, 496), "xyz=(-0.05,0,0.12)", font=f_lbl_s, fill=PURPLE)

    # imu_link -> camera_link
    arrow(d, (760 + 85, 530), (1080 - 100, 530), PURPLE, 2)
    d.text((884, 478), "xyz=(0.20,0,0.30)", font=f_lbl_s, fill=PURPLE)
    d.text((884, 560), "方向与车体一致", font=f_lbl_s, fill=GRAY)

    # base_link -> laser（先下后右的折线）
    d.line([(TRUNK + 18, 568), (TRUNK + 18, 700)], fill=PURPLE, width=2)
    arrow(d, (TRUNK + 18, 700), (760 - 85, 700), PURPLE, 2)
    d.text((TRUNK + 28, 612), "xyz=(0,0,0.25)", font=f_lbl_s, fill=PURPLE)

    # camera_link -> camera_optical_frame
    arrow(d, (1080, 566), (1080, 663), RED, 2)
    d.text((1096, 576), "yaw=-90°, roll=-90°", font=f_lbl_s, fill=RED)
    d.text((1096, 602), "q=(0.5,-0.5,0.5,-0.5)", font=f_lbl_s, fill=GRAY)

    # base_link -> 车轮（扇形细线）
    for i in range(4):
        cxw = wx0 + i * gap
        d.line([(TRUNK, 568), (cxw, 863)], fill=(202, 207, 214), width=1)
        d.text((cxw - 22, 836), "fixed", font=f_lbl_s, fill=(150, 155, 162))

    # ---------- 底部说明 ----------
    y0 = 968
    d.line([(50, y0 - 10), (W - 50, y0 - 10)], fill=(220, 224, 230), width=2)
    notes = [
        "读法：父坐标系 → 子坐标系。每一段箭头就是一条 TF，tf_echo 查的就是「子相对父」的位姿。",
        "动态 vs 静态：odom→base_footprint 随车移动（动态，驱动插件发）；其余全部固定（静态，URDF 或 static_transform_publisher 发）。",
        "每个子坐标系只有一个父坐标系：这是 TF 树能唯一求解任意两帧相对位姿的前提（view_frames 可验证）。",
        "任务 2 用 Turtle：odom→base_link 由 scripts/pose_to_tf.py 发布；任务 4 用 Gazebo：odom→base_footprint 由插件发布。",
    ]
    for i, t in enumerate(notes):
        d.text((50, y0 + 6 + i * 38), "· " + t, font=f_note, fill=INK)

    p = os.path.join(out, "ref_TF树.png")
    img.save(p)
    return p


# --------------------------------------------------------------- 2) RViz 两种 Fixed Frame
def rviz_compare(out):
    W, H = 1620, 920
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f_title = f(FONT_CN_BD, 30)
    f_h = f(FONT_CN_BD, 23)
    f_s = f(FONT_CN, 19)
    f_tiny = f(FONT_CN, 17)

    d.text((36, 26), "Week3 任务 3：两种 Fixed Frame 的对比（示意；报告中请替换为自己的 RViz 截图）",
           font=f_title, fill=BLUE)

    def panel(x0, title, subtitle, accent, cam_note, mode):
        box(d, (x0, 84, x0 + 760, 830), (250, 251, 252), (208, 213, 220), 2)
        d.rectangle((x0, 84, x0 + 760, 138), fill=accent)
        d.text((x0 + 20, 96), title, font=f_h, fill=(255, 255, 255))
        d.text((x0 + 20, 152), subtitle, font=f_s, fill=GRAY)

        # 网格
        gx, gy, gs, n = x0 + 60, 235, 62, 9
        for i in range(n + 1):
            d.line([(gx, gy + i * gs), (gx + n * gs, gy + i * gs)], fill=(227, 231, 237), width=1)
            d.line([(gx + i * gs, gy), (gx + i * gs, gy + n * gs)], fill=(227, 231, 237), width=1)

        cx, cy = gx + 4 * gs, gy + 4 * gs

        # 世界固定轴（odom 原点）
        if mode == "odom":
            arrow(d, (cx, cy), (cx + 78, cy), RED, 2, 9)
            arrow(d, (cx, cy), (cx, cy - 78), GREEN, 2, 9)
            d.text((cx + 84, cy - 14), "odom X", font=f_tiny, fill=RED)
            d.text((cx + 4, cy - 100), "odom Y", font=f_tiny, fill=GREEN)

        # 车体（位移表示车动过）
        bx, by = cx + 150, cy - 86
        d.rectangle((bx - 48, by - 30, bx + 48, by + 30), fill=(212, 229, 245), outline=BLUE, width=2)
        d.text((bx - 44, by + 12), "base_link", font=f_tiny, fill=BLUE)
        arrow(d, (bx, by), (bx + 66, by), GREEN, 2, 9)
        d.text((bx + 70, by - 11), "x", font=f_s, fill=GREEN)

        # 相机（固定在车体前上方）
        camx, camy = bx + 60, by - 28
        d.rectangle((camx - 13, camy - 13, camx + 13, camy + 13), fill=(245, 208, 208),
                    outline=RED, width=2)
        d.text((camx - 6, camy - 36), "camera_link", font=f_tiny, fill=RED)
        d.line([(bx, by), (camx, camy)], fill=(160, 165, 172), width=1)

        if mode == "odom":
            d.line([(cx, cy), (bx, by)], fill=(175, 180, 187), width=1)
            d.text((cx + 18, cy - 54), "随车变", font=f_tiny, fill=(160, 104, 26))
            d.text((cx + 18, cy - 32), "（TF 值随时间变）", font=f_tiny, fill=(160, 104, 26))
            # 固定的 odom 轴
            d.line([(cx - 70, cy), (cx - 70, cy)], fill=BG, width=1)
        else:
            # base_link 为基准：把 odom 轴画成相对车体「反向」的
            arrow(d, (bx, by), (bx - 110, by + 62), RED, 2, 9)
            arrow(d, (bx, by), (bx - 60, by - 92), GREEN, 2, 9)
            d.text((bx - 150, by + 70), "odom X", font=f_tiny, fill=RED)
            d.text((bx - 96, by - 104), "odom Y", font=f_tiny, fill=GREEN)
            d.text((bx - 210, by - 40), "世界反向转", font=f_tiny, fill=(160, 104, 26))

        # 面板内说明
        d.multiline_text((x0 + 26, 640), cam_note, font=f_s, fill=accent, spacing=6)
        d.multiline_text(
            (x0 + 26, 690),
            "相机相对车体的读数始终相同：\n"
            "    x = 0.20    y = 0.00    z = 0.30    yaw = 0\n"
            "因为这是「安装关系」，与参考系选择无关。",
            font=f_tiny, fill=INK, spacing=9)

    panel(26, "Fixed Frame = odom", "以起点/地面为基准：看到车在画面里移动",
          BLUE, "基准在「世界」：odom 轴固定不动，base_link 随时间移动。", "odom")
    panel(820, "Fixed Frame = base_link", "以车体为基准：看到世界在画面里反向移动",
          ORANGE, "基准在「车」：camera_link 与车刚性绑定不动，odom 轴反向转。", "base")

    d.text((36, 858),
           "结论：Fixed Frame 只是「从哪个坐标系观察这棵树」，TF 树本身与数值不变；换基准换的是视角，不是数据。",
           font=f_s, fill=GRAY)

    p = os.path.join(out, "ref_RViz两种FixedFrame.png")
    img.save(p)
    return p


# --------------------------------------------------------------- 3) 相机坐标系
def camera_frame(out):
    W, H = 1340, 740
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f_title = f(FONT_CN_BD, 31)
    f_n = f(FONT_MONO, 23)
    f_s = f(FONT_CN, 20)
    f_tiny = f(FONT_CN, 18)

    d.text((40, 28), "任务 2/3：camera_link 与 camera_optical_frame 的轴向（REP 103）",
           font=f_title, fill=BLUE)
    d.line([(40, 78), (W - 40, 78)], fill=(220, 224, 230), width=2)

    # 左：camera_link
    ox, oy = 330, 400
    d.ellipse((ox - 6, oy - 6, ox + 6, oy + 6), fill=INK)
    arrow(d, (ox, oy), (ox + 250, oy), RED, 3, 13)
    arrow(d, (ox, oy), (ox, oy - 220), GREEN, 3, 13)
    arrow(d, (ox, oy), (ox - 145, oy + 145), BLUE, 3, 13)
    d.text((ox + 258, oy - 15), "x 前", font=f_s, fill=RED)
    d.text((ox + 8, oy - 246), "z 上", font=f_s, fill=GREEN)
    d.text((ox - 250, oy + 150), "y 左", font=f_s, fill=BLUE)
    d.text((ox - 145, 130), "camera_link（与 base_link 同向）", font=f_s, fill=BLUE)
    d.text((ox - 235, 630),
           "任务书：沿 X 前移 0.20 m，沿 Z 上移 0.30 m，\n安装方向与车体一致（不变向）",
           font=f_tiny, fill=GRAY, spacing=9)

    # 右：camera_optical_frame
    ox2 = 960
    d.ellipse((ox2 - 6, oy - 6, ox2 + 6, oy + 6), fill=INK)
    arrow(d, (ox2, oy), (ox2 + 235, oy), RED, 3, 13)
    arrow(d, (ox2, oy), (ox2 - 62, oy + 205), GREEN, 3, 13)
    arrow(d, (ox2, oy), (ox2 + 92, oy + 58), BLUE, 3, 13)
    d.text((ox2 + 242, oy - 15), "z 前（光轴）", font=f_s, fill=RED)
    d.text((ox2 + 8, oy + 210), "y 下", font=f_s, fill=GREEN)
    d.text((ox2 + 96, oy + 46), "x 右", font=f_s, fill=BLUE)
    d.text((ox2 - 200, 130), "camera_optical_frame（REP 103 光学约定）", font=f_s, fill=RED)
    d.text((ox2 - 255, 630),
           "旋转：R = Rz(-90°) · Rx(-90°)  =>  yaw=-90°, pitch=0, roll=-90°\n"
           "四元数 (qx,qy,qz,qw) = (0.5, -0.5, 0.5, -0.5)",
           font=f_tiny, fill=GRAY, spacing=9)

    d.line([(650, 410), (760, 410)], fill=(182, 187, 194), width=2)
    d.text((654, 374), "同一安装位姿\n只换轴向约定", font=f_tiny, fill=(122, 127, 136), spacing=6)

    p = os.path.join(out, "ref_相机坐标系约定.png")
    img.save(p)
    return p


# --------------------------------------------------------------- 4) 车模俯视图
def robot_topview(out):
    W, H = 1480, 1058
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f_title = f(FONT_CN_BD, 31)
    f_n = f(FONT_MONO, 20)
    f_s = f(FONT_CN, 19)
    f_mono_s = ImageFont.truetype(FONT_MONO, 16)
    f_cn_s = ImageFont.truetype(FONT_CN, 16)

    d.text((40, 26), "任务 4：四轮车模型尺寸与插件参数映射（俯视，单位 m）", font=f_title, fill=BLUE)
    d.line([(40, 76), (W - 40, 76)], fill=(220, 224, 230), width=2)

    SC = 760                       # 1 m = 760 px
    cx, cy = 640, 450
    bl, bw = 0.40, 0.30
    x0, y0 = cx - bl * SC / 2, cy - bw * SC / 2
    x1, y1 = cx + bl * SC / 2, cy + bw * SC / 2

    box(d, (x0, y0, x1, y1), (226, 237, 247), BLUE, 3, 6)
    # base_link 标签放在车体下方，避免压住传感器标记
    tw, th = text_size(d, "base_link", f_n)
    d.rectangle((cx - tw / 2 - 4, y1 + 10, cx + tw / 2 + 4, y1 + th + 20), fill=BG)
    d.text((cx - tw / 2, y1 + 14), "base_link", font=f_n, fill=(120, 128, 140))

    arrow(d, (x1 + 12, cy), (x1 + 100, cy), GREEN, 3, 13)
    d.text((x1 + 24, cy - 40), "+x 车头", font=f_s, fill=GREEN)

    # 车轮：+y 朝上 => 左侧轮在上、右侧轮在下
    offx, offy = 0.13 * SC, 0.15 * SC

    # 轴距标注（车体左侧）
    xl = x0 - 40
    d.line([(xl, cy - offy), (xl, cy + offy)], fill=PURPLE, width=2)
    d.line([(xl - 8, cy - offy), (xl + 8, cy - offy)], fill=PURPLE, width=2)
    d.line([(xl - 8, cy + offy), (xl + 8, cy + offy)], fill=PURPLE, width=2)
    d.text((xl - 112, cy - 12), "轮距 0.30", font=f_cn_s, fill=PURPLE)
    wheels = [("front_left", cx + offx, cy - offy), ("rear_left", cx - offx, cy - offy),
              ("front_right", cx + offx, cy + offy), ("rear_right", cx - offx, cy + offy)]
    for nm, wx, wy in wheels:
        px, py = 0.05 * SC, 0.02 * SC
        d.rounded_rectangle((wx - px, wy - py, wx + px, wy + py), radius=4,
                            fill=(72, 76, 82), outline=(28, 28, 28), width=2)
        tw2, th2 = text_size(d, nm, f_cn_s)
        d.text((wx - tw2 / 2, wy - th2 / 2 - 1), nm, font=f_cn_s, fill=(255, 255, 255))

    # 车长标注（画在车体上方）
    dimy = y0 - 46
    d.line([(x0, dimy), (x1, dimy)], fill=ORANGE, width=2)
    d.line([(x0, dimy - 9), (x0, dimy + 9)], fill=ORANGE, width=2)
    d.line([(x1, dimy - 9), (x1, dimy + 9)], fill=ORANGE, width=2)
    tw, th = text_size(d, "车长 0.40", f_s)
    d.rectangle((cx - tw / 2 - 8, dimy - th - 10, cx + tw / 2 + 8, dimy - 3), fill=BG)
    d.text((cx - tw / 2, dimy - th - 8), "车长 0.40", font=f_s, fill=ORANGE)

    # 轮距标注（车体右侧）
    yl, yr = cy - offy, cy + offy
    lx = x1 + 240
    d.line([(lx, yl), (lx, yr)], fill=PURPLE, width=2)
    d.line([(lx - 9, yl), (lx + 9, yl)], fill=PURPLE, width=2)
    d.line([(lx - 9, yr), (lx + 9, yr)], fill=PURPLE, width=2)
    d.multiline_text((lx + 14, cy - 30), "轮距 0.30\nwheelSeparation", font=f_cn_s,
                     fill=PURPLE, spacing=5)

    # 传感器：灰色小圆点标在车体上的真实位置，右侧用图例说明（避免三个标签互相压字）
    sensors = [
        ("laser",            0.00, 0.00, PURPLE, "激光雷达  (0, 0, 0.25)"),
        ("imu_link",        -0.05, 0.00, GREEN,  "IMU       (-0.05, 0, 0.12)"),
        ("camera_link",      0.20, 0.00, RED,    "相机      (0.20, 0, 0.30)"),
    ]
    for nm, dx, dy, col, _ in sensors:
        px, py = cx + dx * SC, cy + dy * SC
        d.ellipse((px - 7, py - 7, px + 7, py + 7), fill=col, outline=(255, 255, 255), width=2)

    # 图例
    gx, gy = 960, 108
    d.rounded_rectangle((gx, gy, gx + 470, gy + 172), radius=8, fill=(250, 251, 252),
                        outline=(208, 213, 220), width=2)
    d.text((gx + 16, gy + 12), "传感器安装位置（相对 base_link，单位 m）", font=f_cn_s, fill=BLUE)
    for i, (_, _, _, col, desc) in enumerate(sensors):
        yy = gy + 50 + i * 34
        d.ellipse((gx + 22, yy + 6, gx + 34, yy + 18), fill=col)
        d.text((gx + 44, yy), desc, font=f_cn_s, fill=INK)
    # 参数表
    tx, ty = 60, 732
    d.text((tx, ty - 44), "驱动插件参数 ← URDF 尺寸（两者必须一致，否则打滑/跑偏）",
           font=f_s, fill=BLUE)
    rows = [
        ("wheelSeparation  0.30", "= 2 × wheel_offset_y(0.15)"),
        ("wheelDiameter    0.10", "= 2 × wheel_radius(0.05)"),
        ("leftFrontJoint   wheel_front_left_joint", "一个关节名，不是逗号列表"),
        ("rightFrontJoint  wheel_front_right_joint", "一个关节名，不是逗号列表"),
        ("leftRearJoint    wheel_rear_left_joint", "一个关节名，不是逗号列表"),
        ("rightRearJoint   wheel_rear_right_joint", "一个关节名，不是逗号列表"),
        ("torque           10.0", "每个轮的最大力矩 N·m"),
        ("broadcastTF      true", "发布 odom→base_footprint 的 TF"),
    ]
    for i, (a, b) in enumerate(rows):
        yy = ty + i * 36
        d.text((tx, yy), a, font=f_mono_s, fill=INK)
        d.text((tx + 470, yy), b, font=f_cn_s, fill=GRAY)

    p = os.path.join(out, "ref_四轮车俯视图.png")
    img.save(p)
    return p

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for fn in (tf_tree, rviz_compare, camera_frame, robot_topview):
        p = fn(out)
        print("OK -> %s (%.0f KB)" % (p, os.path.getsize(p) / 1024))


if __name__ == "__main__":
    main()
