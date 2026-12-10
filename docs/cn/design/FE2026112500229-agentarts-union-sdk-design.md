# 1需求分析

## 1.1需求背景

> AgentArts SDK 当前在控制面自行实现了大量请求组装、签名与响应解析逻辑，新增一个管理面 OpenAPI 需要同步编写调用方法、参数映射与返回拆包，维护成本随接口数量线性增长。
> 
> 
> 
> 本特性要求 SDK 尽可能复用 unionSDK（huaweicloud-sdk 生成包）已经封装好的请求/响应类与 client 调用方法。
> 
> 目标是使"新增管理面 OpenAPI"退化为"升级依赖版本号"这一单一动作，同时保证存量对外接口与数据面能力完全兼容。
> 
> 
> 
> 需求来源为 Agent 平台会战 Agent 托管纵队的内部工程优化。
> 
> 需求价值在于降低控制面接口的长期维护成本、消除手写包装与上游契约之间的偏差，并让用户能够第一时间使用上游新发布的管理面能力。

| 场景分类 | 场景自检项 | 是否涉及（Y/N） | 备注说明 |
| --- | --- | --- | --- |
| 通用场景 | 是否涉及租户场景 | Y | SDK 为租户侧开发工具，本次改造涉及租户开发场景 |
| | 是否涉及平台管理面场景 | Y | 调用 AgentArts 管理面 OpenAPI |
| | 是否涉及跨云管理 | N | 仅访问华为云 AgentArts 管理面 |
| | 是否涉及跨Region管理 | N | 单 region 内 endpoint 解析 |
| | 是否涉及容灾（跨AZ/跨Region） | N | SDK 侧无状态，不承载容灾职责 |
| | 是否涉及白名单受限发布 | N | 无灰度发布要求 |
| | 是否涉及特性开关 | N | raw 通道为新增能力，无需开关 |
| | 是否涉及去100.64 | N | 不涉及内部地址改造 |
| | 是否涉及大流量大负载 | N | SDK 客户端侧，无服务端负载 |
| | 是否涉及依赖服务未上线或不同步上线 | Y | 依赖上游生成包版本先行发布 |
| | 是否涉及国密场景 | N | 沿用华为云 SDK 默认 TLS 与签名 |
| | 是否涉及密评4场景 | N | 不涉及密码应用改造 |
| | 是否涉及SM云 | N | 不涉及 |
| | 是否涉及G/R解耦场景 | N | 不涉及 |
| | 是否涉及Landingzone场景 | N | 不新增 IAM action |
| | 是否涉及新增使用租户身份调用其他服务接口 | N | 不涉及新增外部服务接口 |
| | 是否涉及Serverless场景 | N | 不涉及 |
| | 是否涉及硬件选型 | N | 纯软件 SDK |
| | 是否涉及商业模式 | N | 不新增 offering/license |
| | 是否涉及API开放 | N | 不新增对外 REST API，仅新增 SDK 调用入口 |
| | 是否涉及十统一对接 | N | 不涉及 |
| | 是否涉及非标场景 | N | 不涉及 |
| | 是否涉及伙伴云去"Huawei"标识 | N | 不涉及 |
| | 是否涉及AI | N | 不涉及模型能力 |
| | 是否涉及夏令时 | N | 不涉及时间语义 |
| 部署/升级场景 | 是否涉及新增微服务节点 | N | SDK 无服务端节点 |
| | 是否涉及数据同步/迁移 | N | 无数据存储 |
| | 是否涉及兼容低版本业务实例 | N | SDK 自身版本兼容 |
| | 是否涉及前后端版本配套 | N | 无前后端配套 |
| | 是否涉及依赖服务版本配套 | Y | 需与上游生成包版本配套 |
| | 是否涉及数据库表结构变化 | N | 无数据库 |
| | 是否涉及API接口兼容 | Y | 存量 façade 方法签名必须保持不变 |

## 1.2 需求场景分析

本特性面向两类使用者：

- SDK 使用方（应用开发者）：通过 `ControlPlaneClient` 直接调用上游生成的同步/异步 client，访问任意已发布的管理面 OpenAPI。
- SDK 维护方（框架开发者）：新增管理面 OpenAPI 时仅升级依赖版本，不再编写包装方法。

```mermaid
flowchart LR
  DEV["应用开发者"] -->|构造生成 Request| RAW["raw 通道<br/>ControlPlaneClient"]
  RAW -->|getSyncClient / sync_client| GEN["生成 client<br/>AgentArtsClient"]
  GEN -->|SDK-HMAC-SHA256| API["AgentArts 管理面 OpenAPI"]
  MAIN["SDK 维护方"] -->|仅升级版本号| DEP["huaweicloud-sdk 依赖"]
  DEP --> GEN
  LEGACY["存量调用方"] -->|签名不变| FACADE["façade 通道"]
  FACADE --> API
```

## 1.3友商方案分析

对标对象：**阿里云 AgentCore SDK（Python）**。

**产品定位**：面向高代码 Agent 的运行时 SDK，导入名 `agentcore`，顶层仅导出 `AgentCore` / `AsyncAgentCore` / `BaseModel` / `RequestContext` / `current_context`，以"统一入口 + 资源访问器"提供能力。

**能力提供方式**：

| 维度 | 阿里云 AgentCore SDK | 本特性 AgentArts SDK |
| --- | --- | --- |
| 控制面底座 | 复用生成 OpenAPI SDK `alibabacloud-agentcore20260804`（Darabonba） | 复用生成 `huaweicloud-sdk-agentarts` |
| 暴露形态 | 统一门面 + 资源访问器（`model`/`mcp`/`memory_store`/`knowledge_base`/`skills`） | raw 通道直出生成 client + 存量 façade |
| 资源解析 | 资源名 → descriptor（`resolve_model`/`resolve_mcp`） | 调用方直接传 ID/Request |
| 异步模型 | 异步优先 + 同步门面（AnyIO BlockingPortal） | 同步/异步双 client 分开暴露 |
| 数据面 | 自建 Gateway/MCP/Memory 客户端 + LiteLLM | 自研 BaseHTTPClient（V11签名/SSE/NDJSON/WS） |
| 框架适配 | LangChain/LangGraph/CrewAI/Google ADK/Pydantic AI/AgentScope（事件转换 + 托管模型 provider） | Java AgentScope 集成（`agentarts-sdk-integration-agentscope`）；Python LangGraph、Google ADK 集成；提供 basic/langchain/langgraph/google-adk/java-agentscope 模板；框架无关 |
| 容错 | 公网→VPC endpoint、OSS→internal 回退 | endpoint 环境变量覆盖 |

**1、"统一门面 + 资源访问器"是什么**：客户只创建一个入口对象 `AgentCore`，再通过方法按资源类型拿到对应客户端，而不是记住几十个 API 类。实际代码示例：

```python
from agentcore import AsyncAgentCore

async with AsyncAgentCore.auto() as core:          # 统一入口
    model = await core.model("my-conn", model="qwen-max")  # 资源访问器：模型
    resp = await model.invoke([{"role": "user", "content": "你好"}])

    mcp = await core.mcp("my-mcp")                 # 资源访问器：MCP
    tools = await mcp.tools()

    mem = core.memory_store("my-memory")           # 资源访问器：记忆库
    await mem.search_memories("历史偏好")
```

**2、"异步优先 + 同步门面"的优劣与建议**：

- 优势：底层 IO 全异步，天然适合高并发与流式；同步门面通过 AnyIO `BlockingPortal` 把异步调用桥接给同步代码，兼顾两类用户。
 - 劣势：同步门面内部维护 portal、条件变量与活跃调用计数，实现复杂；异步/同步两套语义易出现行为差异；调试与异常栈更绕。
 - 建议：**暂时不改**。本特性已分别暴露同步 `getSyncClient()` 与异步 `getAsyncClient()`，客户按需选择，已覆盖两种场景；统一异步优先门面属较大重构，留待后续评估。

**3、阿里云 SDK 的框架适配具体做了什么**：其 `integrations/` 目录为每个框架提供"事件转换 + 托管模型适配"两层适配：

- 把框架内部事件（LangChain/LangGraph 的 callback、CrewAI 的 event、Google ADK 的 event、Pydantic AI 的 event、AgentScope 的 message）转换为 AgentCore 统一 `AgentEvent`（`_langchain_events.py`、`_crewai_events.py`、`_adk_events.py`、`_pydantic_events.py`、`_agentscope_events.py`）。
 - 提供 `managed_framework_provider` / `_resolve_framework_model`，让框架把模型调用路由到 AgentCore 托管模型（`integrations/common.py`）。 本质是**生态接入适配层**，不是控制面能力，本特性不涉及。

**结论**：

1. 阿里云同样以**生成 OpenAPI SDK 作为控制面底座**，与本次"raw 通道复用生成 client"方向一致，验证了方案的行业通用性。
2. 阿里在 raw 之上多了一层**资源名解析**与**统一异步门面**，可作为后续的一种演进参考，但是改造成本和维护成本比较大，且比较依赖资源模型抽象。

## 1.4 对现有功能影响分析

| 现有能力 | 影响 | 说明 |
| --- | --- | --- |
| 控制面 façade 方法 | 无影响 | 签名、重载、返回类型、异常类型保持不变 |
| 数据面传输 | 无影响 | 独立一套调用栈和方法封装 |
| `BaseHTTPClient` / `http_client.py` | 无影响 | 继续提供给数据面用 |

## 1.5 架构影响分析

结论：本特性影响 SDK 的模块组成与依赖版本，不改变系统架构元素、部署形态与数据面拓扑。

- 架构元素：新增 Java 模块 `agentarts-sdk-controlplane` 与 Python 模块 `control_plane_client.py`，均为库内组件。
- 系统约束：控制面调用依赖上游生成包版本与 AgentArts 管理面 OpenAPI 可用性。
- 技术选型：复用 huaweicloud-sdk 生成包与 huaweicloud-sdk-core 基础设施，不引入新三方件。
- 可靠可用：SDK 无状态，可靠性由上游 SDK 重试与超时机制承载。
- 安全隐私：沿用 AK/SK 与 SDK-HMAC-SHA256 签名，不新增凭据类型。
- 运维计费：无服务端资源，不涉及计费。

### 1.5.1 对规格影响分析

| **自检项** | **是否涉及（Y/N）** | **影响说明** |
| --- | --- | --- |
| 是否涉及管理面资源（包括CPU、GPU、内存、存储、节点个数）规格变更？ | N | SDK不涉及资源 |
| 是否涉及业务面/数据面资源规格（包括CPU、GPU、内存、存储、节点个数）变更？ | N | SDK不涉及资源 |
| 是否涉及管理容量规格变更？ | N | SDK不涉及 |
| 是否涉及性能规格变更？ | Y | 控制面调用栈由自研 BaseHttpClient 切换为上游生成 client + huaweicloud-sdk-core，连接池/重试/签名不同，性能特征有变化；数据面未改动 |
| 是否涉及SLA指标变更？ | N | SDK不涉及 |

### 1.5.2 版本兼容影响分析

