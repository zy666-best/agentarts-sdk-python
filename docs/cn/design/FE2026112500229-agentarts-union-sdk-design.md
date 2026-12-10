# 1需求分析

## 1.1需求背景

> AgentArts SDK 当前在控制面自行实现了大量请求组装、签名与响应解析逻辑，新增一个管理面 OpenAPI 需要同步编写调用方法、参数映射与返回拆包，维护成本随接口数量线性增长。
> 
> 
> 
> 本特性要求 SDK 尽可能复用 unionSDK（huaweicloud-sdk 生成包）已经封装好的请求/响应类与 client 调用方法。
> 
> 目标是使"新增管理面 OpenAPI SDK代码"退化为"升级依赖版本号"这一单一动作，同时保证存量对外接口与数据面能力完全兼容。
> 
> 
> 
> 需求来源为 Agent 平台会战 Agent 托管纵队的内部工程优化。
> 
> 需求价值在于降低管理面接口的长期维护成本、消除手写包装类与上游unionSDK生成类之间的偏差，并让用户能够第一时间使用上游新发布的管理面API。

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
| | 是否涉及依赖服务版本配套 | Y | 需与上游unionSDK生成包版本配套 |
| | 是否涉及数据库表结构变化 | N | 无数据库 |
| | 是否涉及API接口兼容 | Y | 存量管理面API方法签名必须保持不变 |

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
| 暴露形态 | 统一门面 + 资源访问器（`model`/`mcp`/`memory_store`/`knowledge_base`/`skills`） | raw 通道直出生成 client + 存量 façade管理面和数据面接口 |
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
 - 建议：如无必要不修改。本特性已分别暴露同步 `getSyncClient()` 与异步 `getAsyncClient()`，客户按需选择，已覆盖两种场景；统一异步优先门面属较大重构，留待后续评估。

**结论**：

1. 阿里云同样以**生成 OpenAPI SDK 作为控制面底座**，与本次"raw 通道复用生成 client"方向一致，验证了方案的行业通用性。
2. 阿里在 raw 之上多了一层**资源名解析**与**统一异步门面**，可作为后续的一种演进参考，但是改造成本和维护成本比较大，且比较依赖资源模型抽象。

## 1.4 对现有功能影响分析

| 现有能力 | 影响 | 说明 |
| --- | --- | --- |
| 控制面 façade 方法 | 无影响 | 签名、重载、返回类型、异常类型保持不变 |
| 数据面传输 | 无影响 | 独立一套http调用栈和方法封装 |
| `BaseHTTPClient` / `http_client.py` | 无影响 | 继续提供给数据面用 |

## 1.5 架构影响分析

结论：本特性影响 SDK 的模块组成与依赖版本，不改变系统架构元素、部署形态与数据面拓扑。

- 架构元素：新增 Java 模块 `agentarts-sdk-controlplane` 与 Python 模块 `control_plane_client.py`，均为库内组件。
- 系统约束：管理面调用依赖上游unionSDK生成包版本与 AgentArts 管理面 OpenAPI 可用性。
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
| 场景兼容 | 是否涉及平台/租户场景兼容？ | Y | 新的raw unionSDK通道与存量管理面接口并存，保证互不干扰 |

兼容性约束：存量公开方法签名、重载、返回类型、异常类型一字不改；raw 通道为新增而非替换；依赖升版需通过存量回归。

**兼容性分析结论**：

- **存量管理面 façade方法**：方法签名、重载、返回类型、异常类型保持不变，属源码与二进制兼容；存量调用点无需改动。
- **raw 通道**：新增而非替换，不改变现有调用路径；raw 随上游生成包版本演进，新增管理面 API 仅升版本即可用。
- **版本演进策略**：façade存量管理面接口最好冻结并设定下线计划；管理面的接口破坏性变更不在存量接口继续打补丁，统一走unionSDK发布通道，agentArts SDK直接具备调用能力。

