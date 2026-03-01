# -*- coding: utf-8 -*-
"""
抖音自动化养号 - 主入口
实现自动刷视频、随机点赞、随机评论、弹窗处理、异常恢复等核心养号功能
"""

import argparse
import os
import random
import signal
import sys
import time
from typing import Any, Dict, Optional

# 确保项目根目录在路径中
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import yaml

# 延迟导入，便于先加载配置和日志
try:
    import uiautomator2 as u2
except ImportError:
    u2 = None


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    加载YAML配置文件

    Args:
        config_path: 配置文件路径，None则使用默认

    Returns:
        配置字典

    Raises:
        FileNotFoundError: 配置文件不存在
        yaml.YAMLError: 配置解析错误
    """
    if config_path is None:
        config_path = os.path.join(PROJECT_ROOT, "config", "config.yaml")

    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not config:
        raise ValueError("配置文件为空或格式错误")

    return config


def check_uiautomator2_env() -> bool:
    """
    检测uiautomator2环境是否就绪
    包括：库是否安装、ATX-Agent是否在设备上

    Returns:
        True表示环境正常
    """
    if u2 is None:
        print("[ERROR] uiautomator2 未安装，请执行: pip install uiautomator2")
        return False

    try:
        # 尝试连接设备以触发ATX-Agent检测
        d = u2.connect()
        _ = d.info
        return True
    except Exception as e:
        err_str = str(e).lower()
        if "atx" in err_str or "agent" in err_str or "init" in err_str:
            print(
                "[ERROR] ATX-Agent 或 UI自动化服务未就绪，请执行初始化:\n"
                "  python -m uiautomator2 init\n"
                "若已连接设备，该命令会自动安装 ATX-Agent 到手机。"
            )
        else:
            print(f"[ERROR] 设备连接异常: {e}")
        return False


def run_yanghao(
    config: Dict[str, Any],
    run_minutes: Optional[int] = None,
    run_count: Optional[int] = None,
    verbose: bool = False,
) -> None:
    """
    执行养号主流程

    Args:
        config: 配置字典
        run_minutes: 命令行指定的运行时长（分钟），覆盖配置
        run_count: 命令行指定的刷视频次数，覆盖配置
        verbose: 是否详细模式，打印更多运行信息
    """
    from utils.device_utils import DeviceUtils
    from utils.app_utils import AppUtils
    from utils.log_utils import setup_logger, get_logger

    # 日志初始化
    log_cfg = config.get("logging", {})
    logger = setup_logger(
        log_level=log_cfg.get("level", "INFO"),
        log_file_path=os.path.join(PROJECT_ROOT, log_cfg.get("file_path", "logs/douyin_yanghao.log")),
        max_file_size=log_cfg.get("max_file_size", 10),
        backup_count=log_cfg.get("backup_count", 3),
    )

    def log(msg: str, level: str = "INFO") -> None:
        if level == "ERROR":
            logger.error(msg)
        elif level == "WARNING":
            logger.warning(msg)
        else:
            logger.info(msg)

    # 设备与应用配置
    dev_cfg = config.get("device", {})
    app_cfg = config.get("app", {})
    video_cfg = config.get("video", {})
    inter_cfg = config.get("interaction", {})
    anti_cfg = config.get("anti_detection", {})

    # 命令行参数覆盖
    run_mode = video_cfg.get("run_mode", "time")
    run_value = video_cfg.get("run_value", 30)
    if run_minutes is not None:
        run_mode = "time"
        run_value = run_minutes
    if run_count is not None:
        run_mode = "count"
        run_value = run_count

    # 设备连接
    device_utils = DeviceUtils(
        connection_mode=dev_cfg.get("connection_mode", "usb"),
        device_ip=dev_cfg.get("device_ip"),
        element_timeout=float(dev_cfg.get("element_timeout", 5)),
    )

    try:
        device = device_utils.connect()
    except (ConnectionError, ValueError) as e:
        log(str(e), "ERROR")
        return

    # 打印设备信息
    info = device_utils.get_device_info()
    log(f"设备: {info['model']} | 分辨率: {info['resolution']} | Android: {info['android_version']}")

    # 应用工具
    app_utils = AppUtils(
        device=device,
        package_name=app_cfg.get("package_name", "com.ss.android.ugc.aweme"),
        element_timeout=float(dev_cfg.get("element_timeout", 5)),
        restart_wait_time=float(app_cfg.get("restart_wait_time", 3)),
        log_callback=log,
    )

    # 加载评论语料
    corpus_path = os.path.join(PROJECT_ROOT, "corpus", "comment_corpus.txt")
    comment_corpus = app_utils.load_comment_corpus(corpus_path)
    log(f"已加载 {len(comment_corpus)} 条评论语料")

    # 启动抖音
    if not app_utils.start_app():
        log("启动抖音失败，退出", "ERROR")
        return

    time.sleep(float(app_cfg.get("launch_wait_time", 5)))
    closed = app_utils.handle_popups()
    if closed > 0:
        log(f"启动后关闭 {closed} 个弹窗")

    # 运行参数
    base_interval = float(video_cfg.get("base_swipe_interval", 5))
    interval_range = float(video_cfg.get("swipe_interval_range", 2))
    swipe_up_prob = float(video_cfg.get("swipe_up_probability", 0.95))
    swipe_down_prob = float(video_cfg.get("swipe_down_probability", 0.05))
    duration_min = float(video_cfg.get("swipe_duration_min", 0.25))
    duration_max = float(video_cfg.get("swipe_duration_max", 0.35))
    offset_range = int(video_cfg.get("swipe_offset_range", 50))

    like_prob = float(inter_cfg.get("like_probability", 0.3))
    comment_prob = float(inter_cfg.get("comment_probability", 0.1))
    min_videos_between_likes = int(inter_cfg.get("min_videos_between_likes", 2))
    min_videos_between_comments = int(inter_cfg.get("min_videos_between_comments", 5))

    delay_min = float(anti_cfg.get("random_delay_min", 0.1))
    delay_max = float(anti_cfg.get("random_delay_max", 0.3))

    # 启动信息横幅
    log("=" * 55)
    log("抖音养号已启动")
    log(f"  运行模式: {run_mode} | 目标: {run_value} {'分钟' if run_mode == 'time' else '个视频'}")
    log(f"  点赞概率: {like_prob*100:.0f}% | 评论概率: {comment_prob*100:.0f}%")
    log(f"  滑动间隔: {base_interval}±{interval_range}秒 | 向上滑: {swipe_up_prob*100:.0f}%")
    log("=" * 55)

    # 统计
    stats = {
        "video_count": 0,
        "like_count": 0,
        "comment_count": 0,
        "popup_count": 0,
        "start_time": time.time(),
        "last_like_video": -999,
        "last_comment_video": -999,
    }

    # 优雅退出
    def on_signal(sig, frame):
        log("收到退出信号，正在优雅退出...")
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    try:
        while True:
            # 运行条件检查
            if run_mode == "count" and stats["video_count"] >= run_value:
                log(f"已达到目标刷视频次数 {run_value}，结束运行")
                break
            if run_mode == "time":
                elapsed = (time.time() - stats["start_time"]) / 60
                if elapsed >= run_value:
                    log(f"已达到目标运行时长 {run_value} 分钟，结束运行")
                    break

            # 前台检测与恢复
            if not app_utils.is_foreground():
                log("抖音不在前台，尝试重启恢复", "WARNING")
                if not app_utils.ensure_foreground():
                    log("恢复失败，退出", "ERROR")
                    break
                time.sleep(2)
                app_utils.handle_popups()
                stats["popup_count"] += app_utils.handle_popups()

            # 弹窗处理
            closed = app_utils.handle_popups()
            stats["popup_count"] += closed
            if closed > 0 and verbose:
                log(f"  关闭弹窗 x{closed}")

            # 随机延时
            device_utils.random_delay(delay_min, delay_max)

            video_idx = stats["video_count"]
            elapsed_min = (time.time() - stats["start_time"]) / 60

            # 每轮开始打印当前状态（详细模式每轮打印，普通模式每3个视频打印）
            if verbose or (video_idx > 0 and video_idx % 3 == 0) or video_idx == 0:
                remain = ""
                if run_mode == "time":
                    remain = f" | 剩余约{max(0, run_value - elapsed_min):.1f}分钟"
                elif run_mode == "count":
                    remain = f" | 剩余{max(0, run_value - video_idx)}个视频"
                log(f">>> 当前视频 #{video_idx + 1} | 已运行{elapsed_min:.1f}分钟 | 赞{stats['like_count']} 评{stats['comment_count']}{remain}")

            # 随机点赞（未点赞且满足间隔）
            is_liked = app_utils.is_liked()
            like_interval_ok = (video_idx - stats["last_like_video"]) >= min_videos_between_likes
            like_roll = random.random()
            like_triggered = not is_liked and like_interval_ok and like_roll < like_prob

            if verbose and not like_triggered and video_idx % 3 == 0:
                if is_liked:
                    log(f"  跳过点赞: 已点赞")
                elif not like_interval_ok:
                    log(f"  跳过点赞: 间隔不足(需{min_videos_between_likes}个)")
                elif like_roll >= like_prob:
                    log(f"  跳过点赞: 概率未命中({like_roll:.2f}>={like_prob})")

            if like_triggered:
                if device_utils.double_tap():
                    stats["like_count"] += 1
                    stats["last_like_video"] = video_idx
                    log(f"[点赞] 视频 #{video_idx + 1} 点赞成功 ✓")
                else:
                    log("  点赞操作执行失败，跳过", "WARNING")
                device_utils.random_delay(delay_min, delay_max)

            # 随机评论（满足间隔）
            comment_interval_ok = (video_idx - stats["last_comment_video"]) >= min_videos_between_comments
            comment_roll = random.random()
            comment_triggered = comment_interval_ok and comment_roll < comment_prob

            if verbose and not comment_triggered and video_idx % 3 == 0:
                if not comment_interval_ok:
                    log(f"  跳过评论: 间隔不足(需{min_videos_between_comments}个)")
                elif comment_roll >= comment_prob:
                    log(f"  跳过评论: 概率未命中({comment_roll:.2f}>={comment_prob})")

            if comment_triggered:
                comment_text = random.choice(comment_corpus)
                if app_utils.do_comment(comment_text):
                    stats["comment_count"] += 1
                    stats["last_comment_video"] = video_idx
                    log(f"[评论] 视频 #{video_idx + 1} 评论: 「{comment_text}」 ✓")
                else:
                    log("  评论操作执行失败，跳过", "WARNING")
                device_utils.random_delay(delay_min, delay_max)

            # 滑动视频
            r = random.random()
            if r < swipe_up_prob:
                direction = "up"
            elif r < swipe_up_prob + swipe_down_prob:
                direction = "down"
            else:
                if verbose:
                    log("  本轮不滑动，仅等待(模拟停留)")
                time.sleep(base_interval + random.uniform(0, interval_range))
                continue

            swipe_ok = device_utils.swipe_with_random(
                direction=direction,
                duration=(duration_min, duration_max),
                offset_range=offset_range,
            )
            stats["video_count"] += 1
            if swipe_ok:
                log(f"[滑视频] 方向={direction} ↑ 序号=#{stats['video_count']} ✓")
            else:
                log(f"[滑视频] 方向={direction} 执行失败，重试中...", "WARNING")
                # 滑动失败时短暂等待后继续
                time.sleep(1)

            # 滑动间隔（随机波动，模拟真人观看时长）
            interval = base_interval + random.uniform(0, interval_range)
            if verbose:
                log(f"  等待 {interval:.1f} 秒后继续...")
            time.sleep(interval)

    except KeyboardInterrupt:
        log("用户中断，退出养号流程")

    # 打印统计
    elapsed_sec = time.time() - stats["start_time"]
    elapsed_str = f"{int(elapsed_sec // 60)}分{int(elapsed_sec % 60)}秒"
    log("=" * 50)
    log("运行统计:")
    log(f"  总运行时长: {elapsed_str}")
    log(f"  累计刷视频数: {stats['video_count']}")
    log(f"  累计点赞数: {stats['like_count']}")
    log(f"  累计评论数: {stats['comment_count']}")
    log(f"  弹窗处理数: {stats['popup_count']}")
    log("=" * 50)


def main() -> None:
    """主入口：解析命令行、加载配置、执行养号"""
    parser = argparse.ArgumentParser(
        description="抖音自动化养号 - 基于 uiautomator2",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py              # 使用 config.yaml 默认配置
  python main.py -t 30        # 运行 30 分钟
  python main.py -c 100       # 刷 100 个视频
  python main.py -t 60 -c 200 # -c 优先（若同时指定）
        """,
    )
    parser.add_argument(
        "-t", "--time",
        type=int,
        metavar="MINUTES",
        help="运行时长（分钟），覆盖配置文件中的 run_value",
    )
    parser.add_argument(
        "-c", "--count",
        type=int,
        metavar="COUNT",
        help="刷视频总次数，覆盖配置文件",
    )
    parser.add_argument(
        "-f", "--config",
        type=str,
        metavar="PATH",
        help="指定配置文件路径",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="详细模式，打印更多运行信息",
    )
    args = parser.parse_args()

    # 加载配置
    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError, yaml.YAMLError) as e:
        print(f"[ERROR] 配置加载失败: {e}")
        print("请检查 config/config.yaml 是否存在且格式正确")
        sys.exit(1)

    # 环境检测
    if not check_uiautomator2_env():
        sys.exit(1)

    # 执行养号
    run_yanghao(
        config,
        run_minutes=args.time,
        run_count=args.count,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()
