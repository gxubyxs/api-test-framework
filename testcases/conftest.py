# -*- coding: utf-8 -*-
"""pytest 全局夹具：提供 HttpClient 实例，并在会话开始前重置 mock 数据。"""
import os
import platform
import warnings

import pytest
import requests

from common.http_client import HttpClient
from config import settings

# 与 mock_server 共用同一套环境变量，改端口后重置不会静默失效
_MOCK_HOST = os.environ.get("MOCK_HOST", "127.0.0.1")
if _MOCK_HOST in ("0.0.0.0", "::"):      # 监听地址不能当访问地址用
    _MOCK_HOST = "127.0.0.1"
MOCK_BASE_URL = "http://%s:%s" % (_MOCK_HOST, os.environ.get("MOCK_PORT", "8000"))
MOCK_RESET_URL = MOCK_BASE_URL + "/api/reset"


@pytest.fixture(scope="session", autouse=True)
def reset_mock_state():
    """会话开始前清空 mock 内存数据，避免固定用户名用例重复注册撞 409。"""
    headers = {}
    reset_token = os.environ.get("MOCK_RESET_TOKEN")
    if reset_token:
        headers["X-Reset-Token"] = reset_token
    try:
        resp = requests.post(MOCK_RESET_URL, headers=headers, timeout=3)
        if resp.status_code != 200:
            warnings.warn(
                f"mock 重置返回 {resp.status_code}: {resp.text[:120]}", RuntimeWarning
            )
    except requests.RequestException as e:
        # 不再静默吞掉：mock 没起或端口不一致时给出明确提示
        warnings.warn(
            f"mock 重置失败（{MOCK_RESET_URL}）：{e}；依赖 mock 的用例会失败", RuntimeWarning
        )


@pytest.fixture(scope="session")
def client():
    """整个测试会话共用一个 HttpClient（复用连接池）。"""
    c = HttpClient()
    yield c
    c.close()


@pytest.fixture(scope="session", autouse=True)
def _close_db_conn():
    """会话结束后释放按线程复用的数据库连接。"""
    yield
    from common import db
    db.close_conn()


def pytest_sessionfinish(session, exitstatus):
    """把环境信息写进 allure-results，供 Allure 报告的 Environment 区块显示。

    必须在会话「结束」时写：pytest.ini 用了 --clean-alluredir，
    每次跑测试开始前都会清空该目录，提前写的文件会被删掉。
    """
    allure_dir = session.config.getoption("--alluredir", None)
    if not allure_dir:
        return

    env_name = settings.get("default_env", "dev")
    conf = settings.get_env_conf()
    lines = [
        f"Python={platform.python_version()}",
        f"Platform={platform.platform()}",
        f"pytest={pytest.__version__}",
        f"Env={env_name}",
        f"BaseURL={conf.get('base_url', '')}",
        f"MockURL={MOCK_BASE_URL}",
    ]
    os.makedirs(allure_dir, exist_ok=True)
    with open(os.path.join(allure_dir, "environment.properties"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
