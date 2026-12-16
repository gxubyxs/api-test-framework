# -*- coding: utf-8 -*-
"""Open-Meteo 外部接口回归：用例写在 data/cases/openmeteo_cases.yaml。

与 httpbin/mock 用例的区别：
1. 打的是真实第三方服务，存在网络抖动，所以单独建一个带重试的 client；
2. 全部标记 external，默认 pytest 不收集（见 pytest.ini），避免第三方故障把构建刷红。

运行：pytest -m external
"""
import pytest
import allure

from common.http_client import HttpClient
from core.case_engine import load_case_file, run_yaml_case

CASES = load_case_file("openmeteo_cases.yaml")

pytestmark = [pytest.mark.external, allure.feature("第三方接口 · 天气查询")]


@pytest.fixture(scope="module")
def online_client():
    """带 2 次连接重试的 client：网络抖动不该被记成接口缺陷。"""
    c = HttpClient(retries=2, backoff=1.0)
    yield c
    c.close()


@pytest.mark.regression
@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_openmeteo_cases(online_client, case):
    """逐条执行 yaml 用例，断言失败时输出用例名方便定位。"""
    allure.dynamic.title(case["name"])
    try:
        run_yaml_case(online_client, case)
    except AssertionError as e:
        pytest.fail(f"用例 [{case['name']}] 失败: {e}")
