# -*- coding: utf-8 -*-
"""配置加载：读取 config/settings.yaml，支持环境切换。"""
import os

import yaml

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _load():
    with open(os.path.join(ROOT_DIR, "config", "settings.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)

_CFG = _load()

def get(key: str, default=None):
    """按点号路径取配置，如 get('env.dev.base_url')。"""
    node = _CFG
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node

def switch_env(env_name: str):
    """切换默认环境（如 dev -> test），返回对应环境配置。"""
    _CFG["default_env"] = env_name
    return get_env_conf()

def get_env_conf() -> dict:
    """当前环境的基础配置：base_url、timeout 等。"""
    env_name = _CFG.get("default_env", "dev")
    return _CFG["env"][env_name]