### 1.5.3 技术选型

| 选型项 | 结论 | 依据 |
| --- | --- | --- |
| 请求/响应模型与 client | 复用 huaweicloud-sdk 生成包 | 零手写、随上游演进 |
| HTTP 与签名 | 复用 huaweicloud-sdk-core | 统一 SDK-HMAC-SHA256 |
| 凭据链 | 复用既有 `CredentialProviders` / `create_credential` | 与存量行为一致 |

 

未引入新的开源或三方组件，不涉及模型与 MCP 工具选型。

### 1.5.4 其他架构影响分析

- CLI：`agentarts-toolkit-cli` 的管理面调用集中在`Runtime_client`，涉及 deploy、launch、invoke、exec-command、upload-files、download-files、start-session、stop-session等命令。**迁移范围仅限管理面相关CLI命令。**镜像构建推送、本地 dev、数据面调用不在改造范围内，保持原实现。CLI 对外命令参数与 stdout 输出不变，**开发者无感知**；内部同样需改为直调上游huaweiCloud SDK并进行回归测试。

## 1.6 名词解析

| 名词 | 解释 |
| --- | --- |
| unionSDK | huaweicloud-sdk 系列生成包，按服务生成 client 与 model |
| raw 通道 | 直接暴露上游unionSDK生成的 AgentArtsSyncClient、AgentArtsAsyncClient 的调用通道，不做命名与返回形态转换 |
| façade 通道 | AgentArts SDK 自己实现的一套API封装代码和http调用栈，保持历史命名、扁平参数与返回形态 |
| V11 | 华为云 API 签名算法版本（签名版本 11，使用 AK/SK 做 HMAC-SHA256 派生签名），数据面请求按其计算签名 |
| SSE | Server-Sent Events，服务端单向流式推送协议，用于流式返回模型输出 |
| NDJSON | Newline Delimited JSON，每行一个独立 JSON 对象的流式格式，便于逐条解析 |
| WS | WebSocket，全双工长连接协议，用于双向实时交互 |

# 2方案设计

## 2.1 约束
### 2.1.1 设计约束
- 依赖约束：控制面 raw 通道依赖 `huaweicloud-sdk-agentarts` 生成包与 `huaweicloud-sdk-core`。
- 版本约束：Java 使用单一变量 `huaweicloud-sdk.version`；Python依赖统一版本下限。
- 边界约束：数据面接口、存量管理面接口、数据面CLI不在改动范围内。
- 网络约束：endpoint 默认由 region 推导，可通过 `AGENTARTS_CONTROL_ENDPOINT` 覆盖。
- 依赖一致性约束：Java root POM 的 `huaweicloud-sdk.version` 需与 BOM内的版本和依赖一致。**BOM 是集中管理依赖版本的物料清单，使用方引入 BOM 后按其中版本解析依赖**；二者不一致会导致使用方拉到旧版本、缺失 controlplane 依赖，出现编译失败或 `NoClassDefFoundError`。因此发布前必须统一 BOM 版本并登记，避免使用方版本漂移。

### 2.1.2 租户功能约束/依赖
| 功能约束维度 | 目的 | 考虑维度 | 是否涉及 | 约束描述 |
| --- | --- | --- | --- | --- |
| 购买选型阶段须知 | 购买选型说明 | 规格支持情况 | N | SDK 无购买规格 |
| | | 命名限制 | N | 无资源命名规则 |
| | | 安全限制 | Y | 需具备管理面 OpenAPI 调用权限 |
| 运维和使用须知 | 使用维护信息 | 与传统方案差异 | Y | raw 通道直接返回上游unionSDK生成包的类型（如 `ListCoreRuntimesResponse`），不做字段重命名或结构归一化；字段形态随上游生成包版本演进 |
| | | 告警与运维指标差异 | N | SDK 无告警 |
| | | 使用建议 | Y | **优先推荐 raw uninonSDK通道**（直接构造生成 Request 调用生成 client）；façade 通道仅作为存量管理面 API 的兼容层，计划在后续版本下线 |
| 数据迁移和业务上云 | 迁移方案 | 与原有系统对接约束 | N | 无数据迁移 |
| 兼容性 | 版本兼容说明 | 兼容性说明 | Y | 存量管理面方法不再更新，raw 通道开放的uninonSDK 管理面接口随上游演进 |
| 配额类限制 | 配额说明 | 资源配额说明 | N | SDK 无配额 |

