# 上游生成包（huaweicloudsdkagentarts / huaweicloud-sdk-agentarts）待修清单

来源：本次管理面改造中，凡上游模型无法承载 CLI 收发的字段，均在 SDK 侧用临时补充类绕过。
以下为**上游需要修改的内容**，改完后 SDK 侧删除对应补充类即可。
证据均来自已安装的 3.1.225 生成包源码。

---

## P0 · 阻断转测（不修则功能必失败）

### 1. `workload_identity_urn` 类型错误（仅 Java）
- **位置**：`CoreRunAgentRuntimeBasic`、`CoreRunAgentRuntime`、`CreateCoreRuntimeResponse`、`UpdateCoreRuntimeResponse`、`ShowCoreRuntimeResponse`
- **现状**：声明为 `java.util.UUID`；服务端返回 URN 字符串，如
  `agentIdentity:cn-southwest-2:<project>:workloadIdentity:workloadIdentityDirectory/default/<agent>`
- **报错**：`UUID has to be represented by standard 36-char representation`
- **影响**：**账号下只要存在运行时，list/create/update 响应全部解析失败** → destroy / invoke / deploy 全断
- **修法**：改为 `String`（Python 侧已是 `str`，无此问题）

### 2. show 响应缺 `access_endpoint`（两语言）
- **位置**：`ShowCoreRuntimeResponse.version_detail.invoke_config`（类 `CoreRunInvokeConfigResp`）
- **现状**：只有 `port` / `protocol` / `file_transfer_config` / `url_match_type`，无 `access_endpoint`；而服务端实际返回该字段
- **影响**：`invoke` 的 endpoint 自动发现拿不到值 → **未显式配置数据面地址时 invoke 必失败**
- **修法**：`CoreRunInvokeConfigResp` 增加 `access_endpoint`

### 3. space 响应未声明 body 字段（仅 Java）
- **位置**：`AgentArtsMeta` 的 `ShowCoreSpace` / `CreateCoreSpace` 请求定义
- **现状**：`// response` 段为空，未调用 `withResponseField("body", Body, ...)`；服务端返回的是扁平 body
- **影响**：`getBody()` 恒为 null → **记忆空间详情读取为空**
- **对比**：Python 的 `_extract_kwargs` 有 flat→body 兜底，故 Python 不受影响；Java 没有
- **修法**：为这两个请求定义补 `body` 响应字段（与其它接口一致）

### 4. 创建运行时的身份 / 网络占位块被服务端拒收
- **位置**：`CoreRunIdentityCreateReqBody.authorizer_configuration.custom_jwt` 与 `CoreRunOutboundNetwork.vpc_config`
- **现状**：CLI 模板会带占位块（`discovery_url: null`、`vpc_id/subnet_id: null`）。服务端对**键缺失**按空串校验并报错：
  - `Discovery URL length must be between 1 and 2048 characters`
  - `子网ID不能为空`
  而**显式 null** 则被跳过
- **影响**：typed 绑定把 null 丢掉后，创建运行时 **400**
- **修法（二选一）**：
  - 服务端：把 "键缺失" 与 "显式 null" 同等对待
  - 生成包：为未配置的占位块提供"不序列化"语义（参考 Python 仓库 `_serialize_without_empty_vpc_config` 的做法）

---

## P1 · 静默降级 / 输出不一致（不阻断，但字段丢失或结果不符）

### 5. create 的 `invoke_config` 字段两侧互补且都不全
- **Java** `CoreRunInvokeConfig`：有 `port` / `protocol` / `fileTransferConfig`，**缺 `url_match_type`**
- **Python** `CreateCoreRuntimeRequestBodyInvokeConfig`：**只有 `url_match_type`**，缺其余三项
- **影响**：CLI 显式发送的字段会被静默丢弃
- **修法**：两侧统一为 `port / protocol / file_transfer_config / url_match_type` 四字段并集

### 6. update 的 `invoke_config` 缺字段（两语言）
- **位置**：`UpdateCoreRunInvokeConfig`
- **现状**：只有 `port` / `protocol`
- **缺**：`file_transfer_config`、`url_match_type`
- **影响**：更新时配置静默丢失