| **类别** | **自检项** | **是否涉及（Y/N）** | **影响说明** |
| --- | --- | --- | --- |
| 接口兼容 | 是否涉及交付部署的参数接口变更？ | N | 无部署参数 |
| | 是否涉及对外开放接口的API变更？ | N | 不新增 REST API |
| | 是否涉及管理面对console开放的接口的API变更？ | N | 不涉及 |
| | 是否涉及管理面接口的API变更？ | N | 不涉及 |
| 硬件兼容 | 是否涉及CPU架构(X86/ARM)或网卡兼容？ | N | 不涉及 |
| 规格兼容 | 是否涉及给客户提供的容量，规格变更？ | N | 不涉及 |
| 权限兼容 | 是否涉及客户访问权限的变更？ | N | 沿用既有 AK/SK 权限 |
| 场景兼容 | 是否涉及平台/租户场景兼容？ | Y | raw 通道与 façade 并存，需保证互不干扰 |

兼容性约束：存量公开方法签名、重载、返回类型、异常类型一字不改；raw 通道为新增而非替换；依赖升版需通过存量回归。

**兼容性分析结论**：

- **存量控制面 façade方法**：方法签名、重载、返回类型、异常类型保持不变，属源码与二进制兼容；存量调用点无需改动。
- **raw 通道**：新增而非替换，不改变现有调用路径；raw 随上游生成包版本演进，新增管理面 API 仅升版本即可用。
- **版本演进策略**：façade 最好冻结并设定下线计划；破坏性变更不在 façade 打补丁，统一走 raw + 新大版本；SDK 采用语义化版本（新增=minor，破坏=major）。

### 1.5.3 技术选型

| 选型项 | 结论 | 依据 |
| --- | --- | --- |
| 请求/响应模型与 client | 复用 huaweicloud-sdk 生成包 | 零手写、随上游演进 |
| HTTP 与签名 | 复用 huaweicloud-sdk-core | 统一 SDK-HMAC-SHA256 |
| 凭据链 | 复用既有 `CredentialProviders` / `create_credential` | 与存量行为一致 |

 

未引入新的开源或三方组件，不涉及模型与 MCP 工具选型。

### 1.5.4 其他架构影响分析

- CLI：`agentarts-toolkit-cli` 的控制面调用集中在 façade `RuntimeClient`，涉及 `RuntimeCommand`、`DeployOperation`、`DestroyOperation`、`InvokeOperation`、`RuntimeResolver`。**迁移范围仅限控制面**（runtime/端点/gateway/memory space 等）；`SWRServiceClient`（镜像构建推送）、`LocalRuntimeClient`（本地 dev）、`invokeAgentRaw`（数据面调用）不在 raw 覆盖范围，保持原实现。CLI 对外命令参数与 stdout 输出不变，**开发者无感知**；内部同样需改为直调上游huaweiCloud SDK并做输出黄金用例回归（T8）。

## 1.6 名词解析

| 名词 | 解释 |
| --- | --- |
| unionSDK | huaweicloud-sdk 系列生成包，按服务生成 client 与 model |
| raw 通道 | 直接暴露上游生成 client 的调用通道，不做命名与返回形态转换 |
| façade 通道 | SDK 自己实现的高层方法，保持历史命名、扁平参数与返回形态 |
| V11 | 华为云 API 签名算法版本（签名版本 11，使用 AK/SK 做 HMAC-SHA256 派生签名），数据面请求按其计算签名 |
| SSE | Server-Sent Events，服务端单向流式推送协议，用于流式返回模型输出 |
| NDJSON | Newline Delimited JSON，每行一个独立 JSON 对象的流式格式，便于逐条解析 |
| WS | WebSocket，全双工长连接协议，用于双向实时交互 |

# 2方案设计

## 2.1 约束
### 2.1.1 设计约束
- 依赖约束：控制面 raw 通道依赖 `huaweicloud-sdk-agentarts` 生成包与 `huaweicloud-sdk-core`。
- 版本约束：Java 使用单一变量 `huaweicloud-sdk.version`；Python 全族 huaweicloud 依赖统一版本下限。
- 形态约束：raw 通道固定上游类型，需保证跨上游版本的字段稳定性。
- 边界约束：数据面、`BaseHTTPClient`、存量 façade 方法不在本阶段改动范围。
- 网络约束：endpoint 默认由 region 推导，可通过 `AGENTARTS_CONTROL_ENDPOINT` 覆盖。
- 依赖一致性约束：root POM 与 BOM 的 `huaweicloud-sdk.version` 必须一致，且 BOM 必须登记 `huaweicloud-sdk-agentarts`。**BOM 是集中管理依赖版本的物料清单，使用方引入 BOM 后按其中版本解析依赖**；二者不一致会导致使用方拉到旧版本、缺失 controlplane 依赖，出现编译失败或 `NoClassDefFoundError`。**现状：已统一为 3.1.225，BOM 已补登记 `huaweicloud-sdk-agentarts`，与 root POM 的 5 个 huaweicloud artifact 完全一致（2026-12-09 核对）。**

### 2.1.2 租户功能约束/依赖
| 功能约束维度 | 目的 | 考虑维度 | 是否涉及 | 约束描述 |
| --- | --- | --- | --- | --- |
| 购买选型阶段须知 | 购买选型说明 | 规格支持情况 | N | SDK 无购买规格 |
| | | 命名限制 | N | 无资源命名规则 |
| | | 安全限制 | Y | 需具备管理面 OpenAPI 调用权限 |
| 运维和使用须知 | 使用维护信息 | 与传统方案差异 | Y | raw 通道直接返回上游生成包的类型（如 `ListCoreRuntimesResponse`），不做字段重命名或结构归一化；字段形态随上游生成包版本演进 |
| | | 告警与运维指标差异 | N | SDK 无告警 |
| | | 使用建议 | Y | **优先推荐 raw 通道**（直接构造生成 Request 调用生成 client）；façade 通道仅作为存量 API 的兼容层，计划在后续版本下线 |
| 数据迁移和业务上云 | 迁移方案 | 与原有系统对接约束 | N | 无数据迁移 |
| 兼容性 | 版本兼容说明 | 兼容性说明 | Y | 存量方法不变，raw 通道随上游演进 |
| 配额类限制 | 配额说明 | 资源配额说明 | N | SDK 无配额 |

## 2.2 整体方案设计
### 2.2.1 首选方案设计
**调用现状（AS IS）**：

- 控制面：由 SDK 自研 façade 方法（如 `createAgent` / `create_agent`）封装，方法名、扁平参数与 dict/POJO 返回均由 SDK 自行维护；每新增一个管理面 API，需在 façade 中新增包装与参数映射。
- 数据面：由自研 `BaseHTTPClient` / `http_client.py` 承载（V11 签名、SSE/NDJSON/WS、4 类 endpoint），本次不改动。
- 生成包：上游 `huaweicloud-sdk-agentarts` 已包含全部管理面方法，但此前未被 SDK 直接暴露。

**目标设计（TO BE）**：

- 控制面新增 raw 通道：直接暴露上游生成 client，新增 API 随依赖版本自动可用，零手写包装。
- façade 保留为存量兼容层，后续版本下线；文档明确 raw 为主推。
- 数据面保持自研栈不变。

**以"新增查询运行时列表 API"为例说明开发量差异**：

- **改造前（AS IS）**：需在 façade `RuntimeClient` 新增方法，并自定义请求/响应 DTO 与解析逻辑，约 3 处改动：
 1. 定义 `ListCoreRuntimesRequest`（字段手写映射）与 `CoreRunAgentRuntimeBasic` 响应 DTO；
 2. 在 `RuntimeClient` 新增 `getCoreRuntimes(...)`，内部拼 URL、调用 `getControlClient().post/get(...)`、`parseResult(...)`；
 3. 补充单测与文档。

```java
// AS IS：SDK 自行包装
public AgentListResponse getCoreRuntimes(int limit) {
    RequestResult result = getControlClient().get("/v1/core/runtimes?limit=" + limit).block();
    return parseResult(result, AgentListResponse.class, "list_core_runtimes");
}
```

- **改造后（TO BE）**：SDK 侧**零改动**，仅升级 `huaweicloud-sdk.version`，业务方直接用生成 Request 调用生成 client：

```java
ControlPlaneClient cp = new ControlPlaneClient("cn-southwest-2");
ListCoreRuntimesResponse resp = cp.getSyncClient()
        .listCoreRuntimes(new ListCoreRuntimesRequest().withLimit(10));
```

Python 同理：AS IS 需在 `RuntimeClient` 手写方法与 DTO；TO BE 直接 `cp.sync_client.list_core_runtimes(ListCoreRuntimesRequest(limit=10))`。

整体采用双通道架构：

- façade 通道：存量高层方法，保持命名、参数、返回与异常不变；作为兼容层，计划在后续版本下线。
- raw 通道：新增 `ControlPlaneClient`，直接持有并暴露上游生成的同步/异步 client。**raw 通道覆盖上游生成包的全部控制面 API（是 façade 存量方法的超集）**，因为生成包本身包含所有管理面 OpenAPI，存量 façade 的每个方法在生成 client 中都有对应方法。
- 数据面：完全保持自研栈，不参与本次改造。

> **为什么需要 `ControlPlaneClient` 这层**：上游生成 client 需要先装配 region、endpoint、凭据、SSL 与超时（Java 需 `ClientBuilder`，Python 需 `new_builder()`）。这层把"重复的装配代码"收敛为一次构造，向客户暴露已就绪的 sync/async client，避免每个使用者自行拼装出错；它不做任何 API 包装。

整体调用时序：

```mermaid
sequenceDiagram
  autonumber
  participant U as 用户代码
  participant CP as ControlPlaneClient
  participant G as AgentArtsClient（生成）
  participant CORE as huaweicloud-sdk-core
  participant API as 管理面 OpenAPI
  U->>CP: new ControlPlaneClient(region)
  CP->>CP: 解析 region / endpoint / 凭据
  CP->>G: ClientBuilder.build()
  U->>CP: getSyncClient() / sync_client
  CP-->>U: 返回生成 client
  U->>G: listCoreRuntimes(request)
  G->>CORE: SDK-HMAC-SHA256 签名
  CORE->>API: GET /v1/core/runtimes
  API-->>CORE: 200 JSON
  CORE-->>G: 反序列化为生成 Response
  G-->>U: ListCoreRuntimesResponse
```

### 2.2.2 备选方案设计
| 方案 | 描述 | 优点 | 缺点 |
| --- | --- | --- | --- |
| 仅复用 model + region | 传输保留自研 | 改动小 | 新增 API 仍需手写包装，未达成成本最小 |
| 全量替换控制面 client 并保持 façade | 内部全部改走生成 client | 彻底统一 | 需为每个 API 的调用方法和参数做映射、响应拆包 |
| 动态代理自动 façade | 运行时生成包装 | 免手写 | 仍需配置映射，无法免除响应归一化 |
| 双通道（首选） | 新增 raw 通道，façade 不动 | 新增 API 零手写、存量零回归 | 存在两套调用形态，需文档说明 |

### 2.2.3 方案决策
采用双通道方案。决策理由：

- 零手写的充分条件是接受生成 client 的 API 形态，raw 通道直接满足该条件。
- façade 保持存量可快速交付，且存量回归零风险。
- 数据面自研栈与生成 client 可共存，identity 模块已验证该模式，但改造不彻底，仍需要对API的入参进行映射、组装。

后果：SDK 同时存在两种调用形态，资料中需明确 **raw 为主推、façade 为兼容，使用文档需要同步更新**

## 2.3 详细方案设计

本特性拆分为三个子特性：

- SF-1：Python 控制面 raw 通道。
- SF-2：Java 控制面 raw 通道。
- SF-3：多仓依赖版本与模块注册。
- SF-4：CLI 控制面调用迁移

