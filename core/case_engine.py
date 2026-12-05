# -*- coding: utf-8 -*-
"""yaml 用例驱动：data/cases 下的 yaml 文件，转成pytest 参数化数据"""
import os

import uuid

import yaml


from config import settings

CASE_DIR = os.path.join(settings.ROOT_DIR,"data","cases")
CONTEXT = {}


def load_case_file(filename: str)-> list:
    """读取单个 yaml 用例文件，返回用例列表"""
    path = os.path.join(CASE_DIR,filename)
    with open(path,encoding="utf-8") as f:
        cases = yaml.safe_load(f)
    if not cases:
        return []
    for case in cases:
        # 补齐可选字段，避免下游 keyError
        case.setdefault("request",{})
        case.setdefault("expected",{})
    return cases

def _fill_dynamic(obj):
    """递归替换用例的${uniq} 和 ${变量名} (变量取自CONTEXT)。"""
    if isinstance(obj,dict):
        return {k: _fill_dynamic(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return [_fill_dynamic(v) for v in obj]
    if isinstance(obj,str):
        obj = obj.replace("${uniq}",uuid.uuid4().hex[:6])
        for key, val in CONTEXT.items():
            obj = obj.replace("${" + key + "}",str(val))
        return obj
    return obj
def run_yaml_case(client, case: dict):
    """执行单条 yaml 用例: 发请求 +按配置断言"""
    from common import assertions

    case = _fill_dynamic(case)
    req = case["request"]
    resp = client.request(req.get("method","GET"),req["path"],
                          headers=req.get("headers"),
                          params=req.get("params"),
                          json=req.get("json"),
                          data=req.get("data"))
    
    if "extract" in case:
        for k, v in case["extract"].items():
            node = resp.json()
            for part in v.split("."):
                node = node[part]
            CONTEXT[k] = node 



    exp = case["expected"]
    if "status_code" in exp:
        assertions.assert_status_code(resp, exp["status_code"])
    if "contains" in exp:
        assertions.assert_contains(resp,exp["contains"])
    if "json_path" in exp:
        assertions.assert_json_value(resp,exp["json_path"], exp.get("json_value"))
    if "regex" in exp:
        assertions.assert_regex(resp,exp["regex"])
    if "max_time" in exp:
        assertions.assert_max_time(resp, exp["max_time"])
    if "db_check" in exp:
        import pytest
        from common import db
        if not db.is_available():
            pytest.skip("数据库不可用，跳过落库校验（配置 DB_HOST/DB_USER/DB_PASSWORD 后重试）")
        assertions.assert_db_record(exp["db_check"])
    return resp