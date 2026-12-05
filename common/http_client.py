# -*- coding: utf-8 -*-
"""HTTP 请求封装：统一 base_url 拼接、超时、日志记录。"""
import requests

from common.logger import get_logger
from config import settings

logger = get_logger()


class HttpClient:
    """基于 requests.Session 的简单封装。

    用法:
        client = HttpClient()
        resp = client.request("GET", "/get")
    """

    def __init__(self):
        conf = settings.get_env_conf()
        self.base_url = conf["base_url"].rstrip("/")
        self.timeout = conf.get("timeout", 10)
        self.session = requests.Session()

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        """发送请求并记录日志。

        path 以 / 开头时自动拼接 base_url；
        kwargs 直接透传给 requests（headers/json/params/data 等）。
        """
        url = path if path.startswith("http") else self.base_url + path
        kwargs.setdefault("timeout", self.timeout)

        logger.info(">>> %s %s 参数: %s", method.upper(), url, kwargs)
        try:
            resp = self.session.request(method.upper(), url, **kwargs)
            logger.info("<<< 状态码 %s 响应: %.500s", resp.status_code, resp.text)
            return resp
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