## 2.2 整体方案设计
### 2.2.1 首选方案设计
**调用现状（AS IS）**：

- 管理面：由 SDK 自研 façade 方法（如 `createAgent` / `create_agent`）封装，方法名、扁平参数与 dict/POJO 返回均由 SDK 自行维护；每新增一个管理面 API，需在SDK中新增包装与参数映射。
- 数据面：由自研 `BaseHTTPClient` / `http_client.py` 承载（V11 签名、SSE/NDJSON/WS、4 类 endpoint），本次不改动。
- 生成包：上游 `huaweicloud-sdk-agentarts` 已包含全部管理面方法，但此前未被 SDK 直接暴露。

**目标设计（TO BE）**：

- 控制面新增 raw 通道：直接暴露上游uninonSDK生成 client，新增 API 随依赖版本自动可用，零手写包装。
- façade 管理面接口保留为存量兼容层，后续版本下线；文档明确 raw通道 为主推。
- 数据面保持自研栈不变。

**以"新增查询运行时列表 API"为例说明开发量差异**：

- **改造前（AS IS）**：需在 façade层 `RuntimeClient` 新增方法，并自定义请求/响应 DTO 与解析逻辑，约 3 处改动：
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

- **改造后（TO BE）**：SDK 侧**零改动**，仅升级 `huaweicloud-sdk.version`，业务方直接用生成 Request 调用生成 client，同时补充文档：

```java
ControlPlaneClient cp = new ControlPlaneClient("cn-southwest-2");
ListCoreRuntimesResponse resp = cp.getSyncClient()
        .listCoreRuntimes(new ListCoreRuntimesRequest().withLimit(10));
```

Python 同理。

整体采用双通道架构：

- façade 通道：存量高层方法，保持命名、参数、返回与异常不变；作为兼容层，计划在后续版本下线。
- raw 通道：新增 `ControlPlaneClient`，直接持有并暴露上游生成的同步/异步 client。**raw 通道覆盖上游生成包的全部管理面 API（是 façade 存量方法的超集）**，因为生成包本身包含所有管理面 OpenAPI，存量 façade 的每个方法在生成 client 中都有对应方法。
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
| 仅复用uninonSDK的model + region | 传输保留自研 | 改动小 | 新增 API 仍需手写包装，未达成成本最小 |
| 全量复用model + region + client 并保持对外的façade层接口形态，内部自己实现unionSDK到façade层接口的转换 | 内部全部改走生成 client | 彻底统一 | 需为每个 API 的调用方法和参数做映射、响应拆包 |
| 动态代理自动 façade | 运行时生成包装 | 免手写 | 仍需配置映射，无法免除响应归一化 |
| 双通道（首选） | 新增 raw 通道，façade 存量不动 | 新增 API 零手写、存量零回归 | 存在两套调用形态，需文档说明 |

### 2.2.3 方案决策
采用双通道方案。决策理由：

- 零手写的充分条件是接受生成 client 的 API 形态，raw 通道直接满足该条件。
- façade 保持存量可快速交付，且存量回归零风险。
- 数据面自研栈与生成 client 可共存，identity 模块已验证该模式，但其管理面改造不彻底，采用的是内部替换为unionSDK，对外仍然使用独立的包装层的形式，仍需要对API的入参进行映射、组装。

