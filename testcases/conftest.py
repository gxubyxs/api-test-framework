# -*- coding: utf-8 -*-
"""pytest 全局夹具：提供 HttpClient 实例，并在会话开始前重置 mock 数据。"""
import pytest
import requests

from common.http_client import HttpClient

MOCK_RESET_URL = "http://127.0.0.1:8000/api/reset"


@pytest.fixture(scope="session", autouse=True)
def reset_mock_state():
    """会话开始前清空 mock 内存数据，避免固定用户名用例重复注册撞 409。"""
    try:
        requests.post(MOCK_RESET_URL, timeout=3)
    except requests.RequestException:
        # mock 未启动时不阻塞，依赖 mock 的用例会自行报错
        pass


@pytest.fixture(scope="session")
def client():
    """整个测试会话共用一个 HttpClient（复用连接池）。"""
    c = HttpClient()
    yield c
    c.close()
