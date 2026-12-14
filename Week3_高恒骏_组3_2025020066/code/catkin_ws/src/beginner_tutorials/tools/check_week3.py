#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week3 交付包静态自检（Windows 端 / 无 ROS 环境可跑）

它不替代 Ubuntu 上的真实运行，但能在打包前抓掉绝大多数「一运行就报错」的问题：
  1. XML/launch/world 是否良构；
  2. .xacro 去掉 xacro 标签后是否仍是良构 XML，且 ${} 表达式能算通；
  3. .srv 是否有且仅有一个 --- 分隔、字段类型是否合法；
  4. skid_steer / joint_state_publisher 插件的 <param> 名是否都在 Noetic 源码支持的清单里
     （防止把 diff_drive 的参数名误用到 skid_steer 上）；
  5. launch 里引用的文件、脚本是否存在，且 scripts/ 下每个 .py 都在 CMakeLists 里注册；
  6. Python 语法（py_compile）与 shebang。

用法：
    python check_week3.py
返回码 0 = 全部通过。
"""
import os
import re
import sys
import glob
import py_compile

HERE = os.path.dirname(os.path.abspath(__file__))          # .../beginner_tutorials/tools
PKG = os.path.dirname(HERE)                                 # .../beginner_tutorials

errors, warnings, oks = [], [], []


def _utf8_console():
    """Windows 控制台默认 GBK，中文会乱码；统一切到 UTF-8。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def ok(msg):
    oks.append(msg)


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


# ---------------------------------------------------------------- XML 良构
def check_xml(path):
    try:
        from lxml import etree
    except ImportError:
        # 无 lxml 时退化为 minidom
        from xml.dom import minidom
        try:
            minidom.parse(path)
            ok("XML 良构: %s" % os.path.relpath(path, HERE))
            return True
        except Exception as e:
            err("XML 不良构: %s -> %s" % (os.path.relpath(path, HERE), e))
            return False
    try:
        etree.parse(path)
        ok("XML 良构: %s" % os.path.relpath(path, HERE))
        return True
    except Exception as e:
        err("XML 不良构: %s -> %s" % (os.path.relpath(path, HERE), e))
        return False


# ---------------------------------------------------------------- xacro 展开
XACRO_EXPR = re.compile(r"\$\{([^}]*)\}")


def check_xacro(path):
    """把 .xacro 里 xacro: 标签/属性剥掉、把 ${简单算术} 算掉，再看是否良构。

    只支持本周用到的子集：数字、+-*/、括号、参数替换。遇到不支持的表达式就跳过该处并告警。
    """
    text = open(path, encoding="utf-8").read()

    # 1) 收集 <xacro:property name="x" value="y"/> （只收模型层，不含宏内）
    props = {}
    for m in re.finditer(r'<xacro:property\s+name="([^"]+)"\s+value="([^"]*)"\s*/>', text):
        props[m.group(1)] = m.group(2)
    # 数值化
    for k, v in list(props.items()):
        try:
            props[k] = float(eval(v, {"__builtins__": {}}, {}))  # noqa: S307 - 只在本文件受控输入上运行
        except Exception:
            pass

    # 2) 展开宏调用：<xacro:wheel_link .../> 需要把宏体复制一遍才像真的；
    #    这里采用简化策略——把宏调用整体删掉，再手工追加一次宏体展开结果（只针对 wheel_link）。
    #    为了保持 XML 良构，直接把 <xacro:xxx .../> 替换为空。
    text = re.sub(r"<xacro:macro\b[^>]*>.*?</xacro:macro>", "", text, flags=re.S)
    text = re.sub(r"<xacro:[a-zA-Z_]+\b[^>]*?/>", "", text)
    text = re.sub(r"</?xacro:[a-zA-Z_]+\b[^>]*>", "", text)
    text = text.replace('xmlns:xacro="http://www.ros.org/wiki/xacro"', "")

    # 3) 算 ${...}
    def sub(m):
        expr = m.group(1)
        for k, v in props.items():
            expr = re.sub(r"\b%s\b" % re.escape(k), repr(v), expr)
        try:
            val = eval(expr, {"__builtins__": {}}, {})  # noqa: S307
            return ("%.6f" % val).rstrip("0").rstrip(".")
        except Exception:
            warn("xacro 表达式无法静态求值（请人工确认）：%s" % m.group(0))
            return "0"

    text = XACRO_EXPR.sub(sub, text)

    try:
        from lxml import etree
        etree.fromstring(text.encode("utf-8"))
        ok("xacro 剥壳后良构: %s" % os.path.relpath(path, HERE))
    except Exception as e:
        err("xacro 剥壳后不良构: %s -> %s" % (os.path.relpath(path, HERE), e))