### 2.3.1功能原理

_**整体原理：`ControlPlaneClient` 一次性装配 region、endpoint、凭据、SSL 与超时，随后构建上游生成 client 并对外暴露。 用户直接以生成 Request 调用生成方法，签名、序列化、反序列化全部由上游 SDK 完成。**_

```mermaid
flowchart TB
  A["读取 region"] --> B["解析控制面 endpoint"]
  B --> C["加载凭据"]
  C --> D["构造 HttpConfig"]
  D --> E["ClientBuilder 构建 sync/async client"]
  E --> F["暴露 getSyncClient / sync_client"]
  F --> G["用户调用生成方法"]
  G --> H["上游签名与 HTTP 调用"]
  H --> I["生成 Response 返回用户"]
```

#### SF-1 Python 控制面 raw 通道

关键路径说明：

1. `ControlPlaneClient.__init__` 接收 `region`，为空时调用 `get_region()` 从环境变量解析。
2. `endpoint` 为空时调用 `get_control_plane_endpoint(region)`，优先读取 `AGENTARTS_CONTROL_ENDPOINT`。 未设置环境变量时拼接 `https://agentarts.{region}.myhuaweicloud.com`。
3. 调用 `HttpConfig.get_default_config()` 获取默认配置，设置 `timeout`、`retry_times` 与 `user_agent`（来自 `build_user_agent()`）。
4. 通过 `Region(id=region, endpoint=endpoint)` 构造 SDK region 对象。
5. 调用 `create_credential()` 走 `CredentialProviderChain`（环境变量 → profile → metadata）。
6. 分别以 `AgentArtsClient.new_builder()` 与 `AgentArtsAsyncClient.new_builder()` 链式装配。 装配 region、http\_config、credentials 后调用 `build()`。
7. 结果保存到 `self.sync_client` 与 `self.async_client`，用户直接调用生成方法。

```mermaid
flowchart TD
  S["__init__"] --> R{"region 为空?"}
  R -->|是| R1["get_region()"]
  R -->|否| R2["使用入参 region"]
  R1 --> E{"endpoint 为空?"}
  R2 --> E
  E -->|是| E1["get_control_plane_endpoint(region)"]
  E -->|否| E2["使用入参 endpoint"]
  E1 --> H["HttpConfig.get_default_config()"]
  E2 --> H
  H --> H1["设置 timeout / retry_times / user_agent / ssl"]
  H1 --> C["create_credential()"]
  C --> B1["构建 AgentArtsClient"]
  C --> B2["构建 AgentArtsAsyncClient"]
  B1 --> O["self.sync_client / self.async_client"]
  B2 --> O
```

#### SF-2 Java 控制面 raw 通道

关键路径说明：

1. 四个构造重载统一委托到 `ControlPlaneClient(String, boolean, ICredentialProvider)`。
2. `region` 为空时调用 `Constants.getRegion()`，依次读取 `HUAWEICLOUD_SDK_REGION`、`HUAWEICLOUD_REGION`、`OS_REGION_NAME`。 三者均未设置时回退默认 region。
3. 调用 `Constants.getControlPlaneEndpoint(region)`，优先读取 `AGENTARTS_CONTROL_ENDPOINT` 并确保 https。 未设置环境变量时拼接 `https://agentarts.{region}.myhuaweicloud.com`。
4. 通过 `HttpConfig.getDefaultHttpConfig()` 获取默认配置并设置 `setIgnoreSSLVerification`。
5. 调用 `CredentialProviders.resolveBasic(credentialProvider)` 将 provider 解析为 `BasicCredentials`。
6. 使用 `new ClientBuilder<>(AgentArtsClient::new)` 链式装配 credential、httpConfig、endpoint 并 `build()`。
7. 以 `AgentArtsAsyncClient::new` 重复构建异步 client。
8. 公开 `getSyncClient()`、`getAsyncClient()`、`getRegion()`、`getEndpoint()`。

```mermaid
flowchart TD
  S["构造重载"] --> M["统一构造方法"]
  M --> R{"region 为空?"}
  R -->|是| R1["Constants.getRegion()"]
  R -->|否| R2["使用入参 region"]
  R1 --> E["Constants.getControlPlaneEndpoint(region)"]
  R2 --> E
  E --> H["HttpConfig.getDefaultHttpConfig()"]
  H --> H1["setIgnoreSSLVerification"]
  H1 --> C["CredentialProviders.resolveBasic"]
  C --> B1["ClientBuilder AgentArtsClient"]
  C --> B2["ClientBuilder AgentArtsAsyncClient"]
  B1 --> O["getSyncClient / getAsyncClient"]
  B2 --> O
```

#### SF-3 多仓依赖版本与模块注册

关键路径说明：

1. Java root `pom.xml` 在 `<modules>` 中注册 `agentarts-sdk-controlplane`。
2. root `pom.xml` 将 `huaweicloud-sdk.version` 统一设置为 3.1.225。 同时在 `dependencyManagement` 声明 `huaweicloud-sdk-agentarts` 与 `huaweicloud-sdk-core`。
3. `agentarts-sdk-controlplane/pom.xml` 依赖 `agentarts-sdk-service`、`huaweicloud-sdk-agentarts`、`huaweicloud-sdk-core`。 版本由父 POM 统一管理。
4. `agentarts-sdk-bom/pom.xml` 在 `dependencyManagement` 中登记 `agentarts-sdk-controlplane`，供使用方统一引入。
5. Python `pyproject.toml` 新增 `huaweicloudsdkagentarts>=3.1.223` 与显式 `huaweicloudsdkcore>=3.1.223`。 同时统一 `huaweicloudsdkagentidentity`、`huaweicloudsdkiam`、`huaweicloudsdkswr` 的版本下限。

```mermaid
flowchart LR
  ROOT["root pom.xml<br/>modules + version 3.1.225"] --> MOD["agentarts-sdk-controlplane/pom.xml"]
  ROOT --> BOM["agentarts-sdk-bom/pom.xml<br/>登记 controlplane + agentarts<br/>version 3.1.225"]
  MOD --> DEP["huaweicloud-sdk-agentarts<br/>huaweicloud-sdk-core"]
  PY["pyproject.toml<br/>>=3.1.223"] --> LOCK["uv.lock"]
  PY --> INIT["service/__init__.py 导出"]
  LOCK --> PKG["安装 agentarts/core 3.1.225<br/>agentidentity/iam/swr 3.1.224"]
```

#### SF-4 CLI 控制面调用迁移

现状（经代码核实，与初稿描述有出入）：CLI 真正的控制面 API 调用只有 **3 处**，均在 `operations` 包内：

| 位置 | façade 调用 | 对应生成方法 |
| --- | --- | --- |
| `DestroyOperation` | `deleteAgentByName` | `listCoreRuntimes` + `deleteCoreRuntime` |
| `RuntimeResolver.discoverAccessEndpoint` | `findAgentById` / `findAgentByName` | `showCoreRuntime` / `listCoreRuntimes` |
| `DeployOperation.createAgentartsRuntime` | `createOrUpdateAgent` | `listCoreRuntimes` + `createCoreRuntime` / `updateCoreRuntime` |

Python 侧对等位置为 `toolkit/operations/runtime/` 下的 `destroy.py` / `deploy.py`，以及 `RuntimeClient` 的相应 façade 方法；CLI 入口在 `toolkit/cli/runtime/`。

更正两点初稿误述：`RuntimeCommand` **不含控制面调用**（全部为 exec/upload/download/session 等数据面操作）；`RuntimeResolver.resolve()` 返回的是**数据面** client（解析 V11/bearer 并 `setDataPlaneEndpoint`），其返回类型不可改为 `ControlPlaneClient`，否则会破坏不迁移的数据面命令。此外 CLI 中大量 `getAgent`/`getAgents` 为**配置查找**，非 API 调用。

目标：在**不改变 CLI 对外命令参数与 stdout 输出**的前提下，将可迁移的控制面调用改用 raw 通道；受上游约束的部分保留 façade 并注明原因。

迁移结论：

1. `DestroyOperation` / Python `operations/runtime/destroy.py` — **两语言均已迁移**，但各自沿用本侧 façade 语义（两侧本就不同）：

   | | Java | Python |
   | --- | --- | --- |
   | 查询参数 | `name` + `offset=1, limit=10` | `name` + `match_type="EXACT"`，不带分页 |
   | 未找到时 | 打印 not found，返回 `true` | 打印 failed，返回 `false` |

   Java 拆为 `listCoreRuntimes` 精确名匹配 + `deleteCoreRuntime(id)`；Python 同构，且生成请求体支持 `match_type`（Java 侧不支持），故 façade 语义可完整保留。两侧 stdout/消息与返回值均不变，各补 5 个黄金输出用例（mock/fake 生成 client，不联网）。回归：Java CLI 104 → 109 通过；Python 新增 5 用例通过。
2. `RuntimeResolver.discoverAccessEndpoint` — **保留 façade，待上游**。该逻辑读取 `version_detail.invoke_config.access_endpoint`，但 `ShowCoreRuntimeResponse` 未放出该字段（Java/Python 皆无），façade 亦取不到值。**上游补齐 `access_endpoint` 后应迁移**，届时 `invoke` 的 endpoint 自动发现才真正可用。
3. `DeployOperation` create 分支 — **保留 façade，待上游**。`create.invoke_config` 两侧字段互补且均不完整：Java `CoreRunInvokeConfig` 有 port/protocol/file_transfer_config 而缺 `url_match_type`；Python 专用类仅有 `url_match_type`。CLI 会显式发送 `url_match_type`，迁移将静默丢弃。上游补全为 4 字段并集后可迁移。
4. `DeployOperation` update 分支 — **保留原样，不迁移**。façade 更新时发送的 `network_config`、`agent_gateway_id` 在上游最新 API 设计中不存在（Java/Python 生成体一致缺失），属**上游接口约束**而非生成缺陷；迁移无法承载这些字段。
5. `InvokeOperation` — 不迁移（数据面）。
6. 回归：以黄金输出用例对比迁移前后 CLI stdout（字段/格式一致）。

**CLI 保留 façade 的统一原因**：上述 2/3/4 均依赖上游 SDK 变更（补字段或调整接口设计），而 **AgentArts Java SDK 上游发布当前因采购费用问题阻断，版本停在 3.1.225**，短期内无法通过升级依赖解除。故这些场景暂留 façade，待发布恢复且字段补齐后再迁。

不在范围：SWR 镜像、`LocalRuntimeClient` 本地 dev、`invokeAgentRaw` 数据面、gateway/memory 高层客户端（可后续单独评估）。

**上游待办（解除上述阻塞的前置条件）**：

| 编号 | 位置 | 待改 |
| --- | --- | --- |
| U1 | `ShowCoreRuntimeResponse.version_detail.invoke_config` | 补 `access_endpoint`（Java/Python 均缺） |
| U2 | `create.invoke_config` | 补全为 port / protocol / file_transfer_config / url_match_type 四字段并集 |
| U3 | `OpsBaseInfo.created_time`、`ListOpsEvaluatorModelsResponseBodyModels.temperature_bottom` | 类型声明由 string 改为整型 / 浮点；当前 Java 反序列化直接失败（HTTP 已 200） |

