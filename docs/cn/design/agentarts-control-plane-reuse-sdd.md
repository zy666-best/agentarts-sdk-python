# AgentArts SDK 控制面复用 unionSDK · 技术方案设计与实施总结

| 项 | 值 |
| --- | --- |
| 文档版本 | **V3.0（阶段一已交付）** |
| 日期 | 2026-12-01 |
| 方案 | 双通道：raw 通道复用生成 client；façade 保持存量；数据面自研不变 |
| 交付范围 | agentarts-sdk-python、agentarts-sdk-java 控制面 raw 通道 |
| 架构图 | [agentarts-control-plane-reuse-blueprint.html](./agentarts-control-plane-reuse-blueprint.html) |
| 提交 | Python `e0524c6` / Java `8574b58`，均已推送至个人 fork |

---

## 1. 需求与决策

### 1.1 架构师目标

1. AgentArts SDK 尽可能复用 unionSDK（huaweicloud-sdk 生成包）封装好的请求/响应类与 client 调用方法，不再自己实现。
2. **以后新增管理面 OpenAPI 时，改动与维护成本最小**。
3. 控制面与数据面分开：数据面接口仍由 AgentArts SDK 自行实现。
4. 对外 SDK 使用保持兼容，不做破坏性变更。
5. 若工作量过大（含自测两周不可完成），退回"只复用请求/响应类"的轻量方案。

### 1.2 方案演进与取舍

| 版本 | 方案 | 结论 |
| --- | --- | --- |
| V1.0 | 只复用 model + region，传输保留自研 | 新增 API 仍需 OPS 一行 + 3 行包装，未达成"成本最小"的极致 |
| — | 全量替换控制面 client 并保持 façade 形态 | **否决**：57–97 人天，两周不可行；JS 无 npm 包；且"只升版本号即无损替换"在保留自有命名/扁平参数/dict 返回的前提下不成立 |
| **V2.0/V3.0** | **双通道**：新增 raw 通道直出生成 client；façade 存量不动 | **采纳并交付**：新增 API 零手写，存量零回归，两周内可完成 |

关键论证：保留 agentarts 自有方法名、扁平参数与 dict/POJO 返回，就必须为每个 API 提供"名字映射 + 参数别名 + 响应拆包"三份配置，动态代理也无法免除。**零手写的唯一充分条件是接受生成 client 的 API 形态**，即 raw 通道。仓内 identity 模块虽已用生成 client，仍手写了 62 处委托，即为反证。

### 1.3 明确不做

- 不依赖 `all`/union 聚合包（Java 侧聚合 204 个服务依赖）
- 不建契约抽取与漂移门禁（raw 通道天然跟随生成包，无需 OPS 表）
- 不做动态代理自动 façade
- 不改数据面、不改 `BaseHTTPClient`
- 不删除或替换任何现有公开方法

---

## 2. 改造前现状（事实基线）

| 事实 | 数据 |
| --- | --- |
| 控制面手写调用点 | Java 30 / Python 72 / JS 53 |
| 控制面与数据面共用底座 | `BaseHttpClient` 934 行 / `http_client.py` 522 行 / `http-client.ts` 569 行 |
| 签名分发 | 同一处按 `SignMode` 分支（BaseHttpClient.java:721、http_client.py:353、http-client.ts:323） |
| 参数组装层 | Python `create_agent` 14 个扁平参数 + `**extra`，含 14 条别名重命名（runtime_client.py:307、:350-377） |
| 生成包规模 | 248 个控制面方法 / 948 model；`/v1/ops/*` 130+ 接口 |
| `/v1/ops/*` 包装情况 | Python、Java 源码中**零命中**，完全未包装 |
| 依赖版本 | Java 3.1.207 / Python 3.1.197 / JS 3.1.222（分散三处） |
| 已有先例 | identity 模块已用生成 client；Java `IdentityServiceClient` 更彻底，含 raw getter |

---

## 3. 方案设计

### 3.1 双通道定义

- **façade 通道（存量）**：`create_agent(name, ...)` / `createAgent(CreateAgentRequest)` 等高层方法，签名、返回形态、异常类型完全不变。
- **raw 通道（新增）**：公开生成 client 本体与生成 Request/Response 类型，用户直接构造请求体、直接调用生成方法。**上游新增 API 随依赖版本自动可用，无需任何包装代码。**