后果：SDK 同时存在两种调用形态，资料中需明确 **raw 为主推、façade 为兼容，使用文档需要同步更新**

## 2.3 详细方案设计

本特性拆分为四个子特性：

- SF-1：Python 管理面 raw 通道改造
- SF-2：Java 管理面 raw 通道改造
- SF-3：多仓依赖版本与模块注册
- SF-4：CLI 管理面调用改造

### 2.3.1功能原理

_**整体原理：`ControlPlaneClient` 一次性装配 region、endpoint、凭据、SSL 与超时，随后构建上游生成 client 并对外暴露。 用户直接以生成 Request 调用生成方法，签名、序列化、反序列化全部由上游 SDK 完成。**_

```mermaid
flowchart TB
  A["读取 region"] --> B["解析管理面 endpoint"]
  B --> C["加载凭据"]
  C --> D["构造 HttpConfig"]
  D --> E["ClientBuilder 构建 sync/async client"]
  E --> F["暴露 getSyncClient / sync_client"]
  F --> G["用户调用生成方法"]
  G --> H["上游签名与 HTTP 调用"]
  H --> I["生成 Response 返回用户"]
```

#### SF-1 Python 管理面 raw 通道改造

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

#### SF-2 Java 管理面 raw 通道改造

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
2. root `pom.xml` 将 `huaweicloud-sdk.version` 统一设置最新版本。 同时在 `dependencyManagement` 声明 `huaweicloud-sdk-agentarts` 与 `huaweicloud-sdk-core`。
3. `agentarts-sdk-controlplane/pom.xml` 依赖 `agentarts-sdk-service`、`huaweicloud-sdk-agentarts`、`huaweicloud-sdk-core`。 版本由父 POM 统一管理。
4. `agentarts-sdk-bom/pom.xml` 在 `dependencyManagement` 中登记 `agentarts-sdk-controlplane`，供使用方统一引入。
5. Python `pyproject.toml` 新增 `huaweicloudsdkagentarts>=最新版本` 与显式 `huaweicloudsdkcore>=最新版本`。

```mermaid
flowchart LR
  ROOT["root pom.xml<br/>modules + version 3.1.225"] --> MOD["agentarts-sdk-controlplane/pom.xml"]
  ROOT --> BOM["agentarts-sdk-bom/pom.xml<br/>登记 controlplane"]
  MOD --> DEP["huaweicloud-sdk-agentarts<br/>huaweicloud-sdk-core"]
  PY["pyproject.toml<br/>>=3.1.223"] --> LOCK["uv.lock"]
  PY --> INIT["service/__init__.py 导出"]
  LOCK --> PKG["安装 3.1.224"]
```

#### SF-4 CLI 管理面调用改造

现状：CLI 的管理面调用集中在 `RuntimeClient`，涉及 `RuntimeCommand`、`DeployOperation`、`DestroyOperation`、`InvokeOperation`、`RuntimeResolver`；`SWRServiceClient` 负责镜像构建推送，`LocalRuntimeClient`/`invokeAgentRaw` 负责本地/数据面调用。

目标：将上述管理面调用的API迁移到 raw 通道（`ControlPlaneClient` + 生成 client），CLI 对外命令参数与 stdout 输出保持不变，开发者无感知。

不在范围：SWR 镜像、`LocalRuntimeClient` 本地 dev、`invokeAgentRaw` 数据面。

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

调用代码示例：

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

调用代码示例：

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
| | 数通传输可靠性 | 是 | 依赖上游 unionSDK 的 HTTP 重试与连接复用 |
| | 误删除或恶意删除找回 | 否 | 无数据 |
| 系统可靠性 | 全局影响系统命令 | 否 | 不执行系统命令 |
| | 系统底层/内核技术引用 | 否 | 无 |
| | 自动化处置功能 | 否 | 无 |
| 故障管理 | 故障监控 | 否 | SDK 无监控上报 |
| | 故障隔离 | 是 | 管理面异常不影响数据面调用链 |
| | 故障恢复 | 是 | 无状态，进程重启即恢复 |
| 无单点架构 | 节点冗余 | 否 | 客户端库无节点 |
| | 容灾 1.2 | 否 | 无状态 |
| | 跨 AZ | 否 | 无部署形态 |
| | 跨 Region | 否 | 单 region 调用 |

