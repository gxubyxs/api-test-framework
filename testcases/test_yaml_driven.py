# -*- coding: utf-8 -*-
"""yaml 数据驱动用例示例：用例写在 data/cases/*.yaml，这里只负责加载执行。"""
import pytest
import allure

from core.case_engine import load_case_file, run_yaml_case

# 加载 yaml 文件里所有用例，生成 pytest 参数
CASES = load_case_file("httpbin_cases.yaml")


@pytest.mark.regression
@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_yaml_cases(client, case):
    """逐条执行 yaml 用例，断言失败时输出用例名方便定位。"""
    allure.dynamic.feature("HTTPBin 演示")
    allure.dynamic.title(case["name"])
    try:
        run_yaml_case(client, case)
    except AssertionError as e:
        pytest.fail(f"用例 [{case['name']}] 失败: {e}")
