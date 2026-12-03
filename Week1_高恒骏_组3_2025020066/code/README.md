# code · Hello World（C++）

第 1 周任务的代码工程：验证 Ubuntu 下 C++ 编译环境与 VSCode 调试配置是否可用。

## 环境依赖

| 依赖 | 版本要求 | 安装方式 |
|---|---|---|
| Ubuntu | 20.04 LTS | 已装双系统 |
| g++ | ≥ 9.4 | `sudo apt install -y build-essential` |
| gdb | ≥ 9.2 | `sudo apt install -y gdb` |
| VSCode | 任意稳定版 | 官方 `.deb` 或 `snap install code --classic` |
| C/C++ 扩展 | Microsoft `ms-vscode.cpptools` | `code --install-extension ms-vscode.cpptools` |

## 编译运行

```bash
# 方式一：命令行
g++ hello.cpp -o hello
./hello
# 预期输出：Hello World

# 方式二：VSCode
code .
# 打开 hello.cpp，按 Ctrl+F5，选择 "g++ 生成和调试活动文件"
```

## 文件说明

| 文件 | 作用 |
|---|---|
| `hello.cpp` | 源码，输出 Hello World |
| `.vscode/tasks.json` | 编译任务：调用 `/usr/bin/g++ -g` 生成可执行文件 |
| `.vscode/launch.json` | 调试配置：用 gdb 启动，`preLaunchTask` 先编译 |

## 预期结果

```
$ g++ hello.cpp -o hello && ./hello
Hello World
```