可靠性要点：管理面 raw 通道与数据面自研栈相互隔离，管理面异常不阻断数据面；客户端无状态，故障恢复依赖进程重启；超时、重试、连接池由上游 `huaweicloud-sdk-core` 统一承载。

## 3.1 可靠性设计点

本特性为无状态客户端 SDK，可靠性设计点如下：

| 设计点 | 已实现方式 |
| --- | --- |
| 超时与重试 | 管理面超时由生成 client 承载：**Java/Python 均默认 30s**（Java 已显式 `setConnectionTimeout(30)`/`setReadTimeout(30)`）；重试默认 0、可配置（Java 0~30，通过 `*Invoker` + `withRetry`；Python 0~10，通过 `retry_times`）；数据面由自研栈自身超时控制。 |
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

性能设计要点：

- 上游生成 client（`AgentArtsClient` / `AgentArtsAsyncClient`，由 huaweicloud-sdk 生成包提供）复用底层http连接池，避免重复建连。
- `HttpConfig.timeout` 可配置，防止长时间阻塞。
- 管理面调用与数据面调用相互独立，不共享请求链路。
- 依赖升级不改变存量调用路径，存量管理面接口调用性能不变。

# 6可服务性设计

## 6.1 日志与定位

### 6.1.1 现状
 

| 位置 | 日志现状 |
| --- | --- |
| `unionSDK agentarts`（Java/Python） | 无日志（无 Logger/logger 引用），调用全部经 core 发出 |
| HuaweiCloud core（Java） | **有访问日志**：`HcClient.printAccessLog`经 `HuaweiCloud-SDK-Access` 以 INFO 输出 method/URL/status/content-length/`X-Request-Id`/耗时 ms；**有重试日志**：`SyncInvoker` INFO 输出第几次重试、延迟、上限；另有解析/凭据/DNS 重试日志 |
| HuaweiCloud core（Python） | **访问日志已实现但默认静默**：`http_handler.default_response_handler` 以 INFO 输出 method/url/status/content-length/elapsed/`X-Request-Id`，格式与 Java 一致；但 logger 名为 `HuaweiCloud-SDK-<client></client>`、`propagate=False` 且不加 handler，**只有调用 `with_stream_log`/`with_file_log` 才可见**。另有 `exception_handler` 以 ERROR 区分 SslHandShake / HostUnreachable / Connection 并输出 RetryError 终态 |
| AgentArts SDK 业务模块 | runtime/identity/gateway/memory/tools/CLI 有业务日志 |

### 6.1.2 需补充的观测日志
 
 | 编号 | 日志 | 内容 | 时机/级别 |
 | --- | --- | --- | --- |
 | L1 | 构造日志 | 新增打印region、endpoint、timeout、retryTimes、SSL 模式、凭据来源类型（不打 AK/SK）、生成包版本 | 构造完成时 INFO |
 | L2 | 关键失败打印 | 操作名、endpoint、失败类型（timeout/ssl/connection/service-side）、配置的超时与重试值；服务端错误附 httpStatus 与 requestId | 超时/连接/SSL WARN + 最终失败 ERROR；服务端 ERROR |
 | L3 | Python 请求摘要可见 | 上游已实现但默认静默（见 6.1.1）。经 `HttpHandler.add_response_handler` 输出一行：method、**path（不含 query）**、status、requestId、耗时，走 SDK 自身 logger | INFO |
 
