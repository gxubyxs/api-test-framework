# -*- coding: utf-8 -*-
"""LLM 评测扩展示例（预留入口，未接入真实用例）。

思路：用 DeepSeek 对接口返回内容做语义评测，例如
"判断这个响应文案是否符合客服话术规范"，把 LLM 当判定器（LLM-as-Judge）。

实现时参考 deepseek_client.chat()，评测结果可直接写进 pytest 断言或报告。
"""
