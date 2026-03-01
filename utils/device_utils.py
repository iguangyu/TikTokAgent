# -*- coding: utf-8 -*-
"""
设备连接与基础操作工具类
支持USB和WiFi两种连接方式，提供设备信息获取、滑动、点击等基础操作
"""

import random
import time
from typing import Optional, Tuple

import uiautomator2 as u2

# 尝试导入，若未安装会在此处报错
try:
    from uiautomator2 import Device
except ImportError:
    Device = None


class DeviceUtils:
    """设备连接与操作工具类"""

    def __init__(
        self,
        connection_mode: str = "usb",
        device_ip: Optional[str] = None,
        element_timeout: float = 5.0,
    ):
        """
        初始化设备工具

        Args:
            connection_mode: 连接方式，usb 或 wifi
            device_ip: WiFi连接时的设备IP，usb模式可忽略
            element_timeout: 元素查找超时时间（秒）
        """
        self.connection_mode = connection_mode.lower()
        self.device_ip = device_ip
        self.element_timeout = element_timeout
        self._device: Optional[Device] = None

    def connect(self) -> Device:
        """
        连接设备

        Returns:
            已连接的Device实例

        Raises:
            ConnectionError: 连接失败时抛出
            ValueError: 配置错误时抛出
        """
        if self._device is not None:
            return self._device

        try:
            if self.connection_mode == "usb":
                # USB直连：不传参数或传空字符串，自动检测第一个设备
                self._device = u2.connect()
            elif self.connection_mode == "wifi":
                if not self.device_ip:
                    raise ValueError(
                        "WiFi连接模式需要配置 device_ip，请在 config.yaml 中设置 device.device_ip"
                    )
                # WiFi连接格式：IP:5555
                addr = self.device_ip if ":" in self.device_ip else f"{self.device_ip}:5555"
                self._device = u2.connect(addr)
            else:
                raise ValueError(
                    f"不支持的连接方式: {self.connection_mode}，请使用 usb 或 wifi"
                )

            # 验证连接：获取设备信息
            _ = self._device.info
            return self._device

        except Exception as e:
            error_msg = str(e)
            if "Connection" in error_msg or "connect" in error_msg.lower():
                raise ConnectionError(
                    f"设备连接失败: {error_msg}\n"
                    "排查方案:\n"
                    "1. USB模式: 确认手机已开启开发者选项和USB调试，数据线连接正常\n"
                    "2. WiFi模式: 先执行 adb tcpip 5555，再 adb connect <IP>:5555\n"
                    "3. 运行 python -m uiautomator2 init 初始化ATX-Agent"
                ) from e
            raise

    def get_device_info(self) -> dict:
        """
        获取设备基础信息

        Returns:
            包含型号、分辨率、Android版本等信息的字典
        """
        device = self.connect()
        info = device.info
        return {
            "model": info.get("productName", "Unknown"),
            "resolution": f"{info.get('displayWidth', 0)}x{info.get('displayHeight', 0)}",
            "android_version": info.get("version", "Unknown"),
            "serial": info.get("serial", "Unknown"),
        }

    def swipe_with_random(
        self,
        direction: str = "up",
        duration: Optional[Tuple[float, float]] = None,
        offset_range: int = 50,
    ) -> bool:
        """
        带随机偏移的滑动操作，模拟真人滑动

        Args:
            direction: 滑动方向，up 或 down
            duration: 滑动时长范围(最小, 最大)秒，None则使用默认
            offset_range: 坐标随机偏移像素

        Returns:
            是否执行成功
        """
        device = self.connect()
        info = device.info
        width = info.get("displayWidth", 1080)
        height = info.get("displayHeight", 1920)

        # 屏幕中央坐标，加随机偏移
        center_x = width // 2 + random.randint(-offset_range, offset_range)
        center_y = height // 2 + random.randint(-offset_range, offset_range)

        # 滑动距离（像素）
        swipe_distance = int(height * 0.4)
        duration_sec = (
            random.uniform(duration[0], duration[1])
            if duration
            else random.uniform(0.25, 0.35)
        )

        x1, y1 = center_x, center_y
        if direction == "up":
            x2, y2 = center_x, center_y - swipe_distance
        else:
            x2, y2 = center_x, center_y + swipe_distance

        try:
            device.swipe(x1, y1, x2, y2, duration=duration_sec)
            return True
        except Exception:
            return False

    def double_tap(self, x: Optional[int] = None, y: Optional[int] = None) -> bool:
        """
        双击屏幕（用于点赞）

        Args:
            x: 点击X坐标，None则随机
            y: 点击Y坐标，None则随机

        Returns:
            是否执行成功
        """
        device = self.connect()
        info = device.info
        width = info.get("displayWidth", 1080)
        height = info.get("displayHeight", 1920)

        # 视频区域大致在屏幕中央偏下，避免点到边缘
        if x is None:
            x = width // 2 + random.randint(-100, 100)
        if y is None:
            y = int(height * 0.5) + random.randint(-80, 80)

        try:
            device.double_click(x, y)
            return True
        except Exception:
            # 若double_click不可用，用两次click模拟
            try:
                device.click(x, y)
                time.sleep(0.05)
                device.click(x, y)
                return True
            except Exception:
                return False

    def random_delay(self, min_sec: float = 0.1, max_sec: float = 0.3) -> None:
        """
        随机小延时，模拟真人操作节奏

        Args:
            min_sec: 最小延时秒数
            max_sec: 最大延时秒数
        """
        time.sleep(random.uniform(min_sec, max_sec))

    def is_connected(self) -> bool:
        """检查设备是否仍处于连接状态"""
        try:
            if self._device:
                _ = self._device.info
                return True
        except Exception:
            pass
        return False
