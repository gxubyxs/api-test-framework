# -*- coding: utf-8 -*-
"""登录 + token 传递用例：先登录拿 token，再带 token 查资料（被测服务为 mock/mock_server.py）。"""


import pytest
import allure

from core.case_engine import load_case_file, run_yaml_case

CASES = load_case_file("login_cases.yaml")


def _build_params(cases):
    """按 tags 给每个用例打标： 默认 regression，tags 里有 smkos 的再加 smoke。"""
    params = []
    for case in cases:
        marks = [pytest.mark.regression]
        if "smoke" in case.get("tags", []):
            marks.append(pytest.mark.smoke)
        params.append(pytest.param(case, id=case["name"], marks=marks))
    return params

@pytest.mark.parametrize("case", _build_params(CASES))
def test_login_cases(client,case):
    """逐行执行 yaml 用例，断言失败时输出用例名方便定位。"""
    allure.dynamic.feature("登录鉴权")
    allure.dynamic.title(case["name"])
    try:
        run_yaml_case(client,case)
    except AssertionError as e:
        pytest.fail(f"用例[{case['name']}] 失败： {e}")