### 3.2 架构

```mermaid
flowchart TB
  U["用户 / CLI / 上层业务"]
  subgraph CP["控制面"]
    F["façade 通道（存量，零变更）<br/>自有命名 · dict / AgentInfo 返回"]
    R["raw 通道（新增）<br/>getSyncClient / getAsyncClient<br/>sync_client / async_client"]
    G["生成 client<br/>AgentArtsClient / AgentArtsAsyncClient<br/>SDK-HMAC-SHA256"]
    F --> G
    R --> G
  end
  subgraph DP["数据面（零改动）"]
    B["BaseHTTPClient 自研栈<br/>V11 / SSE / NDJSON / WS"]
  end
  U --> F
  U --> R
  U --> B
  G --> API["AgentArts 管理面 OpenAPI"]
  B --> DATA["数据面 endpoint ×4"]
```

阶段一仅新增 raw 通道；façade 内部仍走原自研 HTTP，阶段二再改为委托生成 client。

### 3.3 新增管理面 OpenAPI 的流程

```mermaid
flowchart LR
  V["改 1 个版本号"] --> P["生成包携带新方法与类型"] --> D["完成 · 零代码改动<br/>raw 通道立即可用"]
  D -.可选.-> W["若需 ergonomic 命名<br/>再加薄包装"]
```

### 3.4 设计依据：仓内 identity 先例

| 能力 | Java identity | Python identity |
| --- | --- | --- |
| 传输用生成 client | IdentityServiceClient.java:88 | identity_client.py:196 |
| 同步 + 异步双 client | :32-33 | 部分 |
| ClientBuilder 构建 | :62-72 | :141 |
| 自定义 endpoint | :58 / :65 | :126 |
| SSL 配置 | :55-56 | :129-131 |
| **raw client 公开** | **:377 getSyncClient / :381 getAsyncClient** | :110 可注入 |
| 包装成本 | 1 行/方法（62 处纯委托） | 约 10 行/方法 |

Java 控制面因此可直接照抄 `IdentityServiceClient` 的类结构，设计风险极低。

---

## 4. 实施内容（已交付）

### 4.1 Python

新增 `src/agentarts/sdk/service/control_plane_client.py`：

- `ControlPlaneClient(region=None, *, verify_ssl=True, timeout=30.0, endpoint=None, sync_client=None, async_client=None)`
- 暴露 **`.sync_client` / `.async_client`**（命名决策：`async` 是 Python 关键字，故用 `_client` 后缀，与 Java getter 语义对齐）
- 复用既有基础设施：`get_control_plane_endpoint()`（支持 `AGENTARTS_CONTROL_ENDPOINT` 覆盖）、`create_credential()` 凭据链、`build_user_agent()`
- 配置映射：`verify_ssl: bool|str` → `ignore_ssl_verification` 或 `ssl_ca_cert`；`timeout` → `HttpConfig.timeout`
- 支持注入已建 client（便于测试与复用）
- 在 `service/__init__.py` 导出

依赖：`pyproject.toml` 新增 `huaweicloudsdkagentarts`、显式 `huaweicloudsdkcore`，huaweicloud 全族统一 `>=3.1.223`；`uv.lock` 同步刷新。

### 4.2 Java

新增模块 **`agentarts-sdk-controlplane`**，含 `ControlPlaneClient`：

- 持有 `AgentArtsClient syncClient` + `AgentArtsAsyncClient asyncClient`
- 经 `new ClientBuilder<>(AgentArtsClient::new).withCredential(...).withHttpConfig(...).withEndpoint(...).build()` 构建
- endpoint 取 `Constants.getControlPlaneEndpoint(region)`（支持环境变量覆盖）；凭据走 `CredentialProviders.defaultBasicProvider()` / `resolveBasic()`
- 公开 **`getSyncClient()` / `getAsyncClient()`**（沿用 identity 同名），另提供 `getRegion()` / `getEndpoint()`
- 四个构造重载：无参 / region / region+SSL / region+SSL+credentialProvider

注册点：root `pom.xml` 的 `<modules>` 与 `dependencyManagement`、`agentarts-sdk-bom/pom.xml`。

### 4.3 依赖与版本