```mermaid
flowchart LR
  CLI["agentarts CLI"] --> CMD["RuntimeCommand / Deploy / Destroy"]
  CMD --> RAW["ControlPlaneClient<br/>生成 client"]
  CMD --> SWR["SWRServiceClient<br/>镜像构建推送"]
  CMD --> DATA["LocalRuntimeClient / invokeAgentRaw<br/>本地 dev / 数据面"]
```

### 2.3.2接口设计

#### Java 公开接口

| 方法 | 签名 | 说明 |
| --- | --- | --- |
| 无参构造 | `ControlPlaneClient()` | region 自动解析，默认凭据 |
| region 构造 | `ControlPlaneClient(String region)` | 指定 region |
| SSL 构造 | `ControlPlaneClient(String region, boolean ignoreSslVerification)` | 指定 region 与 SSL 策略 |
| 完整构造 | `ControlPlaneClient(String region, boolean ignoreSslVerification, ICredentialProvider credentialProvider)` | 指定凭据 provider |
| 超时/重试构造 | `ControlPlaneClient(String region, boolean ignoreSslVerification, ICredentialProvider credentialProvider, int timeoutSeconds, int retryTimes)` | 指定凭据、连接/读超时与重试次数（0~30） |
| 重试助手 | `<r,s> SyncInvoker<r,s> withRetry(SyncInvoker<r,s> invoker)</r,s></r,s></r,s>` | 对生成 `*Invoker` 应用重试策略（仅连接异常） |
| 超时 | `int getTimeoutSeconds()` | 返回生效超时 |
| 重试 | `int getRetryTimes()` | 返回生效重试次数 |
| 同步 client | `AgentArtsClient getSyncClient()` | 返回生成同步 client |
| 异步 client | `AgentArtsAsyncClient getAsyncClient()` | 返回生成异步 client |
| region | `String getRegion()` | 返回生效 region |
| endpoint | `String getEndpoint()` | 返回生效 endpoint |

Java 调用时序：

```mermaid
sequenceDiagram
  autonumber
  participant App as 应用
  participant CP as ControlPlaneClient
  participant CB as ClientBuilder
  participant AC as AgentArtsClient
  participant API as OpenAPI
  App->>CP: new ControlPlaneClient("cn-southwest-2")
  CP->>CP: Constants.getRegion / getControlPlaneEndpoint
  CP->>CP: CredentialProviders.resolveBasic
  CP->>CB: withCredential / withHttpConfig / withEndpoint
  CB->>AC: build()
  CP-->>App: 持有 syncClient/asyncClient
  App->>CP: getSyncClient()
  CP-->>App: AgentArtsClient
  App->>AC: listCoreRuntimes(request)
  AC->>API: GET /v1/core/runtimes（SDK-HMAC-SHA256）
  API-->>AC: 200 JSON
  AC-->>App: ListCoreRuntimesResponse
```

调用伪代码：

```java
ControlPlaneClient cp = new ControlPlaneClient("cn-southwest-2");
ListCoreRuntimesRequest req = new ListCoreRuntimesRequest().withLimit(10);
ListCoreRuntimesResponse resp = cp.getSyncClient().listCoreRuntimes(req);
int total = resp.getTotal();
```

#### Python 公开接口

| 方法/属性 | 签名 | 说明 |
| --- | --- | --- |
| 构造 | `ControlPlaneClient(region=None, *, verify_ssl=True, timeout=30.0, retry_times=0, endpoint=None)` | 支持超时/重试 |
| 同步 client | `sync_client: AgentArtsClient` | 生成同步 client |
| 异步 client | `async_client: AgentArtsAsyncClient` | 生成异步 client |
| region 属性 | `region: str` | 生效 region |
| endpoint 属性 | `endpoint: str` | 生效 endpoint |

Python 调用时序：

```mermaid
sequenceDiagram
  autonumber
  participant App as 应用
  participant CP as ControlPlaneClient
  participant HC as HttpConfig
  participant AC as AgentArtsClient
  participant API as OpenAPI
  App->>CP: ControlPlaneClient("cn-southwest-2")
  CP->>CP: get_region / get_control_plane_endpoint
  CP->>HC: get_default_config + timeout + ssl
  CP->>CP: create_credential()
  CP->>AC: new_builder().build()
  CP-->>App: sync_client / async_client
  App->>AC: list_core_runtimes(request)
  AC->>API: GET /v1/core/runtimes（SDK-HMAC-SHA256）
  API-->>AC: 200 JSON
  AC-->>App: ListCoreRuntimesResponse
```

调用伪代码：

```python
from huaweicloudsdkagentarts.v1 import ListCoreRuntimesRequest
from agentarts.sdk.service import ControlPlaneClient

cp = ControlPlaneClient("cn-southwest-2", timeout=30.0)
resp = cp.sync_client.list_core_runtimes(ListCoreRuntimesRequest(limit=10))
total = resp.total
```

#### 异常与错误语义

| 场景 | Java | Python |
| --- | --- | --- |
| 凭据缺失 | `BasicCredentials` 解析失败抛 SDK 异常 | `create_credential()` 抛凭据链异常 |
| HTTP 非 2xx | 生成 client 抛 `ServiceResponseException` | 生成 client 抛 `ClientRequestException` / `ServerResponseException` |
| 反序列化失败 | `JsonUtils` 转换异常 | `json` 解析异常 |
| SSL 校验失败 | `SSLHandshakeException` | `ssl.SSLError` |

raw 通道不吞异常、不转换异常，保持上游语义。

### 2.3.3界面设计

本特性为 SDK 能力，不涉及 Console 或图形界面。

### 2.3.4数据结构设计

SDK不涉及

### 2.3.5 配置项和特性开关设计

本特性不新增服务端配置项，不新增特性开关。raw 通道为纯新增能力，存量调用方不受影响；使用方通过构造参数与环境变量控制行为。

### 2.3.6 计费设计

本特性为客户端 SDK 能力，不产生服务端资源消耗，不新增计费项。

### 2.3.7 AI相关的设计（可选）

不涉及

# 3可靠可用

| 分类 | 设计检查项 | 是否涉及 | 实现方案 |
| --- | --- | --- | --- |
| 过载控制 | 资源控制（CPU/内存/IO） | 否 | SDK 无服务端资源 |
| | 流量过载或批量数据过载 | 否 | 客户端调用，无服务端流量入口 |
| | 消息中间件过载 | 否 | 不使用 Redis/Kafka |
| | 海量数据存储/查询过载 | 否 | 无数据存储 |
| | API 调用过载 | 否 | 由服务端进行接口限流 |
| 数据可靠性 | 数据冗余 | 否 | 无数据持久化 |
| | 数据/事务一致性 | 否 | 无事务 |
| | 数通传输可靠性 | 是 | 依赖上游 SDK 的 HTTP 重试与连接复用 |
| | 误删除或恶意删除找回 | 否 | 无数据 |
| 系统可靠性 | 全局影响系统命令 | 否 | 不执行系统命令 |
| | 系统底层/内核技术引用 | 否 | 无 |
| | 自动化处置功能 | 否 | 无 |
| 故障管理 | 故障监控 | 否 | SDK 无监控上报 |
| | 故障隔离 | 是 | 控制面异常不影响数据面调用链 |
| | 故障恢复 | 是 | 无状态，进程重启即恢复 |
| 无单点架构 | 节点冗余 | 否 | 客户端库无节点 |
| | 容灾 1.2 | 否 | 无状态 |
| | 跨 AZ | 否 | 无部署形态 |
| | 跨 Region | 否 | 单 region 调用 |

可靠性要点：控制面 raw 通道与数据面自研栈相互隔离，控制面异常不阻断数据面；客户端无状态，故障恢复依赖进程重启；超时、重试、连接池由上游 `huaweicloud-sdk-core` 统一承载。

## 3.1 可靠性设计点

本特性为无状态客户端 SDK，可靠性设计点如下：

| 设计点 | 已实现方式 |
| --- | --- |
| 超时与重试 | 控制面超时由生成 client 承载：**Java/Python 均默认 30s**（Java 已显式 `setConnectionTimeout(30)`/`setReadTimeout(30)`）；重试默认 0、可配置（Java 0~30，通过 `*Invoker` + `withRetry`；Python 0~10，通过 `retry_times`）；数据面由自研栈自身超时控制。Node.js 待对齐 |
| 快速失败 | region/endpoint/凭据/SSL 在构造期解析，失败即抛上游原生异常，不返回半初始化对象 |
| 异步防扩散 | 提供异步 client（Java `AgentArtsAsyncClient` / Python `async_client`），避免同步阻塞 |
| 依赖版本一致性 | root POM 统一版本、BOM 登记模块、Python `pyproject` 约束 + `uv.lock` 锁定 |

# 4安全/隐私设计

## 4.1安全引导问卷

| **问卷1** | **问题（复杂度判定标准）** | | | **分析结论**<br>**(设计人员填写)** | **分析说明**<br>**(设计人员填写)** |
| --- | --- | --- | --- | --- | --- |
| 01 该特性安全复杂度高/低？ | 如果自行不能判断的，可联系你熟悉的安全团队成员协助你开展后续分析。<br>【安全复杂度判定方法参考】<br>（1）存在任何一种视为复杂度为 低：<br>单点问题优化/安全资产数增加或变更很少等<br>（2）存在任何一种视为复杂度为 高：<br>局点定制/独立功能/组网变更较大/代码变动大/功能几乎重做/安全资产种类增加或变更较多/预计要做2次及以上CCB方案评审/暴露面或价值资产变化较大/你觉得有风险且需要安全专家帮忙看护的等 | | | _不涉及_ | 纯新增 SDK raw 通道，无组网、暴露面与凭据类型变化；安全资产仅涉及既有 AK/SK、既有 TLS 证书与新增上游依赖包，均无变化 |

### 问卷2：防护分类判定

| 防护分类 | 问题 | 分析结论 | 分析说明 |
| --- | --- | --- | --- |
| 网络安全 | 是否涉及对外暴露的网络通信矩阵变化？ | 否 | 复用既有管理面域名与 443 端口，无新增端口、协议或网元 |
| 身份安全 | 是否新增安全凭据？ | 否 | 沿用租户 AK/SK 与临时安全令牌，不新增凭据类型 |
| 身份安全 | 是否某个安全凭据用于新用途或赋予新权限？ | 否 | 凭据仍用于管理面 OpenAPI 签名调用，用途与权限不变 |
| 身份安全 | 是否权限变化？ | 否 | 沿用租户既有 IAM 权限 |
| 负载安全 | 是否新增一个进程？ | 否 | 库内组件，无新增进程 |
| 应用安全 | 是否新增/变更对外暴露的API接口？ | 否 | 不新增对外 REST API，仅新增 SDK 调用入口 |
| 应用安全 | 是否新增/变更内部服务间接口且涉及认证/鉴权方式变化？ | 否 | 不新增内部服务接口，签名方式沿用 SDK-HMAC-SHA256 |
| 应用安全 | 是否涉及默认安全配置的变化？ | 否 | raw 通道沿用存量默认：TLS 校验默认开启、endpoint 强制 https，未改变默认安全配置 |
| 应用安全 | 是否引入新的第三方组件、SDK或库？ | 否 | `huaweicloud-sdk-agentarts` 与 `huaweicloud-sdk-core` 均为华为云二方 SDK，不属于第三方组件 |
| 数据安全 | 是否新的加解密场景、或加解密场景发生变化？ | 否 | 沿用 SDK-HMAC-SHA256 签名与 TLS，不新增加解密算法 |
| 数据安全 | 是否涉及敏感数据的存储、传输、打印、上传下载、使用？ | 否 | AK/SK 与临时令牌参与签名，需保证不打印、不落盘 |
| 数据安全 | 是否使用新的OBS桶？或是否OBS桶内存放一种新的数据？ | 否 | 不使用 OBS |
| 其它 | 是否可能存在其他安全合规情况 | 否 | 无公网地址硬编码、无数据跨境 |