# ---------------------------------------------------------------- .srv
SRV_TYPES = {
    "bool", "int8", "uint8", "int16", "uint16", "int32", "uint32",
    "int64", "uint64", "float32", "float64", "string", "time", "duration",
}


def check_srv(path):
    raw = open(path, encoding="utf-8").read()
    body = [ln.split("#")[0].strip() for ln in raw.splitlines()]
    body = [ln for ln in body if ln]
    if body.count("---") != 1:
        err("%s: '---' 出现 %d 次，应恰好 1 次" % (path, body.count("---")))
        return
    req, resp = body[: body.index("---")], body[body.index("---") + 1:]
    if not req or not resp:
        err("%s: 请求或响应为空" % path)
        return
    for part, lines in (("请求", req), ("响应", resp)):
        for ln in lines:
            toks = ln.split()
            if len(toks) != 2:
                err("%s: %s 字段格式不对 -> %r" % (path, part, ln))
                continue
            if toks[0] not in SRV_TYPES:
                err("%s: 未知字段类型 %r" % (path, toks[0]))
    ok("srv 结构正确: %s（请求 %d 字段，响应 %d 字段）" % (os.path.basename(path), len(req), len(resp)))


# ---------------------------------------------------------------- 插件参数名
SKID_PARAMS = {
    "robotNamespace", "updateRate", "leftFrontJoint", "rightFrontJoint",
    "leftRearJoint", "rightRearJoint", "wheelSeparation", "wheelDiameter",
    "torque", "commandTopic", "odometryTopic", "odometryFrame",
    "robotBaseFrame", "broadcastTF", "covariance_x", "covariance_y", "covariance_yaw",
}
JSP_PARAMS = {"robotNamespace", "jointName", "updateRate"}
# 这些是 diff_drive 的参数，绝不能出现在 skid_steer 插件里
WRONG_FOR_SKID = {
    "left_joint", "right_joint", "wheelTorque", "publishOdomTF", "publishWheelTF",
    "publishWheelJointState", "legacyMode", "odometryRate", "publishTf",
    "odometrySource", "wheelAcceleration",
}


def check_plugin_params(path):
    text = open(path, encoding="utf-8").read()
    for plugin, allowed in (
        ("libgazebo_ros_skid_steer_drive.so", SKID_PARAMS),
        ("libgazebo_ros_joint_state_publisher.so", JSP_PARAMS),
    ):
        for m in re.finditer(
            r'filename="%s">(.*?)</plugin>' % re.escape(plugin), text, re.S
        ):
            block = m.group(1)
            for tag in re.findall(r"<([a-zA-Z_][\w]*)>", block):
                if tag in WRONG_FOR_SKID and plugin.endswith("skid_steer_drive.so"):
                    err("%s: skid_steer 插件里出现了 diff_drive 的参数 <%s>（该插件不认）" % (path, tag))
                elif tag not in allowed:
                    err("%s: %s 不支持的参数 <%s>" % (os.path.basename(path), plugin, tag))
            ok("%s 参数名全部合法: %s" % (os.path.basename(plugin), ", ".join(sorted(allowed)[:6]) + " ..."))