| 语言 | 改造前 | 交付版本 | 说明 |
| --- | --- | --- | --- |
| Java | 3.1.207 | **3.1.225** | Maven 最新；单一变量 `huaweicloud-sdk.version` |
| Python | 3.1.197 | **3.1.224** | PyPI 最新；全族一致，lock 与 pyproject 恢复同步 |
| JS | 3.1.222 | 未改动 | 上游无 agentarts npm 包 |

仅引入单服务包，未使用 all 聚合包。

### 4.4 分支与提交

| 仓库 | 分支 | commit | 内容 |
| --- | --- | --- | --- |
| agentarts-sdk-python | `feature/control-plane-raw-client` | `e0524c6` | 4 文件，+2341/−617（含 lock 刷新） |
| agentarts-sdk-java | `feature/control-plane-raw-client` | `8574b58` | 4 文件，+140/−1 |

均推送至 `fork`（`github.com/zy666-best/...`），`origin`（huaweicloud 上游）全程未改动。

`uv.lock` diff 偏大（+2262/−617）的原因已查明：仓库原 lock 陈旧（记录项目版本 `0.1.4dev072801`，而 pyproject 已是 `0.1.11`）且缺失多个已声明 extras 组，包数 257→308。**与 lock 格式兼容性无关**——`version`（schema）仍为 1，仅 `revision` 3→5，按 uv 官方定义属向后兼容变更，旧版 uv 不会报错。

---

## 5. 验证结果

### 5.1 只读实调（cn-southwest-2，`ListCoreRuntimes`）

| | Java | Python |
| --- | --- | --- |
| endpoint | `https://agentarts.cn-southwest-2.myhuaweicloud.com` | 同左 |
| sync client | `com.huaweicloud.sdk.agentarts.v1.AgentArtsClient` | `huaweicloudsdkagentarts.v1.AgentArtsClient` |
| async client | `AgentArtsAsyncClient` | `AgentArtsAsyncClient` |
| **HTTP status** | **200** | **200** |
| total / items | 0 / 0 | 0 / 0 |

### 5.2 存量回归

| 范围 | 结果 |
| --- | --- |
| Java `core` + `service`（覆盖 3.1.207→3.1.225 升版） | **143 通过 / 0 失败** |
| Python `service` + `utils` | **295 通过 / 0 失败** |

façade 未改动，数据面未触碰，存量行为零回归。

### 5.3 "免手写"量化

raw 通道暴露 **266 个方法**（其中 ops 类 82 个），而 façade 仅覆盖 72 个控制面调用点——约 190+ 方法零代码即可调用。

### 5.4 增量演示：4 个从未包装的只读 ops 接口

前提已核实：`/v1/ops/*` 在两仓源码零命中。

| 接口（GET） | Python | Java |
| --- | --- | --- |
| `/v1/ops/datasets` | 200，total=1 | 200，反序列化受阻 |
| `/v1/ops/analysis-tasks` | 200，total=0 | 200，total=0 |
| `/v1/ops/evaluation-models` | 200，models=1 | 200，反序列化受阻 |
| `/v1/ops/evaluator-filter-options` | 200，有数据 | 200，有数据 |
| 合计 | **4/4** | 2/4 |

**未新增任何包装方法、未建 OPS 表、未改一行 SDK 代码**，纯靠 raw 通道即调通并取到真实数据，"新增 API = 只升版本号"得到实证。

Java 两处受阻源于上游生成模型字段类型与服务端返回不一致（`created_time` 声明 String 实为整型、`temperature_bottom` 声明 String 实为浮点），HTTP 均为 200。**该问题由上游修复，不属于本次改造范围。**

---

## 6. 兼容性与边界

| 项 | 保证 |
| --- | --- |
| 存量公开方法 | 签名、重载、返回类型、异常类型一字未改 |
| 上层调用点 | 约 190 处（toolkit/CLI/examples/测试）无需改动 |
| 数据面 | V11 签名、SSE/NDJSON/WS、4 类 endpoint 完全未触碰 |
| HTTP 栈 | 阶段一未拆栈；`BaseHTTPClient` 保持原状 |
| raw 通道定位 | **新增而非替换**，用户自主选通道 |
| raw 通道语义 | 直出上游类型，随上游演进；需要稳定形态的场景走 façade |

---

