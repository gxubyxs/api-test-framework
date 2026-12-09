# -*- coding: utf-8 -*-
"""日志工具：控制台 + 文件双输出，文件按天自动轮转。"""
import logging
import os
from datetime import datetime, timedelta
from logging.handlers import TimedRotatingFileHandler

from config import settings


class Logger:
    """全局单例 Logger，所有模块通过 get_logger() 拿到同一个实例。"""

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if getattr(self, "_inited", False):
            return
        log_conf = settings.get("log", {})
        level = getattr(logging, str(log_conf.get("level", "INFO")).upper(), logging.INFO)
        log_dir = os.path.join(settings.ROOT_DIR, log_conf.get("dir", "logs"))
        os.makedirs(log_dir, exist_ok=True)
        retention = int(log_conf.get("retention_days", 7))

        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
        )

        self._logger = logging.getLogger("api_test")
        self._logger.setLevel(level)
        # 不向 root 传播，否则 pytest / 第三方库再配一次 handler 就会出现重复行
        self._logger.propagate = False

        # 只有没挂过 handler 才装，避免模块 reload 后日志重复输出
        if not self._logger.handlers:
            fh = TimedRotatingFileHandler(
                os.path.join(log_dir, "app.log"),
                when="midnight",
                backupCount=retention,
                encoding="utf-8",
            )
            fh.setFormatter(formatter)
            ch = logging.StreamHandler()
            ch.setFormatter(formatter)
            self._logger.addHandler(fh)
            self._logger.addHandler(ch)

        self._inited = True

        # 清理历史遗留的「日期命名」日志（旧版本产物），新日志由 backupCount 自动回收
        self._clean_expired(log_dir, retention)

    def _clean_expired(self, log_dir, retention_days):
        """删除文件名是日期、且早于保留天数的 .log；非日期命名的文件一律不动。"""
        cutoff = datetime.now() - timedelta(days=retention_days)
        removed = 0
        for name in os.listdir(log_dir):
            if not name.endswith(".log"):
                continue
            try:
                day = datetime.strptime(name[: -len(".log")], "%Y-%m-%d")
            except ValueError:
                continue  # 不是日期命名（如 app.log），跳过
            if day < cutoff:
                try:
                    os.remove(os.path.join(log_dir, name))
                    removed += 1
                except OSError:
                    pass  # 被其他进程占用或没权限，跳过即可
        if removed:
            self._logger.info("清理过期日志 %d 个（保留 %d 天）", removed, retention_days)

    def get(self):
        return self._logger


def get_logger():
    return Logger().get()
