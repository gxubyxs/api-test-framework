# Open-Meteo 接口缺陷报告

| 项 | 内容 |
|---|---|
| 被测系统 | Open-Meteo Forecast API（`https://api.open-meteo.com/v1/forecast`） |
| 被测版本 | 线上公开服务，2026-12-09 抓取 |
| 测试工具 | 本项目接口自动化框架（pytest + requests + YAML 数据驱动） |
| 测试范围 | 正常流、参数校验、取值范围、HTTP 方法与路由、响应头契约 |
| 用例数 | 15 条功能回归（全通过）+ 14 条缺陷复现（均在 `xfail` 状态） |
| 环境 | Windows 11 / Python 3.14 / requests 2.34.2 |
| 结论 | 核心功能可用，错误处理与响应头契约存在 12 处不一致，其中 1 处输出错误数据 |

**为什么选这个接口：** 免费、无需鉴权、文档公开、参数校验完整。它足够稳定，所以任何不一致都能稳定复现——这正是缺陷报告需要的，而不是"某个接口偶尔抽风"。

---

## 一、缺陷清单

| 编号 | 标题 | 严重程度 | 类型 | 状态 |
|---|---|---|---|---|
| D-01 | HEAD 的 `Content-Length` 恒为 8，与响应实际长度无关 | **中** | 输出错误 | 待修复 |
| D-02 | POST 时 query 参数被静默丢弃，只回 415 且不提示参数应放 body | **中** | 契约不一致 | 待修复 |
| D-04 | 空字符串参数报成「元素数量不一致」，错误信息指向错误方向 | **中** | 错误信息误导 | 待修复 |
| D-05 | 未知参数被静默忽略；参数名大小写错误时报错指向别处 | **中（偏高）** | 可用性 | 待修复 |
| D-06 | 错误信息泄露内部类型签名，且不给出合法取值列表 | **中** | 信息泄露 + 可用性 | 待修复 |
| D-12 | 数值参数不去除首尾空格，一个空格即报类型错误 | **中** | 输入健壮性 | 待修复 |
| D-03 | PUT / DELETE / PATCH 返回 404 而非 405 | 低 | 语义错误 | 待修复 |
| D-07 | 错误响应体 JSON 字段顺序不稳定 | 低 | 契约不稳定 | 待修复 |
| D-08 | 404 响应缺少 `X-RateLimit-*` 头 | 低 | 响应头不一致 | 待修复 |
| D-09 | CORS 声明允许 POST，但 POST 按直觉调用必然失败 | 低 | 契约不一致 | 待修复 |
| D-10 | 缺少 `Cache-Control` / `ETag` / `Last-Modified` | 建议 | 设计改进 | 待讨论 |
| D-11 | 响应只回显吸附后的坐标，不告知请求值 | 建议 | 文档缺失 | 待讨论 |

> 严重程度的判定标准：**是否会让调用方拿到错误数据或排错方向走偏**为「中」；**只影响一致性与体验**为「低」；**行为可接受但设计有改进空间**为「建议」。

---

## 二、缺陷详情

### D-01 HEAD 的 Content-Length 恒为 8

**严重程度**：中　**类型**：输出错误

**复现**

```bash
curl -I "https://api.open-meteo.com/v1/forecast?latitude=52.52&longitude=13.41&current=temperature_2m"
curl    -s -o /dev/null -w "%{size_download}" "https://api.open-meteo.com/v1/forecast?latitude=52.52&longitude=13.41&current=temperature_2m"
```

**期望**：HEAD 的 `Content-Length` 与对应 GET 响应体长度一致（RFC 9110 §9.3.2 要求 HEAD 的头部与 GET 相同）。

**实际**

| 场景 | HEAD 的 Content-Length | 对应 GET 的实际字节数 |
|---|---|---|
| 200 正常 | `8` | `324` |
| 400 参数错误 | `8` | `100` |
| 404 路径不存在 | `8` | `43` |