## 4.2安全详细设计

### 4.2.1场景安全分析

本特性涉及的安全资产如下：

| 编号 | 资产名称 | 数据类型 | 数据内容 | 变更组件 | 生命周期阶段 | 来源 | 接口变化 | 数据流变化 | 攻击向量 | 攻击影响 | 设计缓解措施 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B-01 | 租户 AK/SK | 口令 | AccessKey/SecretKey，用于 SDK-HMAC-SHA256 请求签名 | agentarts-sdk-controlplane、control_plane_client.py | 存储、传输、使用 | feature-impact-analysis.md §4 数据流向影响 | 新增 `ControlPlaneClient` 调用入口，签名链路新增 | 控制面新增签名链路，凭据由环境变量/profile 注入 | 凭据泄露、暴力破解、日志明文打印、硬编码 | 未授权访问管理面、数据窃取 | 凭据由环境变量/profile 注入，不写入代码与配置，不打印、不落盘 |
| B-02 | 临时安全令牌 | token | `HUAWEICLOUD_SDK_SECURITY_TOKEN` 临时凭据 | agentarts-sdk-controlplane、control_plane_client.py | 存储、传输、使用 | feature-impact-analysis.md §4 数据流向影响 | 新增 `ControlPlaneClient` 调用入口 | 临时令牌随凭据链读取并参与签名 | token 窃取、token 重放 | 未授权访问管理面 | 由环境变量注入，不打印、不落盘，随凭据对象生命周期使用 |
| C-01 | 管理面 TLS 服务器证书 | 数字证书 | AgentArts 管理面 HTTPS 服务端证书，SDK 作为客户端校验对端 | agentarts-sdk-controlplane、control_plane_client.py | 使用（校验） | feature-impact-analysis.md §4 数据流向影响 | 新增控制面 HTTPS 调用链路 | 控制面请求经 TLS 传输并校验对端证书 | 证书伪造、中间人攻击、过期证书使用 | 通信窃听、身份冒充 | `verify_ssl` 默认 True、`ignoreSslVerification` 默认 false，校验对端证书；支持自定义 CA |

### 4.2.2API安全设计

本特性不新增对外 REST API，仅新增 SDK 调用入口；被调用的 AgentArts 管理面 OpenAPI 沿用既有认证鉴权与细粒度权限，SDK 侧不改变权限模型。

### 4.2.3DB安全设计

本特性不涉及数据库，无 DB 安全设计。

### 4.2.4OBS桶安全设计

本特性不使用 OBS 桶，无 OBS 安全设计。

### 4.2.5安全资产库

#### 4.2.5.1 账号和凭据

#### 账号和凭据（IAM）

不涉及。所有认证均复用调用方提供的租户 AK/SK。

#### 账号和凭据（系统）

不涉及。分析过程：本特性为库内 SDK，不创建 OS/数据库/中间件账号，不持有系统级凭据；所有认证均复用调用方提供的租户 AK/SK，因此无系统账号与系统凭据。

#### 账号和凭据（应用）

不涉及。分析过程：本特性不注册 APP/COA/W3 应用账号，也不生成应用级 AccessKey；SDK 仅消费调用方注入的凭据，因此无应用账号与凭据。

#### 4.2.5.2 密钥

不涉及。分析过程：签名密钥由 AK/SK 经 HMAC-SHA256 派生，属算法过程而非独立密钥资产；SDK 不生成、不存储、不轮转独立密钥，故无新增密钥资产。

#### 4.2.5.3 证书

不涉及。SDK本身不涉及证书存储，由调用方和服务端存储。

### 4.2.6 AI相关的安全设计（可选）

不涉及。

## 4.3安全设计总结

控制面 raw 通道复用华为云 SDK 的签名与 TLS 机制，不新增凭据类型与网络暴露面。核心安全要求为：AK/SK 与临时令牌由环境变量/profile 注入，不打印、不落盘；TLS 校验默认开启且 endpoint 强制 https。

## 4.4隐私设计

本特性不采集、不存储、不上传个人数据，不涉及隐私场景变化。

# 5性能成本设计

本特性为客户端 SDK 能力，不新增服务端接口，无服务端性能规格要求。

性能要点：

- 上游生成 client（`AgentArtsClient` / `AgentArtsAsyncClient`，由 huaweicloud-sdk 生成包提供）复用底层连接池，避免重复建连。
- `HttpConfig.timeout` 可配置，防止长时间阻塞。
- 控制面调用与数据面调用相互独立，不共享请求链路。
- 依赖升级不改变存量调用路径，存量性能特征不变。

# 6可服务性设计

## 6.1 日志与定位

- ### 6.1.1 现状与差异
 
 | 位置 | 日志现状 |
 | --- | --- |
 | 生成包 `agentarts`（Java/Python） | 无日志（无 Logger/logger 引用），调用全部经 core 发出 |
 | HuaweiCloud core（Java） | **有访问日志**：`HcClient.printAccessLog`（`HcClient.java:611`）经 `HuaweiCloud-SDK-Access` 以 INFO 输出 method/URL/status/content-length/`X-Request-Id`/耗时 ms；**有重试日志**：`SyncInvoker` INFO 输出第几次重试、延迟、上限；另有解析/凭据/DNS 重试日志 |
 | HuaweiCloud core（Python） | **访问日志已实现但默认静默**：`http_handler.default_response_handler` 以 INFO 输出 method/url/status/content-length/elapsed/`X-Request-Id`，格式与 Java 一致；但 logger 名为 `HuaweiCloud-SDK-<Client>`、`propagate=False` 且不加 handler（`client.py:221-223`），**只有调用 `with_stream_log`/`with_file_log` 才可见**。另有 `exception_handler` 以 ERROR 区分 SslHandShake / HostUnreachable / Connection 并输出 RetryError 终态 |
 | AgentArts SDK 业务模块 | runtime/identity/gateway/memory/tools/CLI 有业务日志 |
 | **新增 `ControlPlaneClient`（Java/Python）** | **已补构造日志**（region/endpoint/timeout/retryTimes/SSL/凭据类型名/生成包版本，不含 AK/SK） |
 
 
 
 结论（2026-12-10 按源码与端到端实测修正）：**上游 core 并非静默**——Java 侧请求摘要与重试打印已齐备；Python 侧请求摘要**已实现但默认静默**，连接失败分类已齐备。原先"生成包静默、需自建观测体系"的判断不成立。真实缺口只有三项，见 6.1.5。
 
- ### 6.1.2 需补充的观测日志
 
 | 编号 | 日志 | 内容 | 时机/级别 | 状态 |
 | --- | --- | --- | --- | --- |
 | 已完成 | 构造日志 | region、endpoint、timeout、retryTimes、SSL 模式、凭据来源类型（不打 AK/SK）、生成包版本 | 构造完成时 INFO | 两语言均已实现 |
 | L1 | 使重试真正生效 | Java CLI 原直调生成 client、从未经 `withRetry`，`retryTimes` 是死配置；现全部管理面调用经 `ControlPlaneClient.invoke(...)` 应用既有重试策略，重试打印由上游 `SyncInvoker` 输出 | 上游 INFO | **已实现** |
 | L2 | 关键失败打印 | 操作名、endpoint、失败类型（timeout/ssl/connection/service-side）、配置的超时与重试值；服务端错误附 httpStatus 与 requestId | 超时/连接/SSL WARN + 最终失败 ERROR；服务端 ERROR | **已实现** |
 | L3 | Python 请求摘要可见 | 上游已实现但默认静默（见 6.1.1）。经 `HttpHandler.add_response_handler` 输出一行：method、**path（不含 query）**、status、requestId、耗时，走 SDK 自身 logger | INFO | **已实现** |
 
 
 
 说明：
 
 - 失败日志只记录 `status + requestId + 错误类型`，**不打印 request/response body、Authorization、token**。
 - **上游已有的打印一律沿用，不重复实现**：Java 的请求摘要与重试过程、Python 的连接失败分类均已存在。
 - 不做统一 schema、不做共享日志助手、不为存量 façade 补日志，详见 6.1.5。
- ### 6.1.3 脱敏与日志级别
 
 - **禁止打印**：AK/SK、`Authorization`、token、含敏感字段的 request/response body。
 - **级别约定**：构造 INFO；请求摘要 INFO（与 Java 上游 `HuaweiCloud-SDK-Access` 同级）；重试沿用上游级别（Java INFO、Python ERROR 终态）；超时/连接失败 WARN；最终失败 ERROR。
 - **实现**：Java 用 SLF4J（与现有模块一致）；Python 用 `logging.getLogger(__name__)`。**不新增日志框架或统一 schema 类。**
- ### 6.1.4 定位手段
 
 - SDK 不主动打印凭据；调用失败时抛出上游异常，包含 HTTP 状态码与请求 ID。
 - 用户可通过 `getEndpoint()` / `region` 确认生效 endpoint 与 region，辅助定位配置问题。
 - **请求级定位**：Java 上游 `HuaweiCloud-SDK-Access` 每次调用输出 method/URL/status/requestId/耗时；L3 落地后 Python 侧对等。凭 requestId 可向服务端追溯。
 - **失败分类定位**：L2 落地后，超时/连接/SSL/服务端错误在日志中直接可辨，并附 endpoint 与生效的 timeout/retryTimes，无需翻堆栈即可判断是配置问题还是网络/服务端问题。
 - **重试可观测**：L1 落地后，配置的 `retryTimes` 真正生效，上游输出第几次重试与延迟，可区分"一次即失败"与"重试耗尽"。
### 6.1.5 管理面日志方案（最小必要）

**原则：不新建日志体系。** 本次管理面改为复用上游生成包，上游 core 已有的打印一律沿用，只补真正缺的关键失败信息。不做统一 schema、不做共享日志助手、不引入 `channel` 之类对本次定位无用的字段。

#### 上游已有的打印（直接沿用，不重复实现）

| 能力 | Java 上游 core | Python 上游 core |
| --- | --- | --- |
| 请求摘要 | **已有**：`HcClient.printAccessLog` 以 INFO 输出 method、URL、status、content-length、**`X-Request-Id`**、**耗时 ms**，logger 名 `HuaweiCloud-SDK-Access` | **已实现但默认静默**：`default_response_handler` 同格式输出，但 logger `HuaweiCloud-SDK-<Client>` 设 `propagate=False` 且无 handler，需 `with_stream_log`/`with_file_log` 才可见 |
| 重试过程 | **已有**：`SyncInvoker` 以 INFO 输出"第几次重试、延迟多少毫秒、重试上限" | **已有**：`process_retry_error` 以 ERROR 输出 RetryError 终态 |
| 连接失败分类 | 仅 DNS 重试 warn，`DefaultExceptionHandler` 不打日志 | **已有**：ERROR 区分 SslHandShake / HostUnreachable / Connection |
| 超时 | 有 `CallTimeoutException` / `ConnectionTimeoutException` 类型，**无专门日志** | 归入 ConnectionException 的 ERROR |
| 构造参数 | 无 | 无 |

