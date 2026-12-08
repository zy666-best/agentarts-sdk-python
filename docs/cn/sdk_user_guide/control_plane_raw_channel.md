# 控制面 raw 通道使用指南

对应设计：[FE2026112500229](../design/FE2026112500229-agentarts-union-sdk-design.md)

## 1. 双通道是什么

AgentArts SDK 的**控制面**（管理面 OpenAPI）提供两条调用通道：

| 通道 | 入口 | 形态 | 定位 |
| --- | --- | --- | --- |
| **raw**（主推） | `ControlPlaneClient` | 直接暴露上游生成 client，用户构造生成 `Request`、拿到生成 `Response` | 新增 API 零手写 |
| **façade**（兼容） | `RuntimeClient` / `MemoryClient` 等既有高层方法 | SDK 自有命名、扁平参数、dict/POJO 返回 | 冻结兼容，后续下线 |

**数据面**（`/invocations`、SSE/NDJSON/WebSocket、文件传输、V11 签名）不在本次范围，仍由 SDK 自研栈承载，用法不变。

## 2. 快速开始

### Java

```java
import com.huaweicloud.agentarts.sdk.controlplane.ControlPlaneClient;
import com.huaweicloud.sdk.agentarts.v1.model.ListCoreRuntimesRequest;
import com.huaweicloud.sdk.agentarts.v1.model.ListCoreRuntimesResponse;

ControlPlaneClient cp = new ControlPlaneClient("cn-southwest-2");
ListCoreRuntimesResponse resp = cp.getSyncClient()
        .listCoreRuntimes(new ListCoreRuntimesRequest().withLimit(10));
System.out.println(resp.getTotal());
```

异步：`cp.getAsyncClient().listCoreRuntimesAsync(req)` 返回 `CompletableFuture`。

Maven 依赖（版本由 BOM 统一管理）：

```xml
<dependency>
    <groupId>com.huaweicloud.agentarts</groupId>
    <artifactId>agentarts-sdk-controlplane</artifactId>
</dependency>
```

### Python

```python
from agentarts.sdk.service import ControlPlaneClient
from huaweicloudsdkagentarts.v1 import ListCoreRuntimesRequest

cp = ControlPlaneClient("cn-southwest-2")
resp = cp.sync_client.list_core_runtimes(ListCoreRuntimesRequest(limit=10))
print(resp.total)
```

异步：`cp.async_client.list_core_runtimes_async(req)`。

## 3. 新增管理面 API 时怎么办

**只需升级上游生成包版本，SDK 侧零改动。**

1. 调整版本：Java 改 root POM 的 `huaweicloud-sdk.version`；Python 改 `pyproject.toml` 约束并刷新 `uv.lock`。
2. 升级后新方法与新 `Request`/`Response` 类自动出现在 `getSyncClient()` / `sync_client` 上。
3. 直接构造生成 `Request` 调用，**不需要在 SDK 里新增包装方法**。

```java
// 上游新增接口后，升版本即可直接调用，无需等待 SDK 发版
cp.getSyncClient().createCoreSomethingNew(new CreateCoreSomethingNewRequest()...);
```

façade 不再新增包装方法；如需 agentarts 风格的高层命名，可自行在业务侧薄封装。

> **当前限制**：AgentArts **Java** SDK 上游发布因采购费用问题阻断，版本停在 **3.1.225**，新增 API 需待发布恢复。Python 侧不受此限制。

## 4. 配置项

| 能力 | Java | Python |
| --- | --- | --- |
| region | 构造入参；为空时读 `HUAWEICLOUD_SDK_REGION` / `HUAWEICLOUD_REGION` / `OS_REGION_NAME` | 构造入参；为空时 `get_region()` |
| endpoint | `AGENTARTS_CONTROL_ENDPOINT` 环境变量覆盖，否则 `https://agentarts.{region}.myhuaweicloud.com` | 同左 |
| SSL | `ignoreSslVerification`（默认 false，即校验开启） | `verify_ssl`：`True` / `False` / CA 证书路径 |
| 超时 | 第 5 个构造参数 `timeoutSeconds`（默认 30，作用于连接与读超时） | `timeout`（默认 30.0 秒） |
| 重试 | `retryTimes`（0~30，默认 0）+ `withRetry(invoker)`，**仅对连接异常重试** | `retry_times`（默认 0），由上游 SDK 执行 |

Java 重试示例：

```java
ControlPlaneClient cp = new ControlPlaneClient("cn-southwest-2", false,
        CredentialProviders.defaultBasicProvider(), 30, 3);
var invoker = cp.withRetry(cp.getSyncClient().listCoreRuntimesInvoker(req));
ListCoreRuntimesResponse resp = invoker.invoke();
```

凭据走既有 provider 链（环境变量 → profile → metadata），与 façade 一致。

> **提示**：未提供 `project_id` 时，上游凭据链会在构造阶段调用 IAM 查询 project id。离线环境或单元测试请设置 `HUAWEICLOUD_SDK_PROJECT_ID` 以短路该调用。

## 5. 异常语义

raw 通道**不吞异常、不转换异常**，保持上游语义：

| 场景 | Java | Python |
| --- | --- | --- |
| 凭据缺失/不完整 | `IllegalStateException` | 凭据链异常 |
| HTTP 非 2xx | `ServiceResponseException` | `ClientRequestException` / `ServerResponseException` |
| 反序列化失败 | Jackson 异常 | json 解析异常 |
| SSL 校验失败 | `SSLHandshakeException` | `ssl.SSLError` |

构造时会输出一条 INFO 摘要日志（region、endpoint、超时、重试、SSL 模式、凭据来源类型、生成包版本），**不记录 AK/SK、Authorization、token 或请求体**。

## 6. façade 兼容与演进

- façade 现有方法的签名、参数、返回类型与异常保持不变，存量调用方无需改动。
- façade 冻结在当前 API，仅接受安全/严重缺陷修复；破坏性变更统一走 raw + 新大版本。
- 新代码建议直接使用 raw 通道。

## 7. CLI 现状

`agentarts destroy` 的控制面调用已迁移到 raw 通道（Java 与 Python 两侧），命令参数与输出不变。

其余控制面调用暂留 façade，原因与解除条件：

| 位置 | 保留原因 |
| --- | --- |
| `RuntimeResolver` 取访问地址 | 上游 `ShowCoreRuntimeResponse` 未放出 `access_endpoint`，补齐后迁移 |
| `deploy` 创建分支 | 上游 `create.invoke_config` 字段不完整（Java 缺 `url_match_type`），补齐后迁移 |
| `deploy` 更新分支 | `network_config` / `agent_gateway_id` 不在上游最新 API 设计中，属接口约束，保持原样 |

这些场景均依赖上游 SDK 变更，而 Java 上游发布当前阻断，短期无法解除。

`invoke` / `exec` / 文件上传下载等数据面命令，以及 SWR 镜像推送、本地 dev，始终不在迁移范围。