三种场景恒为 `8`，与响应内容无关，且重复 3 次结果一致（稳定复现，非偶发）。

**影响**：用 HEAD 预判下载体量的客户端（断点续传、进度条、限流预估）会拿到完全错误的量级。若客户端按 `Content-Length: 8` 预分配缓冲区，随后的 GET 可能读不全。

---

### D-02 POST 时 query 参数被静默丢弃

**严重程度**：中　**类型**：契约不一致

**复现**：同一组参数，分别用三种方式提交。

| 请求 | 实际结果 |
|---|---|
| `POST ?latitude=52.52&longitude=13.41&current=...` | `415` `Can't decode data without a content type` |
| `POST` + 同值 JSON body（标量） | `400` `Expected Array<Any> at 'latitude': Expected to decode Array<Any> but found number instead.` |
| `POST` + 数组 JSON body | **`200` 正常返回** |

**期望**：接口若只支持 GET，POST 应返回 `405` 并带 `Allow: GET`；若支持 POST，文档应声明，且错误信息要说明"参数需放在 JSON body 中，且必须是数组"。

**实际**：POST **其实是可用的**，但：

1. 官方文档只写 GET，CORS 却声明了 POST；
2. query 参数被直接忽略，报错只说"没有 content type"，从不提示"参数要放进 body"；
3. 同一个 `latitude`，GET 收标量、POST 只收数组——类型要求随方法变化，无任何说明。

**影响**：调用方按 GET 的习惯发 POST，拿到 415 后会去检查 `Content-Type`，方向完全错。这是本次测试中**最容易被真实开发者踩到**的一条。

---

### D-03 不支持的 HTTP 方法返回 404 而非 405

**严重程度**：低　**类型**：语义错误

**复现**

```bash
curl -X PUT    ".../v1/forecast?latitude=52.52&longitude=13.41"   # 404
curl -X DELETE ".../v1/forecast?latitude=52.52&longitude=13.41"   # 404
curl -X PATCH  ".../v1/forecast?latitude=52.52&longitude=13.41"   # 404
```

**期望**：`405 Method Not Allowed` + `Allow: GET, HEAD, OPTIONS`。

**实际**：`404 Not Found`，且不带 `Allow` 头。

**影响**：404 会让人以为**路径写错了**，实际是方法不对。更不一致的是同一接口对"方法不支持"给出三种表现：POST 走到业务层（415/400）、PUT/DELETE/PATCH 走不到（404）、HEAD 正常返回（200 但 CL 错误，见 D-01）。

---

### D-04 空字符串参数报成「元素数量不一致」

**严重程度**：中　**类型**：错误信息误导

**复现**

```bash
curl ".../v1/forecast?latitude=&longitude=13.41&current=temperature_2m"
```

**期望**：`400`，错误说明 `latitude` 为空或非法。

**实际**：`400`

```json
{"reason":"Parameter 'latitude' and 'longitude' must have the same number of elements","error":true}
```

**影响**：用户明明传了 `latitude`，只是值为空，报错却让人去查"是不是少传了参数"。推测根因是空串被解析成 0 个元素的数组，于是走进"长度不一致"分支——**根因判断没错，但错误信息把结果当成了原因**。

---

### D-05 未知参数被静默忽略，拼写错误时报错指向别处

**严重程度**：中（偏高）　**类型**：可用性

**复现**

```bash
# 1. 完全不认识的参数 -> 200，被忽略
curl ".../v1/forecast?latitude=52.52&longitude=13.41&current=temperature_2m&foo_bar=1"

# 2. 参数名大小写错误 -> 报"元素数量不一致"
curl ".../v1/forecast?Latitude=52.52&longitude=13.41&current=temperature_2m"
```

**期望**：至少对无法识别的参数给出提示（`400 unknown parameter: foo_bar`），或在响应的 warnings 里提示被忽略的字段。