实测样例（Java 端到端日志，上游自带）：

```
INFO HuaweiCloud-SDK-Access - "GET https://agentarts.cn-southwest-2.myhuaweicloud.com/v1/core/runtimes?name=my-agent&limit=10&offset=1" 200 654 b6bda98dfae0d3a415fca16e66b6dfdb 553
```

即 method / URL / status / 字节数 / requestId / 耗时已齐备，**无需再建"请求摘要"能力**。

#### 本次已具备

`ControlPlaneClient` 构造日志（Java/Python 各一条，INFO）：region、endpoint、timeout、retryTimes、SSL 模式、**凭据类型名**、生成包版本。**不含 AK/SK**，已有用例守护。

#### 真正要补的三项

| # | 缺口 | 补法 | 级别 |
| --- | --- | --- | --- |
| L1 | **Java CLI 配了 `retryTimes` 却从不生效**：CLI 直调 `getSyncClient().xxx()`，全程未调用 `withRetry`，因此重试根本不发生，上游的重试日志也就永远不会出现 | 让 CLI 的管理面调用经 `ControlPlaneClient.withRetry(...)`，使已配置的重试真正生效；重试过程日志由上游 `SyncInvoker` 输出，不自己写 | —（功能修正） |
| L2 | **Java 超时/连接失败无明确打印**：异常被抛出但不落日志，用户只看到堆栈 | 在管理面调用失败处补一条打印，含**操作名、endpoint、失败类型（超时/连接/SSL）、配置的超时值与重试次数**；有 requestId 则带上 | 超时/连接失败 **WARN**，最终失败 **ERROR** |
| L3 | **Python 无请求摘要**，与 Java 不对等，定位时缺少 status/requestId/耗时 | 在管理面调用侧补一条极简摘要：method、path、status、requestId、耗时。**不做 façade 侧改造、不建共享助手** | INFO（与 Java 上游同级） |

#### 实现落点（均为上游公开 API，不改上游、不新建框架）

| 编号 | 落点 | 说明 |
| --- | --- | --- |
| L1 | Java `ControlPlaneClient.withRetry(SyncInvoker)` **已存在**，只是 CLI 从未调用 | 生成类调用改用 `xxxInvoker(request)` 取 invoker 后经 `withRetry(...).invoke()`；补充类调用用 **公开构造器** `new SyncInvoker<>(request, meta, control.getHcClient())` 同样经 `withRetry`。两条路径统一，重试打印由上游 `SyncInvoker` 输出 |
| L2 | Java 管理面调用的失败处理处 | 捕获上游异常后分类打印：`CallTimeoutException`/`ConnectionTimeoutException` → 超时；`ConnectionException` → 连接；SSL 相关 → SSL；`ServiceResponseException` → 服务端错误（带 status 与 requestId）。附 endpoint、配置的 timeout/retryTimes。**只打印分类与上下文，不打印 body/Authorization/token** |
| L3 | Python `HttpHandler.add_response_handler(fun)` + `ClientBuilder.with_http_handler(handler)` | 二者均为**上游公开 API**。追加一个 response handler，从 `response.request` 取 method 与 URL（**只取 path，丢弃 query**，避免敏感查询值入日志）、`response.status_code`、`X-Request-Id`、`response.elapsed` 耗时，以 INFO 输出一行摘要，走 SDK 自身 logger。**不修改 site-packages、不包装生成 client、`ControlPlaneClient` 仍原样暴露生成 client**。<br>**为何不直接开上游日志**：`with_stream_log` 会把上游全部 INFO 日志打到 stdout（含完整 URL 与 content-length），改动面更大且与 CLI 输出混叠；本方案只增一行受控摘要。<br>**注意**：上游 core 3.1.225 的 Python 侧用 `requests` 而非 httpx，`response` 上**没有** `.method`/`.path`，须从 `response.request`（`PreparedRequest`）取；`path_url` 仍含 query，故用 `urlsplit(url).path` |

#### 明确不做

- 统一日志 schema、`channel` / `operation` / `retryAttempt` / `errorType` 等字段规范
- 共享日志助手（Java `SdkLog` / `RequestLog`）
- 为存量 façade 客户端（`RuntimeClient`、`IdentityServiceClient`、`IAMServiceClient`、`SWRServiceClient`、`memory_service` 等）补构造日志
- 端点切换（from→to）日志、requestId 全链路贯穿改造
- `BaseHttpClient` / `http_client` 的通用改造

理由：本次是管理面复用上游生成包，上游已覆盖请求摘要与重试打印；façade 属兼容层且计划下线，为其建日志体系投入产出不成立。

#### 验收标准与实测证据（2026-12-10）

- 管理面调用失败时，日志能直接看出**失败类型、endpoint、requestId（若有）**，无需翻堆栈 —— **已实测**：
  ```
  WARN  Control-plane call failed: operation=ListCoreRuntimes endpoint=https://127.0.0.1:9 classification=connection timeoutSeconds=30 retryTimes=0 error=ConnectionException: …
  ERROR Control-plane operation failed: operation=ListCoreRuntimes endpoint=https://127.0.0.1:9 classification=connection timeoutSeconds=30 retryTimes=0 …
  ```
  非法域名组同样输出 `classification=connection … HostUnreachableException … Name or service not known`；抽掉 AK/SK 组输出明确的凭据加载失败信息且**不含 AK/SK**。
- 配置了 `retryTimes > 0` 时重试确实发生 —— **单测已证**：retryTimes=2 与 =1 均 2 次尝试后成功，=0 恰好 1 次尝试后抛出；生成 invoker 路径同样重试。**CLI 未暴露 retry 开关，默认 0，故真实云端未触发重试**，此项以单测为证据。
- 构造日志与任何日志中**不出现 AK/SK 明文** —— 两语言均有用例守护，L2 用例另断言不打印服务端 errorMsg 与 body。
- 不新增日志框架、不新增统一 schema 类 —— 满足：Java 仅在 `ControlPlaneClient` 内加两个 `invoke` 重载与一个私有 `logFailure`/`classify`；Python 仅加一个模块级 `_log_response` 函数。
- Python 摘要实测行：
  ```
  ControlPlane request: method=GET path=/v1/core/runtimes status=200 request_id=f75031d56543fe0273c127d185e3a425 duration_ms=370.7
  ```
- **CLI 业务输出不变**：走 façade 的命令（如 `gateway list`）输出完全不变；已迁移的 `destroy` 仅多出日志行，业务文本（`nothing to delete` / `Failed to destroy`）与退出码不变。Java 侧日志走 SLF4J→stderr，stdout 黄金输出用例全通过。

## 6.2 升级与回退

- Java 通过 BOM 统一版本，升级仅需调整 `huaweicloud-sdk.version`。**注意：AgentArts Java SDK 上游发布当前因采购费用问题阻断，版本停在 3.1.225**；机制虽在，但新增管理面 API 需待发布恢复后才能通过升版本获得。Python 侧不受此限制，两侧能力面短期内会存在差距。
- 版本号大小不代表内容对齐：Java 3.1.225 与 Python 3.1.224 的模型覆盖面并不一致，判断能力是否对齐需比对具体类与方法，不能依据版本号。
- Python 通过 `pyproject.toml` 版本约束升级，`uv.lock` 锁定开发实际版本。
- 回退时降低依赖版本即可；raw 通道为新增能力，不影响存量方法，理论上无需回退。
- 建议发布前核对 BOM 与 root POM 版本属性一致，并登记 `huaweicloud-sdk-agentarts`。

## 6.3 版本兼容与演进策略

1. **raw 跟随上游生成包**：raw 通道不手写包装，新增管理面 API 仅需升级生成包版本即可用；破坏性变更由生成包版本承载。
2. **façade 冻结与下线**：façade 作为兼容层冻结在当前 API，仅接受安全/严重缺陷修复；破坏性变更不在 façade 上打补丁，统一走 raw + 新大版本，对原有facade类的老接口封装代码，在文档中说明下线日期日期，保留旧版本tag。

# 7资料设计

## 7.1租户侧资料

租户侧资料支撑租户了解、使用云服务功能，主要基于服务的Console和API开发，发布在公有云帮助中心，全公开。当服务特性新增或者变更，并且该特性对租户可见或可感知时，需要同步刷新租户侧配套的资料。

当前需求是否涉及租户侧资料刷新：Y

| 资料名称 | 涉及资料刷新的情况说明 | 是否刷新资料（Y/N） | 改动点或不涉及原因 |
| --- | --- | --- | --- |
| SDK介绍 | SDK 整体介绍与能力概览 | Y | 增加控制面 raw 通道与双通道（raw 主推、façade 兼容）说明 |
| SDK应用框架 | 框架集成与使用方式 | Y | 说明 raw 通道在框架中的接入方式 |
| 快速开始 | 快速上手示例 | Y | 增加 Java/Python/Node.js raw 通道调用示例 |
| CLI | agentarts-toolkit-cli 使用说明 | Y | CLI 控制面调用迁移到 raw 通道后，更新命令说明与示例 |
| Runtime SDK | 运行时相关 API | Y | 增加控制面 raw 通道下 runtime 管理面方法调用说明 |
| CodeInterpreter SDK | 代码解释器 SDK | Y | 增加控制面 raw 通道下 代码解释器 方法调用说明 |
| Browser SDK | 浏览器客户端 SDK | Y | 增加控制面 raw 通道下 浏览器 管理面方法调用说明 |
| Memory SDK | 记忆库 SDK | Y | 增加控制面 raw 通道下记忆库管理面方法调用说明 |
| Identity SDK | 身份 SDK | Y | 增加控制面 raw 通道下身份/凭据相关方法调用说明 |
| Gateway SDK | 网关 SDK | Y | 增加控制面 raw 通道下网关管理面方法调用说明 |
| Model-Management SDK | 模型管理 SDK | Y | 增加控制面 raw 通道下模型管理方法调用说明 |

## 7.2管理员侧资料

管理员侧资料支撑运维工程师安装、升级、维护云服务，主要基于服务后台软件版本开发，发布在华为云Support/SupportE网站，华为云工程师或者设备用户可用。当服务特性新增或者变更，并且该特性涉及后台管理员操作变更时，需要同步修改管理员侧配套的资料。

当前需求是否涉及管理员侧资料刷新：N

本特性为 SDK 库内能力，无后台安装、运维、监控、告警等管理员操作变更。

## 7.3其他资料

可能涉及以下资料：

- **GitHub README**：在 `agentarts-sdk-java` / `agentarts-sdk-python` 仓的 README 增加控制面 raw 通道的简介与快速示例。
- **AgentArts SDK代码仓内文档（doc）**：增加「控制面 API 如何新增和调用」的说明——新增管理面 API 时仅需升级上游生成包版本，并通过 raw 通道构造生成 Request 直接调用；façade 为兼容层，不再新增包装。

# 8Story/Task任务列表

按交付物合并为 **2 个 US**：代码开发 1 个、资料撰写 1 个。开发任务拆分为独立 Task 列表。

| 编号 | 类型 | 标题 | 所属仓库 | 依赖 |
| --- | --- | --- | --- | --- |
| US-CODE | Story | AgentArts SDK 控制面 raw 通道代码开发（Java/Python/Node.js） | 多仓 | 无 |
| US-DOC | Story | AgentArts SDK 控制面 raw 通道资料撰写 | 资料 | US-CODE |

## 开发任务（Task）

