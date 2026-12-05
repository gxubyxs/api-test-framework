# -*- coding: utf-8 -*-
"""LLM Agent 扩展包：预留 LLM 用例生成、响应评测、Agent 工具调用等扩展。

目前提供 deepseek_client 最简封装，后续可在此目录添加:
    - tool_registry.py  把 HttpClient 等注册为 Agent 工具
    - eval_runner.py    跑 LLM 评测任务（批量 prompt + 打分）
"""
