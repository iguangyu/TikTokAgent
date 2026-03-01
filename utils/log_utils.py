# -*- coding: utf-8 -*-
"""
日志配置工具类
负责初始化日志系统，支持控制台输出和文件输出，包含INFO/ERROR/WARNING三个级别
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from typing import Optional


def setup_logger(
    name: str = "douyin_yanghao",
    log_level: str = "INFO",
    log_file_path: Optional[str] = None,
    max_file_size: int = 10,
    backup_count: int = 3,
) -> logging.Logger:
    """
    初始化并配置日志器

    Args:
        name: 日志器名称
        log_level: 日志级别，DEBUG/INFO/WARNING/ERROR
        log_file_path: 日志文件路径，None则不写入文件
        max_file_size: 单个日志文件最大大小（MB）
        backup_count: 保留的备份文件数量

    Returns:
        配置好的Logger实例
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # 避免重复添加handler
    if logger.handlers:
        return logger

    # 日志格式：时间戳 级别 消息
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台Handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件Handler（可选）
    if log_file_path:
        try:
            log_dir = os.path.dirname(log_file_path)
            if log_dir and not os.path.exists(log_dir):
                os.makedirs(log_dir, exist_ok=True)

            file_handler = RotatingFileHandler(
                log_file_path,
                maxBytes=max_file_size * 1024 * 1024,
                backupCount=backup_count,
                encoding="utf-8",
            )
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except (OSError, IOError) as e:
            logger.warning("无法创建日志文件 %s: %s，仅输出到控制台", log_file_path, e)

    return logger


def get_logger(name: str = "douyin_yanghao") -> logging.Logger:
    """
    获取已配置的日志器

    Args:
        name: 日志器名称

    Returns:
        Logger实例
    """
    return logging.getLogger(name)