| 编号 | Task | 所属仓库 | 依赖 |
| --- | --- | --- | --- |
| T1 | Python `ControlPlaneClient` 与导出 | agentarts-sdk-python | 无 |
| T2 | Python 依赖升版与 lock 刷新 | agentarts-sdk-python | T1 |
| T3 | Java `agentarts-sdk-controlplane` 模块与 `ControlPlaneClient` | agentarts-sdk-java | 无 |
| T4 | Java root POM 与 BOM 注册及版本升级 | agentarts-sdk-java | T3 |
| T5 | Node.js 控制面 raw 通道（仓库待提供） | Node.js 仓 | 无 |
| T6 | 存量回归与只读联调验证 | 多仓 | T2、T4、T5 |
| T7 | 资料撰写（7 本租户文档） | 资料 | T1、T3、T5 |
| T8 | CLI 控制面调用迁移到 raw 通道（本轮交付 Destroy；其余保留 façade，见 SF-4） | agentarts-toolkit-cli | T3 |

> T8 说明：CLI 真正的控制面调用只有 3 处（`DestroyOperation`、`RuntimeResolver.discoverAccessEndpoint`、`DeployOperation.createAgentartsRuntime`）；`RuntimeCommand` 与 `InvokeOperation` 全为数据面，不在范围。本轮交付 `DestroyOperation` 迁移并以 5 个黄金输出用例回归（CLI 104 → 109 通过），对外命令参数与 stdout 输出不变。其余各处保留 façade，原因与解除条件见 SF-4：均依赖上游补字段或接口调整，而 AgentArts Java SDK 上游发布当前阻断（停在 3.1.225），短期无法解除。SWR 镜像、`LocalRuntimeClient` 本地 dev、`invokeAgentRaw` 数据面始终不在范围。

# 9测试建议

本节为转测后的可执行验证指引，全部命令与期望值来自 2026-12-09/10 的实测记录（详见测试报告）。**判定原则：本次改造只保证"复用上游生成包"与"只读接口全通过"；上游生成包自身的字段/类型缺陷不在本次修复范围，见 9.8，请勿作为本次缺陷提单。**

## 9.1 转测范围

| 在范围 | 不在范围 |
| --- | --- |
| Python `ControlPlaneClient` 装配与导出（T1） | Node.js（T5，仓库未提供） |
| Python 依赖升版与 lock（T2） | Browser 管理面 API（Java 生成包完全缺失，U4） |
| Java `agentarts-sdk-controlplane` 模块（T3） | `root_ca_certificates`（U5） |
| Java root POM 与 BOM 一致性（T4） | AgentIdentity 服务自身接口 |
| Python CLI `destroy` 迁移（T8） | 数据面：`invoke` 调用链、`dev` 本地服务、文件上传下载、SWR 镜像构建推送 |
| Java CLI `destroy` + `deploy` + endpoint 发现迁移（T8 进行到底） | 已废弃的"日志体系拉齐"方案（统一 schema、共享助手、façade 构造日志等，见 6.1.5 明确不做） |
| §6.1.5 的 L1/L2/L3 三项日志补齐（**已实现**） | — |
| 补充类（临时过渡，见 9.7） | gateway/memory 高层客户端迁移 |

## 9.2 环境准备

**凭据**：`HUAWEICLOUD_SDK_AK` / `HUAWEICLOUD_SDK_SK` / `HUAWEICLOUD_SDK_REGION=cn-southwest-2`，以环境变量注入进程。**不得写入代码、配置文件或日志**；测试报告中不得出现明文。

**区域**：`cn-southwest-2`，公网，无测试环境。

| 项 | 要求 | 实测踩坑 |
| --- | --- | --- |
| Python | 3.10+，uv | `.venv` 若由 uv 创建则**无 pip/ensurepip**，装包用 `uv pip install --python <venv>/Scripts/python.exe` |
| Python 可选依赖 | `langchain==1.4.10`、`langchain-core==1.7.7`、`langgraph==1.2.25` | **不装会在 `tests/unit/sdk/integration/test_langgraph.py` 产生 15 个假失败**（`ImportError: langchain-core is required`），该测试类无 skip 守卫 |
| Python plugins 测试 | 需 `mcp` | 未装则 `tests/unit/toolkit/plugins` 无法收集，属既有问题，用 `--ignore` 排除 |
| Java | JDK 17 | — |
| Maven | **3.9+** | Ubuntu 自带 **3.6.3 会失败**：默认 compiler 插件不认 `maven.compiler.release`，报 `Source option 5 is no longer supported` |
| Docker | 18.06+，实测 29.1.3 | **必须 `DOCKER_BUILDKIT=0`**：SWR 基础版不支持 OCI 格式。该机器 BuildKit 缺 buildx 组件，开 BuildKit 会报 `buildx component is missing or broken` |
| 容器内 pip | 走华为云镜像 | 默认 `pypi.org` 在国内不可达，`launch` 会**卡死约 30 分钟**。Dockerfile 需 `-i https://repo.huaweicloud.com/repository/pypi/simple --timeout 120 --retries 5` |
| 主机架构 | x86_64 或 arm64 | Java 侧已改为按主机探测（`HostArch`），与 Python `detect_arch()` 同语义 |

## 9.3 单元测试与门禁

**Python**（期望值为本分支实测）：

```bash
uv pip install --python .venv/Scripts/python.exe langchain==1.4.10 langchain-core==1.7.7 langgraph==1.2.25
.venv/Scripts/python.exe -m pytest tests/unit --ignore=tests/unit/toolkit/plugins
```

| 范围 | 期望 |
| --- | --- |
| `tests/unit` 全量（排除 plugins） | **1170 passed, 4 skipped, 0 failed** |
| `test_control_plane_client.py` | **14 passed** |
| `test_destroy.py` | **5 passed** |
| 4 个 skip | `google.adk` 缺失 ×2、httpx websocket 支持缺失 ×2，均属可选依赖 |

**Java**（逐模块跑，避免 forked JVM 内存压力）：

```bash
export JAVA_HOME=<jdk17>; export MAVEN_OPTS="-Xmx512m"
mvn -s <settings> -pl agentarts-sdk-core,agentarts-sdk-service test
mvn -s <settings> -pl agentarts-sdk-controlplane test
mvn -s <settings> -pl agentarts-toolkit-cli test
```

| 模块 | 期望 |
| --- | --- |
| `agentarts-sdk-core` | **211 passed**（含 `HostArchTest` 7） |
| `agentarts-sdk-service` | **143 passed** |
| `agentarts-sdk-controlplane` | **57 passed**（含 `SupplementSerializationTest` 43） |
| `agentarts-toolkit-cli` | **153 passed** |

**不要用 `-DforkCount=0` 规避内存问题**：它会让 Mockito javaagent 未挂载，产生 `Could not initialize plugin: MockMaker` 的假错误（service/cli 模块）。若遇 `DOS error/errno=1455 页面文件太小`，应调大页面文件后重跑，而非绕过。

**lint / 类型**：

- `ruff check .` 须用 **lock 锁定版本 0.15.10**。仓库存量有 **315 个错误分布在 52 个文件**，与本次改动文件**零交集**；判定标准是"本次改动文件 0 新增错误"，不是全仓 0 错误。用更高版本 ruff 会得到不同结果，不可比。
- `mypy src` 本机因环境包名问题中止，**未取得结果**，转测时需补。
- CI（`.github/workflows/test.yml`）**只在 main/master/develop 触发**，feature 分支不跑。需向 main 提 PR 才能验证门禁 parity。

## 9.4 只读接口联调

**关键前提（务必遵守）**：**必须在账号下存在至少 1 个运行时、1 个网关、1 个模型提供商、1 个记忆空间的状态下跑**。空账号会让部分反序列化路径根本不执行，得到虚高通过率——本次 Java 首轮扫描 8/10 就是在 0 运行时下跑的，`listCoreRuntimes` 的 UUID 缺陷（U6）因此漏检，有资源后才暴露。

覆盖 10 个查询接口，跨 6 类服务：

| 服务 | 接口 |
| --- | --- |
| runtime | `list_core_runtimes` / `listCoreRuntimes` |
| 代码解释器 | `list_core_code_interpreters` / `listCoreCodeInterpreters` |
| 网关 | `list_core_gateways` / `listCoreGateways` |
| 模型提供商 | `list_custom_model_providers` / `listCustomModelProviders` |
| 模型配额 | `list_model_management_quotas` / `listModelManagementQuotas` |
| 记忆空间 | `list_core_spaces` / `listCoreSpaces` |
| 运维数据集 | `list_ops_datasets` / `listOpsDatasets` |
| 运维分析 | `list_ops_analysis_tasks` / `listOpsAnalysisTasks` |
| 运维评估模型 | `list_ops_evaluation_models` / `listOpsEvaluationModels` |
| 运维过滤选项 | `list_ops_evaluator_filter_options` / `listOpsEvaluatorFilterOptions` |

**`limit` 取值**：用 **10**。`limit=5` 或 `1` 会被服务端拒：`400 APIGW.0106` / `Invalid query parameter: limit, too small`。**这是服务端约束，不是缺陷**，两语言一致。

| 期望 | Python | Java |
| --- | --- | --- |
| 通过数（**有资源状态**） | **9/10** | **7/10**：U3 两个 ops 接口 + U6 `listCoreRuntimes` 失败 |
| 通过数（空账号，**不可作为验收依据**） | 9/10 | 8/10 —— `listCoreRuntimes` 因无 items 而未执行反序列化，**虚高** |
| 失败原因归属 | `limit` 约束（若用 5） | U3、U6，见 9.8 |

**注意区分两条路径**：直接调**原生生成 client** 会暴露 U3/U6 缺陷（上表即此路径）；**CLI 走补充类路径**，`listCoreRuntimes` 与创建/更新响应均已实测可用。验收 CLI 时以补充类路径为准，验收"上游生成包本身是否可用"时以原生路径为准，两者结论不同属预期。

**响应字段易错点**（写断言时注意，两侧不同）：

- 列表总数字段：runtime/gateway/space 用 **`total`**；代码解释器/browser 用 **`total_count`**
- 列表数组字段：runtime/代码解释器用 `items`；gateway 用 `gateways`；模型提供商用 `model_providers`；space 用 `spaces`
- 创建网关返回 **`gateway_id`**，不是 `id`
- space 响应内容在 **`body`** 里
- Java `CoreRunAgentRuntimeBasic` **只有 10 个字段，没有 `status`**；Python 同名模型有 `status`/`is_permission_check`/`platform_version`/`enable_snapshot`。**跨语言断言不可互抄字段清单**

## 9.5 CLI 命令级回归

**命令树 `--help` 逐命令执行**（验证接线、导入、参数解析）：

| 语言 | 命令数 | 期望 |
| --- | --- | --- |
| Python | **60** | 全 exit 0。实测曾 59/60，失败项退出码 `3221225725`（`0xC00000FD` 栈溢出），**不可复现且命令不固定**，属本机资源压力，单独复现 3 次均 exit 0 |
| Java | **43** | **43/43 exit 0** |

**真实执行只读命令**（须取回真实业务数据，不能只看 exit 0）：

- Python：`gateway list`、`custom-model-provider list-providers`、`custom-model-provider list-quotas`、`memory list`、`config list`
- Java：`gateway list-gateways`、`memory list`、`config list`

