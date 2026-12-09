# -*- coding: utf-8 -*-
"""yaml 用例驱动：data/cases 下的 yaml 文件，转成 pytest 参数化数据。"""
import os
import re
import uuid

import yaml

from config import settings

CASE_DIR = os.path.join(settings.ROOT_DIR, "data", "cases")

# 跨用例共享的动态值（如 token）。并行执行时不安全，优先用 case 级 auth 自取凭据。
CONTEXT = {}

_UNRESOLVED_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def load_case_file(filename: str) -> list:
    """读取单个 yaml 用例文件，返回用例列表"""
    path = os.path.join(CASE_DIR, filename)
    with open(path, encoding="utf-8") as f:
        cases = yaml.safe_load(f)
    if not cases:
        return []
    for case in cases:
        # 补齐可选字段，避免下游 KeyError
        case.setdefault("request", {})
        case.setdefault("expected", {})
    return cases


def _fill_dynamic(obj, ctx=None):
    """递归替换用例的 ${uniq} 和 ${变量名}（变量取自 ctx，默认 CONTEXT）。"""
    ctx = CONTEXT if ctx is None else ctx
    if isinstance(obj, dict):
        return {k: _fill_dynamic(v, ctx) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_fill_dynamic(v, ctx) for v in obj]
    if isinstance(obj, str):
        obj = obj.replace("${uniq}", uuid.uuid4().hex[:6])
        for key, val in ctx.items():
            obj = obj.replace("${" + key + "}", str(val))
        return obj
    return obj


def _check_unresolved(obj, path=""):
    """替换后仍残留 ${var}，说明依赖变量没就绪。

    提前抛清晰错误，而不是把字面量 '${token}' 发给服务端换来一个莫名其妙的 401。
    """
    if isinstance(obj, dict):
        for k, v in obj.items():
            _check_unresolved(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _check_unresolved(v, f"{path}[{i}]")
    elif isinstance(obj, str):
        m = _UNRESOLVED_RE.search(obj)
        if m:
            raise AssertionError(
                f"变量 ${{{m.group(1)}}} 未就绪（位置: {path}）。"
                f"该用例依赖前置用例的 extract 结果；单独执行会失败，"
                f"可在用例里加 auth 让它自行登录取 token。"
            )


def _login_token(client, auth):
    """按 case.auth 配置先登录换 token，使用例摆脱对执行顺序的依赖。"""
    resp = client.request(
        "POST",
        auth.get("path", "/api/login"),
        json={"username": auth["username"], "password": auth["password"]},
    )
    if resp.status_code != 200:
        raise AssertionError(
            f"auth 登录失败: {resp.status_code} {resp.text[:200]}"
        )
    return resp.json()["data"][auth.get("var", "token")]


def run_yaml_case(client, case: dict):
    """执行单条 yaml 用例：发请求 + 按配置断言。"""
    from common import assertions

    ctx = dict(CONTEXT)
    if case.get("auth"):
        ctx[case["auth"].get("var", "token")] = _login_token(client, case["auth"])

    case = _fill_dynamic(case, ctx)
    req = case["request"]
    _check_unresolved(req)

    if "path" not in req:
        raise AssertionError(f"用例 [{case.get('name')}] 缺少 request.path")

    resp = client.request(req.get("method", "GET"), req["path"],
                          headers=req.get("headers"),
                          params=req.get("params"),
                          json=req.get("json"),
                          data=req.get("data"))

    exp = case["expected"]
    if "status_code" in exp:
        assertions.assert_status_code(resp, exp["status_code"])
    if "contains" in exp:
        assertions.assert_contains(resp, exp["contains"])
    if "json_path" in exp:
        assertions.assert_json_value(resp, exp["json_path"], exp.get("json_value"))
    if "regex" in exp:
        assertions.assert_regex(resp, exp["regex"])
    if "max_time" in exp:
        assertions.assert_max_time(resp, exp["max_time"])
    if "db_check" in exp:
        import pytest

        from common import db
        if not db.is_available():
            pytest.skip("数据库不可用，跳过落库校验（配置 DB_HOST/DB_USER/DB_PASSWORD 后重试）")
        assertions.assert_db_record(exp["db_check"])

    # extract 放在断言之后：断言先给出可读失败信息，而不是先抛 KeyError
    if "extract" in case:
        payload = resp.json()  # 整个响应只反序列化一次
        for k, v in case["extract"].items():
            node = payload
            for part in v.split("."):
                if not isinstance(node, dict) or part not in node:
                    raise AssertionError(f"extract 路径不存在: {v}, 响应: {resp.text[:200]}")
                node = node[part]
            CONTEXT[k] = node

    return resp