### 6.1.3 脱敏与日志级别
 
 - **禁止打印**：AK/SK、`Authorization`、token、含敏感字段的 request/response body。
 - **级别约定**：构造 INFO；请求摘要 INFO（与 Java 上游 `HuaweiCloud-SDK-Access` 同级）；重试沿用上游级别（Java INFO、Python ERROR 终态）；超时/连接失败 WARN；最终失败 ERROR。
 
 - **实现**：Java 用 SLF4J（与现有模块一致）；Python 用 `logging.getLogger(__name__)`。
### 6.1.4 定位手段
 
 - SDK 不主动打印凭据；调用失败时抛出上游异常，包含 HTTP 状态码与请求 ID。
 
 - 用户可通过 `getEndpoint()` / `region` 确认生效 endpoint 与 region，辅助定位配置问题。
 
 - **请求级定位**：Java 上游unionSDK `HuaweiCloud-SDK-Access` 每次调用输出 method/URL/status/requestId/耗时；L3 落地后 Python 侧对等。凭 requestId 可向服务端追溯。
 
 - **失败分类定位**：L2 落地后，超时/连接/SSL/服务端错误在日志中直接可辨，并附 endpoint 与生效的 timeout/retryTimes，无需翻堆栈即可判断是配置问题还是网络/服务端问题。
 
 - **重试可观测**：L1 落地后，配置的 `retryTimes` 真正生效，上游输出第几次重试与延迟，可区分"一次即失败"与"重试耗尽"。
 

## 6.2 升级与回退

- Java 通过 BOM 统一版本，升级仅需调整 `huaweicloud-sdk.version`。
- Python 通过 `pyproject.toml` 版本约束升级，`uv.lock` 锁定开发实际版本。
- 回退时降低依赖版本即可；raw 通道为新增能力，不影响存量方法，理论上无需回退。
- 建议发布前核对 BOM 与 root POM 版本属性一致，并登记 `huaweicloud-sdk-agentarts`。

## 6.3 版本兼容与演进策略

1. **raw 跟随上游生成包**：raw 通道不手写包装，新增管理面 API 仅需升级生成包版本即可用；破坏性变更由生成包版本承载。
2. **façade 冻结与下线**：façade 作为兼容层冻结在当前 API，仅接受安全/严重缺陷修复；破坏性变更不在 façade 上打补丁，对原有facade类的老接口封装代码，在文档中说明下线日期日期，保留旧版本tag。

# 7资料设计

## 7.1租户侧资料

租户侧资料支撑租户了解、使用云服务功能，主要基于服务的Console和API开发，发布在公有云帮助中心，全公开。当服务特性新增或者变更，并且该特性对租户可见或可感知时，需要同步刷新租户侧配套的资料。

当前需求是否涉及租户侧资料刷新：Y

本次agentArts 运行时SDK资料会进行大版本改动，以下为新版SDK资料内可能会涉及的改动，供参考

| 文件 | 变更 |
| --- | --- |
| `迁移已有应用.md` | 末尾新增「管理面调用迁移（新增）」小节，给出 `ControlPlaneClient` 示例 |
| `快速开始-1.md` | Code Interpreter 创建处新增 `create_core_code_interpreter` 示例，保留原 `create_code_interpreter` |
| `快速开始-3.md` | Gateway 查询处新增 `list_core_gateways` 示例，保留原 `GatewayClient.list_gateways` |
| `Memory-SDK-快速开始.md` | Space 创建处新增 `create_core_space` 示例，保留原 `MemoryClient.create_space` |
| `Space-Session-与记忆操作.md` | Space 创建处新增 `create_core_space` 示例，保留原 `create_space` |
| `RuntimeClient-管理-Runtime-与调用.md` | Runtime 创建处新增 `create_core_runtime` 示例，保留原 `RuntimeClient.create_agent` |
| `Gateway-与-Target-管理.md` | Gateway 创建处新增 `create_core_gateway` 示例，保留原 `create_gateway` |

