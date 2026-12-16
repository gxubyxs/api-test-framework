# AGENTS.md — AI 协作说明

> 这个文件给所有 AI 工具（Codex / Claude / Cursor / Copilot / Trae 等）读。
>
> 分工：`README.md` 讲**这个项目是什么**；本文件讲**改代码时必须遵守什么**。
> 两份冲突时，以本文件为准。新增约定请直接改这里，不要只写在对话里。

---

## 1. 运行方式（只有一种正确姿势）

```bash
# 1) 先起 mock（注册/登录/profile 用例依赖它），保持运行
python mock/mock_server.py

# 2) 在仓库根目录跑
python -m pytest
```

硬规则：

- **必须在仓库根目录执行**，用 `python -m pytest` 而不是 `pytest`（后者可能不在 PATH）。
- **不要**为「让子目录能单独跑」去加 `sys.path` 补丁。框架依赖根目录作为包搜索起点，单独跑子目录必然导入失败，这是设计取舍，不是 bug。
- 默认套件排除外部依赖（`pytest.ini` 的 `-m "not external"`）。要跑真实第三方接口用 `python -m pytest -m external`。
- 只跑缺陷复现用例并看原因：`python -m pytest -m external testcases/test_openmeteo_defects.py -rx`。

## 2. 分层职责（改代码前先认清在哪一层）

| 目录 | 职责 | 不允许 |
|---|---|---|
| `config/` | 环境、超时、日志配置（`settings.yaml` + 加载器） | 不放业务逻辑 |
| `common/` | 通用工具：http_client、logger、assertions、db | **不 import `core/` 和 `testcases/`** |
| `core/` | 用例引擎 `case_engine.py`、LLM 扩展 `agent/` | 不 import `testcases/` |
| `data/cases/` | YAML 用例数据 | 不写 Python 逻辑 |
| `testcases/` | pytest 用例，只负责「加载 YAML + 调引擎」 | 不在用例文件里手写断言逻辑 |
| `mock/` | 自研被测服务（标准库 `http.server`，非 Flask） | 不依赖真实数据库 |
| `perf_locust/` | 压测脚本 | — |
| `sql/` | 建库建表 + 练习库 | 不放业务代码 |
| `docs/` | 需求文档、测试点、缺陷报告、知识最小集 | 不放个人规划 |
| `tools/` | 静态体检 `audit_cases.py` | — |

## 3. YAML 用例契约（最容易写错的地方）

一条用例的完整字段：

```yaml
- name: 用例名（必填，作为 pytest 的用例 id）
  tags: [regression]              # regression / smoke
  auth: {username: xxx, password: xxx, path: /api/login, var: token}   # 可选，自取凭据
  request:                        # 必填
    method: POST
    path: /api/register           # 或以 http(s):// 开头的绝对 URL（此时不吃 base_url）
    headers: {}
    params: {}                    # query 参数，requests 自动 URL 编码
    json: {}                      # JSON body
    data: {}                      # 表单 body
  expected:                       # 必填
    status_code: 200
    contains: "某段文本"
    json_path: data.token         # 点号路径，与 json_value 成对出现
    json_value: "abc"
    regex: "tk_\\d+_[0-9a-f]+"
    max_time: 1.5                 # 秒
    db_check: {sql: "SELECT ...", params: [], expect: {...}}
  extract:                        # 可选，把响应字段写进 CONTEXT 供后续用例使用
    token: data.token
```

**五条硬规则，违反会静默失败或误判：**

1. **缩进**：`name` / `request` / `expected` 三者 **2 格**平级；其下子字段 **4 格**；`json` 下的业务字段 **6 格**。
   缩进错位会让 `expected` 解析成空字典，`case_engine` 补空字典后**一条断言都不执行**——pytest 显示 PASSED，实际什么都没验（假通过）。
2. **`json_path` 和 `json_value` 是成对字段**，不是嵌套结构。只写 `json_path` 不断言任何值。
3. **`expected` 里的断言键必须在 `expected` 内部**，不要和 `expected` 平级。
4. **纯数字的字符串值要加双引号**，否则被解析成 int，传给需要字符串校验的逻辑会报 TypeError 或直接打崩服务。
5. **固定用户名的注册用例必须用 `${uniq}`**，否则第二次执行撞「用户名已存在」409。