**迁移前后输出对比**（本次抓出 1 个真实回归的方法，建议沿用）：同一项目目录、同一凭据，分别在**发布版环境**与**本分支环境**跑同一批命令，逐字节 diff。日志时间戳需归一化后再比。

- Python 实测：5 条只读命令业务输出**逐字节一致**
- **destroy 未找到分支的语义两侧本就不同，不要"拉齐"**：Java 打印 `Agent '…' not found (already destroyed).` 且 **exit 0**；Python 打印 `Failed to destroy agent '…'` 且 **exit 1**。各自保持原语义
- Python destroy 未找到时**必须**有告警 `Agent '…' not found, nothing to delete`（迁移曾丢失该告警，已修回，有用例守护）

## 9.6 端到端场景

两语言各跑一遍完整链路，**跑完必须 destroy 并独立复查资源已清零**。

**Python**（官网《快速开始》场景）：

| 步骤 | 期望 |
| --- | --- |
| `agentarts init -n my-agent -t langgraph -r cn-southwest-2` | 四产物齐全：`.agentarts_config.yaml`、`agent.py`、`Dockerfile`、`requirements.txt`；`arch` 自动等于主机架构 |
| 配置 `MODEL_*` 并按官网覆盖 `agent.py` | **必须覆盖 `agent.py`**：init 默认模板读 `OPENAI_*`，只改配置变量名会 500 |
| `agentarts dev` + `GET /ping` | `{"status":"Healthy",...}` |
| 本地 `POST /invocations` | 200，真实模型回复 |
| `agentarts launch` | 构建→推 SWR→创建运行时，状态到 **READY** |
| `agentarts invoke '{"message":"…"}'` | 200，云端真实回复 |
| `agentarts destroy --yes` | SUCCESS |
| 独立查询核实 | **`total: 0`**（先可能为 `DELETING`，需复查至 0） |

**Java**（`basic` 模板是 **Java Maven 工程**，agent 为回声实现、**不调模型**，故无需模型 Key）：

| 步骤 | 期望 |
| --- | --- |
| `agentarts init -n my-agent -t basic -r cn-southwest-2` | 产物：`.agentarts_config.yaml`、`Dockerfile`、`pom.xml`、`src/`；config 中 `arch`/`platform` **等于主机架构** |
| `agentarts deploy -m cloud` | 自动跑 `mvn package` → docker build → 推 SWR → 创建运行时 |
| `agentarts invoke '{"message":"…"}' -m cloud` | 返回 `{"result":"Hello from my-agent: …"}` |
| `agentarts destroy -y` | 成功 |
| 独立查询核实 | `total: 0` |

**invoke payload 的 key 必须是 `message`，不是 `query`**。entrypoint 是 `payload.get("message", "")`（Python）/ `payload.getOrDefault("message","")`（Java）。用错 key 会得到空提示词，模型**随机幻觉**出完全不相关的内容（实测出现过解释英文单词 "surface"、数字网格题、C++ 代码），**看起来像缺陷但不是**。CLI help 里的示例即为 `{"message": "hello"}`。

**模型配置**：SDK 与模板均与模型无关，任何 OpenAI 兼容端点可用。同一模型在不同平台 ID 不同（MaaS `deepseek-v4.1-flash` vs DeepSeek 官方 `deepseek-flash`），照抄会 401 `ModelArts.81003`。以所用平台 `/models` 探测结果为准。

**遗留资源**：`destroy` **只删运行时不删 SWR 镜像**。镜像仓库会留存并可能产生少量存储费用，需单独清理。

## 9.7 补充类专项验证（Java，临时过渡机制）

Java CLI 改造统一用**一种机制**：能用生成类的直接用生成类，生成类承载不了的一律走 `controlplane/supplement/` 下的补充类。**不存在"绑定前过滤配置 Map"的第二种机制**，若在代码中发现此类预过滤即为回退。

每个补充类必须带注释说明：上游尚未修复、因转测临时补充、仍走 `ControlPlaneClient`、**上游修好后删除本类**。

**必须做 JSON 实证，不能只看代码**（用上游真实序列化器 `JsonUtils.toJSON` / `JsonUtils.MAPPER`）：

| 补充类 | 期望 JSON |
| --- | --- |
| `CoreRunInvokeConfigEx` | 含 `"url_match_type":"ACCURATE_MATCH"` |
| `UpdateCoreRunInvokeConfigEx` | 含 `file_transfer_config` 与 `url_match_type` |
| `UpdateCoreRuntimeRequestBodyEx` | 含 `network_config`、`agent_gateway_id` |
| `CoreRunIdentityCreateReqBodyEx`（占位输入） | **`{"authorizer_type":"IAM"}`**，不得出现 `discovery_url` 键 |
| `CoreRunIdentityCreateReqBodyEx`（已配置） | 已配置块**原样保留** |
| `CoreRunOutboundNetworkEx`（占位输入） | **`{"network_mode":"PUBLIC"}`**，无 `vpc_config` |
| `CoreRunOutboundNetworkEx`（vpc_id/subnet_id 齐全） | 保留 `vpc_config` |
| `ListCoreRuntimesResponseEx` | URN 字符串能成功反序列化；**负对照：原生成类对同一 payload 必须抛异常** |

**共用连接池验证**：`ControlPlaneClient.getHcClient()` 必须与 `getSyncClient()` 内部为**同一个 HcClient**，不得新建第二个连接池。

**reqdef 一致性**：`ListCoreRuntimesMeta` / `CoreRuntimeAccessEndpointMeta` 须与上游 `AgentArtsMeta` 对应方法**逐字段一致**（method、uri、每个 query/path 字段的 `LocationType` 与 `FieldExistence`）。

**源配置不被修改**：补充类序列化不得 mutate 传入的配置对象。

## 9.8 已知上游缺陷清单（**不作为本次缺陷提单**）

| 编号 | 位置 | 现象/错误签名 | 影响 |
| --- | --- | --- | --- |
| U1 | `ShowCoreRuntimeResponse.version_detail.invoke_config` | 缺 `access_endpoint`（两语言皆缺） | endpoint 自动发现；已用补充响应类承载 |
| U2 | `create.invoke_config` / `update.invoke_config` | Java create 缺 `url_match_type`；update 缺 `file_transfer_config`、`url_match_type` | 已用补充请求类承载 |
| U3 | `OpsBaseInfo.created_time`、`ListOpsEvaluatorModelsResponseBodyModels.temperature_bottom` | 声明为 string，服务端返回数字。Java 报 `Cannot deserialize current JsonToken (VALUE_NUMBER_INT / VALUE_NUMBER_FLOAT) to string type`，**HTTP 已 200** | Java `listOpsDatasets`、`listOpsEvaluationModels` 失败。**Python 动态类型容忍，故只 Java 失败** |
| U4 | Java 生成包 Browser API | 948 个 model 类中 **0 个 browser 类**、client 中 0 个 browser 方法；Python 有全部 24 个操作 | Java browser 指南只能给方法清单，无可运行示例 |
| U5 | Java `UpdateCoreCodeInterpreterRequestBody` | 缺 `root_ca_certificates`（Python 有） | 不处理 |
| U6 | Java **5 个类**的 `workload_identity_urn`：`CoreRunAgentRuntimeBasic`、`CreateCoreRuntimeResponse`、`UpdateCoreRuntimeResponse`、`ShowCoreRuntimeResponse`、`CoreRunAgentRuntime` | 声明 `java.util.UUID`，服务端返回 URN 字符串。报 `UUID has to be represented by standard 36-char representation` | **账号下存在运行时则 `listCoreRuntimes` 必失败**；创建/更新响应同样失败，导致 deploy 服务端已创建却 exit 1。前三个已由补充类承载；后两个无调用点可达，未处理 |
| — | update 请求体 | `network_config`、`agent_gateway_id` 在上游最新 API 设计中不存在（**create 体有，update 体无**） | 属上游接口约束，非生成缺陷 |

**另需区分的服务端约束（非缺陷）**：`limit=5/1` → `400 APIGW.0106`；`vpc_config` 占位（vpc_id/subnet_id 为 null）→ `子网ID不能为空`；`custom_jwt.discovery_url` 键缺失 → `Discovery URL length must be between 1 and 2048 characters`（显式 null 则跳过）。后两者已由补充类在发送前规避。

**上游发布状态**：AgentArts Java SDK 上游发布因采购费用问题阻断，版本停在 3.1.225，上述缺陷短期无法通过升版本解除。**此信息仅限内部文档，不得出现在租户资料中。**

## 9.9 安全测试

- 构造日志与任何日志中**不得出现 AK/SK 明文**。`ControlPlaneClient` 构造日志只输出 region/endpoint/timeout/retry/ssl/**凭据类型名**/生成包版本。已有用例守护（Java `constructionLogOmitsCredentials`、Python 对应断言）
- **默认 TLS 校验开启**：Java `ignoreSslVerification=false`、Python `verify_ssl=True`；Python 支持 True/False/CA 证书路径三态
- 异常语义：缺 AK/SK 断言凭据异常；非法 endpoint 断言 SDK 异常；凭据 provider 异常不得被吞
- Java `retryTimes` 边界：**-1 与 31 拒绝，0 与 30 接受**；`withRetry` 仅对 `ConnectionException` 重试
- 服务器上若落盘凭据文件须 600 权限；**模型 Key 在 `.agentarts_config.yaml` 中是明文存储**，测试结束应轮换并清理

**日志专项（对应 6.1.5 的 L1/L2/L3）**：

| 验证点 | 做法 | 期望 |
| --- | --- | --- |
| L2 失败分类 | 把 `AGENTARTS_CONTROL_ENDPOINT` 指向 `https://127.0.0.1:9`（连接拒绝）与一个非法域名，各跑一次 `destroy` | 出现 WARN + ERROR，含 `operation=`、`endpoint=`、`classification=connection`、`timeoutSeconds=`、`retryTimes=`；非法域名组为 `HostUnreachableException` |
| L2 服务端错误 | 触发一次 4xx（如 `limit=5`） | ERROR 含 httpStatus 与 requestId，**不含响应 body 与 errorMsg 文本** |
| L1 重试 | CLI 未暴露 retry 开关、默认 0，**真实云端不会触发**；以单测为证据 | retryTimes=2/1 → 2 次尝试后成功；=0 → 恰好 1 次 |
| L3 Python 摘要 | 跑一次已迁移的 `destroy` | 出现 `ControlPlane request: method=… path=… status=… request_id=… duration_ms=…`，**path 不含 query** |
| 不重复造轮子 | 检查 Java 日志 | 请求摘要来自上游 `HuaweiCloud-SDK-Access`、重试来自上游 `SyncInvoker`，SDK 侧不重复输出 |
| CLI 输出不变 | 对比走 façade 的命令（如 `gateway list`） | 输出与改造前完全一致；已迁移命令仅多日志行，业务文本与退出码不变 |

## 9.10 判定标准

**通过条件**：9.3 全部单测达标且本次改动文件 0 新增 lint 错误；9.4 只读接口在**有资源**状态下达到期望通过数（失败项须能对应到 9.8 的具体编号）；9.5 命令树与真实执行达标、输出对比无业务差异；9.6 两语言端到端跑通且资源清零；9.7 JSON 实证全部符合；9.9 安全项全通过。

**回归红线**：CLI 对外命令参数与 stdout 不得变化；存量 façade 方法签名与返回类型不得变化；数据面行为不得变化；不得引入第二种上游缺口处理机制。