每个插入点都标注「**推荐使用新调用方式（管理面）**」，并保留「**原调用方式（暂时保留）**」，引导用户切换。

## 7.2管理员侧资料

管理员侧资料支撑运维工程师安装、升级、维护云服务，主要基于服务后台软件版本开发，发布在华为云Support/SupportE网站，华为云工程师或者设备用户可用。当服务特性新增或者变更，并且该特性涉及后台管理员操作变更时，需要同步修改管理员侧配套的资料。

当前需求是否涉及管理员侧资料刷新：N

本特性为 SDK 库内能力，无后台安装、运维、监控、告警等管理员操作变更。

## 7.3其他资料

涉及以下资料：

- **GitHub README**：在 `agentarts-sdk-java` / `agentarts-sdk-python` 仓的 README 增加管理面 raw 通道的简介与快速示例。
- ****GitHub代码仓内开发指南等文档修改（docs\\cn**\\sdk\_user\_guide******）****： 
 `**management_plane_migration.md**`：管理面 API 调用方式变更说明 + 原有的client定位（新增） 
 `**management_plane_api_extension.md**`：如何新增和调用管理面 API（新增） 
 `**tools_user_guide.md**`：Tools 使用指导（`**CodeInterpreter**` 为数据面客户端） 
 `**gateway_user_guide.md**`：Gateway 使用指导（`**GatewayClient**` 为管理面旧封装） 
 `**memory_user_guide.md**`：Memory 使用指导（`**MemoryClient**` 为数据面客户端） 
 `**model_provider_user_guide.md**`：模型管理使用指导（`**CustomModelProviderClient**` 为管理面旧封装） 
 `**runtime_user_guide.md**`：Runtime 使用指南（`**RuntimeClient**` 为数据面客户端） 
 `**browser_user_guide.md**`：Browser 使用指南（`**Browser**` 为数据面客户端）

# 8Story/Task任务列表

按交付物合并为 **2 个 US**：代码开发 1 个、资料撰写 1 个。开发任务拆分为独立 Task 列表。

| 编号 | 类型 | 标题 | 所属仓库 | 依赖 |
| --- | --- | --- | --- | --- |
| US-CODE | Story | AgentArts SDK 管理面 raw 通道代码开发（Java/Python） | 多仓 | 无 |
| US-DOC | Story | AgentArts SDK 管理面 raw 通道资料撰写 | 资料 | US-CODE |

## 开发任务（Task）

| 编号 | Task | 所属仓库 | 依赖 |
| --- | --- | --- | --- |
| T1 | Python `ControlPlaneClient` 与导出 | agentarts-sdk-python | 无 |
| T2 | Python 依赖升版与 lock 刷新 | agentarts-sdk-python | T1 |
| T3 | Java `agentarts-sdk-controlplane` 模块与 `ControlPlaneClient` | agentarts-sdk-java | 无 |
| T4 | Java root POM 与 BOM 注册及版本升级 | agentarts-sdk-java | T3 |
| T5 | Node.js 管理面 raw 通道（12月15号后才能开发） | Node.js 仓 | 无 |
| T6 | 存量回归与只读接口蓝区调用验证 | 多仓 | T2、T4、T5 |
| T7 | 资料撰写 | 资料 | T1、T3、T5 |
| T8 | CLI 管理面调用迁移到 raw 通道 | agentarts-sdk-java、python | T3 |

# 9测试建议

功能测试：

- Java/Python 分别以 `cn-southwest-2` 构造 `ControlPlaneClient`，调通11月之后新增的管理面只读接口。
- CLI参考官网文档，准备服务器资源，进行云上端到端部署验证。
 

异常测试：构造超时、重试、连接失败等异常，通过指向坏endpoint可达成。

兼容性测试：

- 存量管理面只读接口回归验证；
- 数据面接口抽验；
 
- CLI本地验证；
 

安全测试：

- 日志中不出现 AK/SK 明文。
