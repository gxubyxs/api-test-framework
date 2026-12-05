# -*- coding: utf-8 -*-
"""LLM Agent 扩展入口：对接 DeepSeek OpenAI 兼容 API（Harness 风格调用）。

使用前设置环境变量:
    DEEPSEEK_API_KEY=你的key
可选:
    DEEPSEEK_BASE_URL (默认 https://api.deepseek.com)

用途方向（预留，按需实现）:
    1. 用 LLM 生成/补全接口测试用例（输入接口文档，输出 yaml 用例）；
    2. 对接口响应做语义化评测（如摘要、分类、打分）；
    3. Agent 循环调用工具（如 HttpClient）完成自动化探索测试。
"""
import os


def get_client():
    """返回 DeepSeek 客户端（openai 兼容协议）。"""
    from openai import OpenAI

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("请先设置环境变量 DEEPSEEK_API_KEY")
    return OpenAI(
        api_key=api_key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )


def chat(prompt: str, model: str = "deepseek-chat") -> str:
    """最简对话调用：发一条 prompt，返回模型回复文本。"""
    client = get_client()
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content