改完 YAML 先跑静态体检，比跑测试快：

```bash
python tools/audit_cases.py            # ERROR 会让返回码为 1
python tools/audit_cases.py --strict   # WARN 也算失败，可用于门禁
```

**新增用例字段时，要同时改三处**：`tools/audit_cases.py` 的白名单、`core/case_engine.py` 的分派、本文件第 3 节。漏改一处就会让新字段静默失效。

## 4. 断言：只有 6 个，不要自己造

`common/assertions.py`：

```
assert_status_code(resp, expected)
assert_json_value(resp, json_path, expected)
assert_contains(resp, text)
assert_regex(resp, pattern)
assert_max_time(resp, max_seconds)
assert_db_record(sql, params=None, expect=None)
```

- 需要新断言类型 → 加到 `assertions.py` + 在 `case_engine.run_yaml_case` 里分派，**不要**在 `testcases/` 里写 `if` 判断。
- 断言失败必须 `raise AssertionError`，**不许**静默 `return False` 或只 `print`。
- 报错信息用 `!r` 格式化实际值和期望值，能看出首尾空格、`None` 与 `"None"` 的差异。
- `db_check` 只放行 `SELECT / SHOW / DESC / DESCRIBE / EXPLAIN` 前缀；`DROP / TRUNCATE / UPDATE / DELETE` 一律拒绝。这是防止未来 YAML 由 LLM 生成时的注入风险。

## 5. 不要做

| 禁止 | 原因 |
|---|---|
| 为通过而修改 `expected` | 假通过比失败更危险，会让测试结论失真 |
| 把 `external` 用例标成 `smoke` | 公网抖动会让冒烟不稳定，冒烟是测试入场券 |
| 硬编码 IP / 密码 / token | 提交前必须替换为环境变量或占位符 |
| 提交 `reports/` `logs/` `practice/` `zentao_pkg/` 及任何简历文件 | 二进制产物与个人隐私，`.gitignore` 已排除，别绕过 |
| 用 `assert False` 表示「已知缺陷」 | 应用 `xfail` + 断言**正确行为**，上游修好后自动变 XPASS 提醒关单 |
| 引入 `pytest-xdist` | `CONTEXT` 是模块级全局字典，多进程会互相覆盖。要做并行必须先把它改成 fixture 依赖注入 |
| 重写 git 提交历史 | 现有提交是工作证据，不做表演性操作 |
| 主动执行 `git push` | 除非明确要求 |
| 在代码注释里写中文全角 `＃` | 会被 Python 当代码内容，直接语法错误 |

## 6. 已知会静默失败的坑

```
YAML 缩进错位          → expected 变空字典 → 断言全跳过 → 假通过（最危险）
变量未就绪             → _check_unresolved 抛错；依赖 extract 的用例单独跑必失败，改用 case 级 auth
用了不存在的断言键      → 同上，静默跳过；跑 tools/audit_cases.py 可提前发现
resp.elapsed           → 是 timedelta，比较前要 .total_seconds()
读取 YAML              → 必须 encoding="utf-8" + yaml.safe_load（禁用 yaml.load）
mock 未启动            → [WinError 10061] connection refused（不是代码问题）
外部接口超时           → 公网抖动属正常，重跑即过；只有连接错误会重试，读超时不重试
```

`HttpClient` 的重试只覆盖 `ConnectionError` / `ConnectTimeout`：读超时时请求可能已被服务端处理，POST 重发会造成重复写入。改重试逻辑时不要放宽这个边界。

## 7. 提交约定

- 提交信息前缀：`feat:` / `fix:` / `docs:` / `chore:` / `test:`，一句话说清改了什么、为什么。
- 提交前跑 `git status`，确认没有混入报告、日志、个人文件。
- 一次提交只做一件事；文档修改和代码修改分开提交。

## 8. 完成标准（什么叫「做完了」）

1. `python -m pytest` 全绿（不含 `external`）；
2. 改动过 YAML 的话，`python tools/audit_cases.py` 无 ERROR；
3. 没有新增硬编码的 IP / 密码 / token；
4. 若改了对外行为，同步更新 `README.md` 对应章节。