**实际**：`foo_bar` 被静默丢弃并返回 `200`；`Latitude`（首字母大写）同样被丢弃，然后返回 `Parameter 'latitude' and 'longitude' must have the same number of elements`。

**影响**：这是**排错成本最高的一条组合缺陷**。参数名拼错、大小写写错、复制时多了个空格，都不会得到"参数名不对"的提示，而是得到一句指向"数量不一致"的错误——用户会去数参数个数，越查越远。

---

### D-06 错误信息泄露内部类型签名

**严重程度**：中　**类型**：信息泄露 + 可用性

**复现**

```bash
curl ".../v1/forecast?latitude=52.52&longitude=13.41&current=not_a_var"
```

**实际**

```json
{"reason":"Invalid value: Cannot initialize SurfacePressureAndHeightVariable<VariableAndPreviousDay, VariableOrSpread<ForecastPressureVariable>, ForecastHeightVariable> from invalid String value not_a_var","error":true}
```

同类问题：

| 输入 | 返回的错误 |
|---|---|
| `latitude=abc` | `Cannot initialize Float from invalid String value abc` |
| `latitude=NaN` | `Latitude must be in range of -90 to 90°. Given: nan.` |
| `latitude=1e400` | `Latitude must be in range of -90 to 90°. Given: inf.` |

**影响**：两个方向。

- **可用性**：用户拿到一段泛型类型签名，不知道合法值有哪些，只能去翻文档逐个试。
- **安全**：把内部类型的嵌套结构（`VariableOrSpread<...>`）、解析器实现细节暴露给任意未鉴权的调用方，属于不必要的信息泄露。此外 `1e400` 被静默转成 `inf`，而不是报数值溢出。

---

### D-07 错误响应体 JSON 字段顺序不稳定

**严重程度**：低　**类型**：契约不稳定

**复现**：同一个错误请求连续发 5 次。

```
#1 {"error":true,"reason":"Parameter 'latitude' and 'longitude' must have the same number of elements"}
#2 {"reason":"Parameter 'latitude' and 'longitude' must have the same number of elements","error":true}
#3 {"reason":"...","error":true}
#4 {"error":true,"reason":"..."}
#5 {"error":true,"reason":"..."}
```

5 次里出现 **2 种字段顺序**，内容完全相同（`Content-Length` 都是 90）。根因是服务端用无序 map 序列化。

**影响**：对响应体做哈希、签名、去重比对的客户端，会把同一个错误判成两次不同事件；基于文本比对的自动化断言也会偶发失败。**功能无影响，但让"可重复"这件事失效了。**

> 顺带说明：本次测试的 YAML 用例因此统一**不校验字段顺序**，只校验字段存在与取值——这是设计用例时踩到这条缺陷后的调整。

---

### D-08 404 响应缺少限流头

**严重程度**：低　**类型**：响应头不一致

**复现**

| 状态码 | `X-RateLimit-Remaining` |
|---|---|
| 200 | `590.0` ✅ |
| 400 | `591.0` ✅ |
| 404 | **缺失** ❌ |

**影响**：客户端无法用统一逻辑维护配额状态，监控采集会因缺失字段断点。免费服务的配额对调用方是稀缺资源，这层信息不该随状态码消失。

---

### D-09 CORS 声明允许 POST，但 POST 按直觉调用必然失败

**严重程度**：低　**类型**：契约不一致

**复现**：预检响应中的 `access-control-allow-methods: GET, POST, OPTIONS`，而 `POST ?latitude=...` 返回 `415`。

**影响**：浏览器的预检会通过，真正的 POST 才失败，错误被推迟到业务调用处，排查成本比预检就失败更高。**要么让 POST 按直觉可用，要么不要在 CORS 里声明它。**

---

### D-10 缺少缓存头（建议）

**严重程度**：建议　**类型**：设计改进

`Cache-Control`、`ETag`、`Last-Modified`、`Vary` **全部缺失**。

