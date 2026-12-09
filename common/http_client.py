# -*- coding: utf-8 -*-
"""HTTP 请求封装：统一 base_url 拼接、超时、日志记录（敏感字段自动脱敏）。"""
import re
import time

import requests

from common.logger import get_logger
from config import settings

logger = get_logger()

# 日志里命中这些键名就把值打码（统一小写比较）
_SENSITIVE_KEYS = {
    "password", "passwd", "pwd", "token", "authorization",
    "access_token", "refresh_token", "secret", "api_key", "apikey",
    "cookie", "set-cookie", "private_key", "credential",
}

# 响应体里成对出现的敏感值，如 "token": "tk_1001_abc"
_SENSITIVE_RE = re.compile(
    r'("(?:' + "|".join(sorted(_SENSITIVE_KEYS)) + r')"\s*:\s*")([^"]*)(")',
    re.IGNORECASE,
)

# 单条日志最多记录的响应体长度，超长只留头部，避免 MB 级响应整串进内存
_MAX_LOG_BODY = 500

# 可重试的异常：只重试「连不上」，不重试「连上了但读超时」
# 读超时说明请求可能已经被服务端处理，POST 重发会造成重复写入，宁可直接失败。
_RETRYABLE = (requests.exceptions.ConnectionError, requests.exceptions.ConnectTimeout)


def _mask(obj):
    """递归把 dict / list 里的敏感字段值替换成 ***。"""
    if isinstance(obj, dict):
        return {
            k: ("***" if str(k).lower() in _SENSITIVE_KEYS else _mask(v))
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [_mask(v) for v in obj]
    return obj


def _mask_text(text: str) -> str:
    """脱敏响应体中的敏感字段，并截断过长内容。"""
    text = _SENSITIVE_RE.sub(r"\1***\3", text)
    if len(text) > _MAX_LOG_BODY:
        text = text[:_MAX_LOG_BODY] + "...(truncated, total %d chars)" % len(text)
    return text


class HttpClient:
    """基于 requests.Session 的简单封装。

    用法:
        client = HttpClient()
        resp = client.request("GET", "/get")
    """

    def __init__(self, retries=None, backoff=1.0):
        conf = settings.get_env_conf()
        self.base_url = conf["base_url"].rstrip("/")
        self.timeout = conf.get("timeout", 10)
        # retries: 连接失败时的重试次数。默认取配置里的 retries（缺省 0，不改变原有行为）；
        # 打外部公开接口时建议在用例里显式传入，避免一次网络抖动被误判成接口缺陷。
        self.retries = int(conf.get("retries", 0)) if retries is None else int(retries)
        self.backoff = backoff
        self.session = requests.Session()

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        """发送请求并记录日志（日志中的口令 / Token 已脱敏）。

        path 以 http(s):// 开头时直接使用，否则拼接 base_url；
        kwargs 直接透传给 requests（headers/json/params/data 等）。
        """
        if path.startswith(("http://", "https://")):
            url = path
        else:
            url = self.base_url + path
        kwargs.setdefault("timeout", self.timeout)

        logger.info(">>> %s %s 参数: %s", method.upper(), url, _mask(kwargs))
        attempt = 0
        while True:
            try:
                resp = self.session.request(method.upper(), url, **kwargs)
                logger.info("<<< 状态码 %s 响应: %s", resp.status_code, _mask_text(resp.text))
                return resp
            except _RETRYABLE as e:
                attempt += 1
                if attempt > self.retries:
                    logger.error(
                        "请求异常（已重试 %d 次）: %s %s -> %s", self.retries, method, url, e
                    )
                    raise
                logger.warning(
                    "连接失败，第 %d/%d 次重试: %s %s -> %s", attempt, self.retries, method, url, e
                )
                time.sleep(self.backoff * attempt)
            except requests.RequestException as e:
                logger.error("请求异常: %s %s -> %s", method, url, e)
                raise

    # 常用方法快捷入口
    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, **kwargs):
        return self.request("POST", path, **kwargs)

    def put(self, path, **kwargs):
        return self.request("PUT", path, **kwargs)

    def delete(self, path, **kwargs):
        return self.request("DELETE", path, **kwargs)

    def close(self):
        self.session.close()
