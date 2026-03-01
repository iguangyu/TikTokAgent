# -*- coding: utf-8 -*-
"""
抖音应用管理与弹窗处理工具类
负责应用启动、前台检测、弹窗/广告关闭、点赞检测、评论流程等
"""

import os
import random
import time
from typing import List, Optional, Callable

# 弹窗关闭按钮文本列表，按优先级遍历检测
# 用户可在配置中扩展，此处为默认值
DEFAULT_POPUP_TEXTS = [
    "关闭",
    "跳过",
    "我知道了",
    "取消",
    "不感兴趣",
    "暂不开启",
    "跳过广告",
    "×",
    "X",
]

# 评论相关元素定位符（抖音UI可能随版本变化，此处为常见值）
# 扩展说明：若抖音更新导致定位失败，可在此添加新的resourceIdMatches或text
# resourceIdMatches 使用正则，如 ".*comment.*" 匹配包含comment的id
COMMENT_BUTTON_SELECTORS = [
    ("textContains", "评论"),
    ("resourceIdMatches", r".*comment.*"),
]
SEND_BUTTON_SELECTORS = [
    ("textContains", "发送"),
    ("text", "发送"),
    ("resourceIdMatches", r".*send.*"),
]


class AppUtils:
    """抖音应用管理与弹窗处理"""

    def __init__(
        self,
        device,
        package_name: str = "com.ss.android.ugc.aweme",
        element_timeout: float = 5.0,
        restart_wait_time: float = 3.0,
        popup_texts: Optional[List[str]] = None,
        log_callback: Optional[Callable] = None,
    ):
        """
        初始化应用工具

        Args:
            device: uiautomator2 Device实例
            package_name: 抖音包名
            element_timeout: 元素查找超时（秒）
            restart_wait_time: 重启后等待时间（秒）
            popup_texts: 弹窗关闭按钮文本列表，None则用默认
            log_callback: 日志回调函数 log_callback(msg, level)
        """
        self.device = device
        self.package_name = package_name
        self.element_timeout = element_timeout
        self.restart_wait_time = restart_wait_time
        self.popup_texts = popup_texts or DEFAULT_POPUP_TEXTS
        self.log = log_callback or (lambda msg, lvl="INFO": print(f"[{lvl}] {msg}"))

    def start_app(self) -> bool:
        """
        启动抖音应用

        Returns:
            是否启动成功
        """
        try:
            self.device.app_start(self.package_name)
            time.sleep(self.restart_wait_time)
            return True
        except Exception as e:
            self.log(f"启动抖音失败: {e}", "ERROR")
            return False

    def stop_app(self) -> bool:
        """停止抖音应用"""
        try:
            self.device.app_stop(self.package_name)
            return True
        except Exception:
            return False

    def is_foreground(self) -> bool:
        """
        检测抖音是否在前台运行

        Returns:
            True表示在前台
        """
        try:
            current = self.device.app_current()
            return current.get("package") == self.package_name
        except Exception:
            return False

    def ensure_foreground(self) -> bool:
        """
        确保抖音在前台，若不在则重启并恢复

        Returns:
            是否成功恢复前台
        """
        if self.is_foreground():
            return True
        self.log("检测到抖音不在前台，尝试重启恢复", "WARNING")
        self.stop_app()
        time.sleep(1)
        return self.start_app()

    def handle_popups(self, max_retries: int = 3) -> int:
        """
        遍历检测并关闭弹窗/广告
        采用「遍历检测+延时重试」逻辑，避免漏检

        Args:
            max_retries: 最大重试轮数

        Returns:
            关闭的弹窗数量
        """
        closed_count = 0
        for _ in range(max_retries):
            for text in self.popup_texts:
                try:
                    # 优先使用 textContains 提高匹配稳定性
                    elem = self.device(textContains=text)
                    if elem.exists(timeout=0.5):
                        elem.click()
                        closed_count += 1
                        self.log(f"已关闭弹窗: {text}", "INFO")
                        time.sleep(random.uniform(0.3, 0.6))
                        break  # 关闭一个后重新遍历
                except Exception:
                    pass
            time.sleep(0.2)
        return closed_count

    def is_liked(self) -> bool:
        """
        检测当前视频是否已点赞（红心是否已变红）
        通过查找"已点赞"或红色爱心相关状态判断

        Returns:
            True表示已点赞
        """
        try:
            # 抖音点赞后，爱心按钮可能变为"已点赞"或resourceId包含selected
            if self.device(textContains="已点赞").exists(timeout=0.5):
                return True
            if self.device(resourceIdMatches=r".*like.*", descriptionContains="已").exists(timeout=0.3):
                return True
            # 部分版本无文字，通过兄弟节点或父节点状态判断，此处简化
            return False
        except Exception:
            return False

    def do_comment(
        self,
        comment_text: str,
        corpus_path: Optional[str] = None,
    ) -> bool:
        """
        执行评论流程：点击评论按钮→输入→发送→返回

        Args:
            comment_text: 要发送的评论内容
            corpus_path: 语料库路径（未使用时可忽略）

        Returns:
            是否评论成功
        """
        try:
            # 1. 点击评论按钮
            comment_clicked = False
            for selector_type, selector_value in COMMENT_BUTTON_SELECTORS:
                try:
                    if selector_type == "textContains":
                        elem = self.device(textContains=selector_value)
                    elif selector_type == "text":
                        elem = self.device(text=selector_value)
                    else:
                        elem = self.device(**{selector_type: selector_value})
                    if elem.exists(timeout=self.element_timeout):
                        elem.click()
                        comment_clicked = True
                        time.sleep(random.uniform(0.5, 1.0))
                        break
                except Exception:
                    continue

            if not comment_clicked:
                self.log("未找到评论按钮，跳过评论", "WARNING")
                return False

            # 2. 激活输入框并输入
            time.sleep(0.5)
            # 输入框常见resourceId
            input_selectors = [
                ("className", "android.widget.EditText"),
                ("resourceIdMatches", r".*comment_input.*"),
                ("resourceIdMatches", r".*et_comment.*"),
            ]
            input_focused = False
            for selector_type, selector_value in input_selectors:
                try:
                    elem = self.device(**{selector_type: selector_value})
                    if elem.exists(timeout=2):
                        elem.click()
                        time.sleep(0.3)
                        elem.set_text(comment_text)
                        input_focused = True
                        break
                except Exception:
                    continue

            if not input_focused:
                # 尝试直接通过键盘输入（部分版本点击评论后自动聚焦）
                try:
                    self.device.send_keys(comment_text, clear=True)
                except Exception:
                    self.log("输入框激活失败，跳过评论", "WARNING")
                    return False

            time.sleep(random.uniform(0.3, 0.6))

            # 3. 点击发送按钮
            send_clicked = False
            for selector_type, selector_value in SEND_BUTTON_SELECTORS:
                try:
                    elem = self.device(**{selector_type: selector_value})
                    if elem.exists(timeout=2) and elem.info.get("clickable", True):
                        elem.click()
                        send_clicked = True
                        break
                except Exception:
                    continue

            if not send_clicked:
                self.log("未找到可点击的发送按钮，跳过评论", "WARNING")
                return False

            time.sleep(0.5)
            # 4. 返回视频页（按返回键）
            self.device.press("back")
            time.sleep(0.3)
            self.device.press("back")
            return True

        except Exception as e:
            self.log(f"评论过程异常: {e}，跳过评论", "ERROR")
            return False

    def load_comment_corpus(self, corpus_path: str) -> List[str]:
        """
        从文件加载评论语料库

        Args:
            corpus_path: 语料文件路径，每行一条评论

        Returns:
            评论文本列表
        """
        corpus = []
        if not os.path.exists(corpus_path):
            self.log(f"语料库文件不存在: {corpus_path}，使用默认语料", "WARNING")
            return [
                "挺有意思的",
                "学到了",
                "666",
                "这个不错",
                "哈哈笑死我了",
            ]
        try:
            with open(corpus_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        corpus.append(line)
        except Exception as e:
            self.log(f"加载语料库失败: {e}，使用默认语料", "WARNING")
            return ["666", "学到了", "挺有意思的"]
        return corpus if corpus else ["666", "学到了"]