天气数据是典型的"短时效可缓存"资源：分钟级内重复请求的响应几乎不变，但没有缓存语义，客户端和 CDN 都只能每次全量拉取。对一个以"低成本、免费"为卖点的服务来说，这部分流量是自己浪费掉的——加一个 `Cache-Control: max-age=60` 和 `ETag` 就能省下可观的重复请求。

---

### D-11 响应只回显吸附后的坐标（建议）

**严重程度**：建议　**类型**：文档缺失

**现象**：请求 `latitude=52.52, longitude=13.41`，响应返回 `latitude: 52.512604, longitude: 13.419517`。

这不是错误——服务端把请求点吸附到 DEM 网格上做插值，是合理设计。问题在于**响应里没有任何字段告知"你请求的值"与"实际使用的值"的差异**，也没有文档说明吸附半径。

**影响**：做位置误差分析、多源数据比对时，无法判断偏差来自请求精度、网格吸附还是模型本身。建议增加 `requested_latitude` / `requested_longitude` 回显字段，或增加 `grid_resolution_km` 说明。

---

### 附：D-12 数值参数不去除首尾空格

**严重程度**：中　**类型**：输入健壮性

```bash
curl ".../v1/forecast?latitude=52.52&longitude=13.41&current=temperature_2m&forecast_days=%203"
```

**实际**：`400` `Expected Int at 'forecast_days': Data found at 'forecast_days' was not Int`

**影响**：一个前导空格就让请求失败。从表格、表单、配置文件里复制粘贴带空格是常态，多数框架在类型转换前会先 trim。这条不影响正确性，但会稳定地制造"我这里明明是对的"类工单。

---

## 三、总体评价

需要说清楚的是：**这个接口的核心功能是可靠的。** 15 条功能回归用例一次通过，数据准确性、参数校验的覆盖面（越界、格式、语义、区间）都做得比多数免费 API 好。上面 12 条没有一条影响主流程可用性。

真正的问题是**错误路径上的设计**，而且它们有共同根源：

| 共同根源 | 对应缺陷 |
|---|---|
| 错误处理是"框架抛什么就返回什么"，没有面向调用方重新包装 | D-04、D-05、D-06、D-12 |
| 路由与方法分发没有统一出口 | D-01、D-02、D-03、D-09 |
| 响应头由不同中间件各管一段，没有统一收口 | D-08、D-10 |

换句话说：**这是一套"正常路径打磨得很好、异常路径没人统一管"的接口。** 这个判断比逐条列 12 个 bug 更有价值——因为它指向一个能一次修掉多条的重构方向（统一错误包装层 + 统一响应头中间件）。

---

## 四、复现方式

```bash
# 功能回归（15 条，应全通过）
pytest -m external testcases/test_openmeteo_cases.py

# 缺陷复现（14 条，全部 xfail：缺陷在则 xfailed，上游修好则 xpassed）
pytest -m external testcases/test_openmeteo_defects.py -rx
```

缺陷为什么不写成 `assert False` 而是"断言正确行为 + xfail"：

- 缺陷单写在 markdown 里会过期，**写成会跑的用例不会**；
- 上游修复后，用例变成 `XPASS`，测试报告里自动出现一条提醒，等于免费获得一个"该关单了"的通知；
- 主流水线保持绿，第三方服务的问题不会污染自己的构建结果。

---

## 五、后续可做的事

1. **提 issue 给上游**：D-01、D-04、D-05、D-06 都有明确复现步骤和期望结果，是质量很高的 issue 素材。开源项目对"带 curl 复现 + RFC 依据 + 期望行为"的报告接受度很高，这也是简历上比"做过测试"更硬的证据。
2. **补一类用例**：当前未覆盖并发限流（`429`）与 `Retry-After`，需要压到 600 次/分钟才能触发，适合用 Locust 配合做，而不是单条 pytest。
3. **把缺陷用例接入 CI 的独立任务**：用 `workflow_dispatch` 或每周定时跑，结果只做通知不做门禁——外部依赖不该拦住自己的合入。