## 7. 未完成与后续

| 项 | 状态 | 说明 |
| --- | --- | --- |
| 阶段二：存量 façade 内部改委托生成 client | 未开始 | Java 30 点 / Python 72 点；需响应归一化（JSON 中转）保持 dict/AgentInfo；估 Java 10–16、Python 12–20 人天 |
| 删除控制面手写 HTTP 与 payload 拼装 | 未开始 | 阶段二完成后进行，`BaseHTTPClient` 仅服务数据面 |
| JS/Node | 未开始 | 上游无 `@huaweicloud/huaweicloud-sdk-agentarts`；可等发布，或按仓内 `tools/gen-agentidentity-models.py` 先例生成 |
| 双栈共存 | 阶段二后成立 | 控制面生成 client / 数据面自研，identity 已证明可共存 |

---

## 8. 环境与复现

### 8.1 工具链（均置于 `D:\tools`）

JDK 17.0.2、Maven 3.9.9、uv 0.13.10、Python 3.12.7（嵌入式 + uv venv）、Git 2.56.1。

安装要点：GitHub/Adoptium 直连约 13KB/s 不可用，改用华为云镜像（约 1.2MB/s）；Python 官方安装器在检测阶段卡死，改用嵌入式包。

### 8.2 网络要点

- Maven / PyPI 走 `https://mirrors.huaweicloud.com/repository/...`
- **git 访问 GitHub 需 `-c http.version=HTTP/1.1`**，否则 schannel 握手失败
- 可用代理仅存在于 Qoder 进程环境（非 Windows 持久变量），故 GCM 在普通终端会走直连而失败；由当前环境启动子进程可继承代理完成认证
- `uv.lock` 必须用默认 PyPI 索引生成，否则镜像地址会写入 `source`（本次已修正为 `pypi.org`）

### 8.3 复现命令

```bash
# Java 构建
cd D:\code\agentarts-sdk-java
mvn -s D:\tools\maven-settings.xml -pl agentarts-sdk-controlplane -am -DskipTests install

# Java 存量回归
mvn -s D:\tools\maven-settings.xml -pl agentarts-sdk-core,agentarts-sdk-service test

# Python 环境与回归
cd D:\code\agentarts-sdk-python
uv venv --python D:\tools\python312\python.exe .venv-verify
uv pip install --python .venv-verify\Scripts\python.exe -e . pytest pytest-asyncio pytest-mock
.venv-verify\Scripts\python.exe -m pytest tests/unit/sdk/service tests/unit/sdk/utils -q
```

只读联调脚本位于仓外 `D:\code\scratch`（`verify_raw_python.py`、`VerifyRawJava.java`、`demo_ops_python.py`、`DemoOpsJava.java` 及对应 runner），凭据由 Windows 用户级环境变量注入进程，不打印、不落盘。

---

## 9. 附录：文件与证据索引

**本次新增**
- `agentarts-sdk-python/src/agentarts/sdk/service/control_plane_client.py`
- `agentarts-sdk-java/agentarts-sdk-controlplane/pom.xml`
- `agentarts-sdk-java/agentarts-sdk-controlplane/src/main/java/com/huaweicloud/agentarts/sdk/controlplane/ControlPlaneClient.java`

**本次修改**
- Python：`pyproject.toml`、`src/agentarts/sdk/service/__init__.py`、`uv.lock`
- Java：`pom.xml`、`agentarts-sdk-bom/pom.xml`

**设计依据（先例）**
- Java：IdentityServiceClient.java:32-33 / :55-56 / :58 / :62-72 / :87-93 / :377 / :381
- Python：identity_client.py:110 / :126 / :129-131 / :196-205 / :208；identity/types.py:19

**复用的既有基础设施**
- Python：utils/constant.py:82（控制面 endpoint）、utils/metadata.py:22（凭据链）、utils/user_agent.py:29
- Java：core/Constants.java:133、service/auth/CredentialProviders.java:27 / :35
- 生成侧：ClientBuilder.java:82-101、HttpConfig.java:52 / :104 / :195、http_config.py:30、client.py:100

**存量边界（未改动）**
- BaseHttpClient.java:721、http_client.py:353、http-client.ts:323
- runtime_client.py:307 / :350-377、RuntimeClient.java:138、runtime-client.ts:891
