# 抖音自动化养号

基于 Python + uiautomator2 的抖音养号自动化工程，模拟真人行为逻辑，实现自动刷视频、随机点赞、随机评论、弹窗处理、应用异常恢复等核心功能。

## 功能特性

- **设备兼容**：支持 USB 直连和 WiFi 无线连接
- **智能弹窗处理**：自动关闭启动弹窗、开屏广告、插播广告
- **真人行为模拟**：随机滑动、随机点赞/评论概率、随机延时
- **异常恢复**：应用闪退/切后台自动重启并恢复流程
- **可配置**：所有参数集中在 `config/config.yaml`，无需改代码

## 环境搭建

### 1. Python 环境

- Python 3.8 或更高版本
- 建议使用虚拟环境：

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 手机配置

1. 开启 **开发者选项**（设置 → 关于手机 → 连续点击版本号）
2. 开启 **USB 调试**
3. 使用 USB 连接电脑，首次连接时在手机上允许「USB 调试」授权

### 4. 初始化 uiautomator2

```bash
python -m uiautomator2 init
```

该命令会在手机上安装 ATX-Agent，用于 UI 自动化。若已连接设备，会自动完成安装。

### 5. WiFi 连接（可选）

1. 先用 USB 连接手机
2. 执行：`adb tcpip 5555`
3. 断开 USB，确保手机与电脑在同一 WiFi
4. 在手机「设置 → WLAN」中查看手机 IP
5. 执行：`adb connect <手机IP>:5555`
6. 在 `config/config.yaml` 中设置 `device.connection_mode: wifi` 和 `device.device_ip`

## 工程配置

所有可配置项在 `config/config.yaml` 中：

| 配置项 | 说明 | 示例 |
|--------|------|------|
| `device.connection_mode` | 连接方式 | `usb` / `wifi` |
| `device.device_ip` | WiFi 时的设备 IP | `192.168.1.100` |
| `video.base_swipe_interval` | 基础滑动间隔（秒） | `5` |
| `video.swipe_interval_range` | 滑动间隔波动范围 | `2` |
| `video.run_mode` | 运行模式 | `time` / `count` |
| `video.run_value` | 时长（分钟）或次数 | `30` |
| `interaction.like_probability` | 点赞概率 | `0.3` |
| `interaction.comment_probability` | 评论概率 | `0.1` |

## 运行方式

### 默认运行（使用配置文件）

```bash
python main.py
```

### 命令行指定运行时长

```bash
python main.py -t 30    # 运行 30 分钟
python main.py -t 60    # 运行 60 分钟
```

### 命令行指定刷视频次数

```bash
python main.py -c 100   # 刷 100 个视频
```

### 指定配置文件

```bash
python main.py -f /path/to/config.yaml
```

### 优雅退出

运行中按 `Ctrl+C` 可优雅退出，并打印运行统计信息。

## 目录结构

```
douyin-yanghao-u2/
├── config/
│   └── config.yaml      # 全局配置
├── corpus/
│   └── comment_corpus.txt  # 评论语料库（可自定义）
├── logs/                # 日志目录（自动生成）
├── screenshots/         # 异常截图（可选）
├── utils/
│   ├── device_utils.py  # 设备连接与操作
│   ├── app_utils.py     # 应用管理与弹窗处理
│   └── log_utils.py     # 日志配置
├── main.py              # 主入口
├── requirements.txt     # 依赖
└── README.md
```

## 自定义扩展

### 修改评论语料

编辑 `corpus/comment_corpus.txt`，每行一条评论，支持 `#` 开头的注释行。

### 调整养号参数

在 `config/config.yaml` 中修改：

- `interaction.like_probability`：点赞概率（建议 0.2–0.4）
- `interaction.comment_probability`：评论概率（建议 0.05–0.15）
- `video.base_swipe_interval`：观看时长（秒）
- `interaction.min_videos_between_likes`：点赞间隔视频数

### 扩展养号动作（如关注、收藏）

在 `main.py` 的 `run_yanghao` 主循环中，参考点赞/评论逻辑添加新动作，并在 `utils/app_utils.py` 中实现对应方法。

## 故障排查

### 1. `uiautomator2 未安装`

```text
[ERROR] uiautomator2 未安装，请执行: pip install uiautomator2
```

**解决**：`pip install uiautomator2`

### 2. ATX-Agent 未就绪

```text
[ERROR] ATX-Agent 或 UI自动化服务未就绪...
```

**解决**：

1. 确认手机已通过 USB 连接并开启 USB 调试
2. 执行 `python -m uiautomator2 init`
3. 若仍失败，尝试 `adb devices` 确认设备可见

### 3. 设备连接失败

**USB 模式**：

- 检查数据线是否支持数据传输
- 确认手机已授权 USB 调试
- 执行 `adb devices` 查看设备

**WiFi 模式**：

- 确认手机与电脑在同一 WiFi
- 先执行 `adb tcpip 5555` 再 `adb connect <IP>:5555`
- 检查防火墙是否拦截 5555 端口

### 4. 配置文件错误

```text
[ERROR] 配置加载失败: ...
```

**解决**：检查 `config/config.yaml` 是否存在、编码为 UTF-8、YAML 格式正确（缩进使用空格）。

### 5. 评论/点赞定位失败

抖音 UI 可能随版本更新变化。可尝试：

- 在 `utils/app_utils.py` 中调整 `COMMENT_BUTTON_SELECTORS`、`SEND_BUTTON_SELECTORS`
- 使用 `uiautomator2` 的 `weditor` 工具查看当前界面元素：`python -m weditor`

## 注意事项

1. **防风控**：本工程通过随机延时、随机概率模拟真人，请勿将点赞/评论概率调得过高
2. **合规使用**：仅供学习与个人养号，请遵守抖音用户协议及相关法律法规
3. **设备要求**：Android 手机，建议 Android 7.0+

## 许可证

MIT License