### 7. update 请求体缺 `network_config` / `agent_gateway_id`（两语言）
- **位置**：`UpdateCoreRuntimeRequestBody`
- **现状**：create 体有这两个字段，**update 体没有**
- **影响**：更新时 VPC 配置与网关绑定被静默忽略
- **备注**：这是 create/update 模型不一致，属设计问题而非遗漏，请评估是补字段还是明确文档说明不支持

### 8. gateway 的 vpc_config 用 UUID 承载空串（仅 Java）
- **位置**：`CoreGatewayVpcConfig`，`private UUID vpcId;` / `private UUID subnetId;`
- **现状**：服务端返回 `""` 表示未配置；UUID 反序列化把空串变成 null 后被 `NON_NULL` 丢弃
- **对比**：运行时的 `CoreRunVpcConfig` 用的是 **String**，两者不一致
- **影响**：网关响应输出与原始 JSON 不一致（字段消失）
- **修法**：与 `CoreRunVpcConfig` 统一为 String，或容忍空串

### 9. 响应模型缺字段 / 字段名不匹配（仅 Java）
- `CoreGatewayTargetSummary` **没有 `description`**，服务端返回该字段
- `CoreSpaceSummary` 只有 `messageTtlDays`，服务端返回的是 `message_ttl_hours`（实测 2160 → 绑定后取不到）
- **影响**：CLI 输出缺字段或数值不符

### 10. 响应字段声明顺序与线上不一致（仅 Java，影响逐字节回显）
- `ShowCoreGatewayResponse` 的声明顺序是 `endpointUrl` 在 `agentGatewayId` 之前，服务端返回相反
- `ListCoreGatewayTargetsResponse` 声明 `size, total`，服务端返回 `targets, total, size`
- **影响**：CLI 原样回显 JSON 时键序与改造前不同
- **备注**：若上游认为键序不属契约，可不修；SDK 侧已用补充类保持原样

### 11. ops 接口字段类型声明错误（仅 Java，Python 动态类型容忍）
- `OpsBaseInfo.createdTime` 声明 `String`，服务端返回**整数**
  → `Cannot deserialize current JsonToken (VALUE_NUMBER_INT) to string type`
- `ListOpsEvaluatorModelsResponseBodyModels.temperatureBottom` 声明 `String`，服务端返回**浮点**
  → `VALUE_NUMBER_FLOAT` 同类报错
- **影响**：Java 侧 `listOpsDatasets` / `listOpsEvaluationModels` 两个只读接口失败（HTTP 已 200）
- **修法**：改为整型 / 浮点

### 12. Python 孤儿类
- `CoreRunInvokeConfig` 在 Python 生成包中**无任何模型引用**（create 用的是 `CreateCoreRuntimeRequestBodyInvokeConfig`）
- **影响**：无功能影响，但容易误导（本次就曾据此误判 create 侧缺口方向）
- **修法**：删除或接入

---

## P2 · 能力缺失（与本次 CLI 无关，但影响 SDK 完整性）

### 13. Browser 管理面 API 在 Java 生成包中完全缺失
- 实测：948 个 model 类中 **0 个 browser 类**，client 中 0 个 browser 方法
- Python 侧有全部 **24 个** 操作
- **影响**：Java 用户无法使用浏览器管理面能力

### 14. `UpdateCoreCodeInterpreterRequestBody` 缺 `root_ca_certificates`（仅 Java）
- Python 侧有该字段，Java 没有
- **影响**：Java 无法更新代码解释器的根证书配置

---

## 附：本次 SDK 侧对应的补充类（上游修好后可整包删除）

**Python** `src/agentarts/sdk/service/control_plane_supplement.py`（8 个类）
**Java** `agentarts-sdk-controlplane/.../controlplane/supplement/`（21 个类 + 若干 HttpRequestDef 镜像）

删除后调用点回切生成类即可，无需改动 CLI 逻辑。