# ---------------------------------------------------------------- launch 引用
def check_launch_refs():
    for lf in glob.glob(os.path.join(PKG, "launch", "*.launch")):
        text = open(lf, encoding="utf-8").read()
        # $(find beginner_tutorials)/xxx/yyy
        for rel in re.findall(r"\$\(find beginner_tutorials\)/([^\"'<>\s]+)", text):
            target = os.path.join(PKG, rel)
            if os.path.exists(target):
                ok("launch 引用存在: %s -> %s" % (os.path.basename(lf), rel))
            else:
                err("launch 引用缺失: %s -> %s" % (os.path.basename(lf), rel))
        # 节点 type="xxx.py"
        for typ in re.findall(r'type="([^"]+\.py)"', text):
            target = os.path.join(PKG, "scripts", typ)
            if os.path.exists(target):
                ok("launch 节点脚本存在: %s -> %s" % (os.path.basename(lf), typ))
            else:
                err("launch 节点脚本缺失: %s -> %s" % (os.path.basename(lf), typ))


def check_scripts_registered():
    cmake = open(os.path.join(PKG, "CMakeLists.txt"), encoding="utf-8").read()
    for py in sorted(glob.glob(os.path.join(PKG, "scripts", "*.py"))):
        name = os.path.basename(py)
        if name in cmake:
            ok("CMakeLists 已注册脚本: %s" % name)
        else:
            err("CMakeLists 未注册脚本: %s（rosrun 会找不到）" % name)
        try:
            # 用内建 compile 而不是 py_compile.compile：后者会在 scripts/ 下留 __pycache__，
            # 污染要提交的目录
            compile(open(py, encoding="utf-8").read(), py, "exec")
            ok("Python 语法正确: %s" % name)
        except SyntaxError as e:
            err("Python 语法错误: %s -> 第 %s 行 %s" % (name, e.lineno, e.msg))
        first = open(py, encoding="utf-8").readline().strip()
        if first == "#!/usr/bin/env python3":
            ok("shebang 正确: %s" % name)
        else:
            err("shebang 不是 python3: %s (%r)" % (name, first))


def check_yaml(path):
    """.rviz 是 YAML（不是 XML），单独校验。优先用 pyyaml，没有就用同目录的极简解析器。"""
    text = open(path, encoding="utf-8").read()
    if "Visualization Manager:" not in text:
        err("rviz 配置缺少必需段: %s" % os.path.relpath(path, HERE))
        return
    try:
        sys.path.insert(0, HERE)
        import check_rviz_yaml            # 同目录的离线校验器
        probs = check_rviz_yaml.check(path)
        if probs:
            for p in probs:
                err("rviz: " + p)
        else:
            ok("rviz 结构正确: Fixed Frame=odom，含 Grid/TF/Odometry/RobotModel")
    except Exception as e:
        err("rviz 校验异常: %s -> %s" % (os.path.relpath(path, HERE), e))


def main():
    _utf8_console()
    print("=" * 72)
    print("Week3 交付包静态自检")
    print("=" * 72)

    for pattern in ("launch/*.launch", "urdf/*.xacro", "worlds/*.world",
                    "rviz/*.rviz", "package.xml"):
        for f in sorted(glob.glob(os.path.join(PKG, pattern))):
            if f.endswith(".xacro"):
                check_xml(f)      # xacro 本体：标签闭合 + 命名空间
                check_xacro(f)    # 剥壳后
            elif f.endswith(".rviz"):
                check_yaml(f)     # .rviz 是 YAML
            else:
                check_xml(f)

    for f in sorted(glob.glob(os.path.join(PKG, "srv", "*.srv"))):
        check_srv(f)

    for f in sorted(glob.glob(os.path.join(PKG, "urdf", "*.xacro"))):
        check_plugin_params(f)

    check_launch_refs()
    check_scripts_registered()

    print("\n通过 %d 项" % len(oks))
    if warnings:
        print("\n警告 %d 项：" % len(warnings))
        for w in warnings:
            print("  [WARN] " + w)
    if errors:
        print("\n错误 %d 项：" % len(errors))
        for e in errors:
            print("  [FAIL] " + e)
        print("\n结论：未通过")
        return 1
    print("结论：全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
