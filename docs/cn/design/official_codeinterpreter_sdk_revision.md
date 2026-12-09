# CodeInterpreter SDK（修订草稿）

> 本文件为官网页面 `agentarts_10_042.html` 的修订建议稿，供评审。
> 未标注「新增」的段落均保持官网原文不变。文末列出改动清单。

#### 场景介绍

支持CodeInterpreter生命周期管理和Session生命周期管理。

#### 原理优势

用户空间已存在代码解释器时，SDK支持快速拉起代码解释器会话

```python
api_key = "your_actual_api_key" # your api key
with code_session("your_region", "your_code_interpreter_name", api_key=api_key) as code_client:
    response = code_client.invoke(
        operate_type="your_operate_type",
        api_key=api_key,
        arguments={your_arguments}
    )
```

#### 前提条件

- 已开通AgentArts。
- 登录控制台获取AK/SK，和API_KEY信息，详情请参考如何获取华为云AK/SK和如何获取代码解释器的API_KEY。
- 已安装Python，且版本不低于3.10。查看Python版本的命令示例：python --version。

#### 操作步骤

1. 执行如下命令进行包安装。（**原文不变**）

2. 配置环境变量。（**原文不变**，含图1~图3）

3. 创建代码解释器。

   > **须知**
   >
   > 为与华为云SDK保持同步更新，管理面方法的调用方式发生变更，需使用请求类构造参数，调用后返回对应的响应类。原有调用方式暂时保留，后续计划下线，建议您尽快完成切换。

   **【新增】新调用方式（推荐）**

   ```python
   from agentarts.sdk.service import ControlPlaneClient
   from huaweicloudsdkagentarts.v1 import (
       CreateCoreCodeInterpreterRequest,
       CreateCoreCodeInterpreterRequestBody,
   )

   cp = ControlPlaneClient("your_region")

   # auth_type为API_KEY时创建示例
   resp = cp.sync_client.create_core_code_interpreter(
       CreateCoreCodeInterpreterRequest(
           body=CreateCoreCodeInterpreterRequestBody(
               name="your_code_interpreter_name",
               auth_type="API_KEY",
               api_key_name="your_api_key_name",
           )
       )
   )

   # auth_type为IAM时创建示例
   resp = cp.sync_client.create_core_code_interpreter(
       CreateCoreCodeInterpreterRequest(
           body=CreateCoreCodeInterpreterRequestBody(
               name="your_code_interpreter_name",
               auth_type="IAM",
           )
       )
   )
   print(resp.id, resp.access_endpoint)
   ```

   **【保留】原有调用方式（暂时保留，后续计划下线）**

   ```python
   from agentarts.sdk.tools import CodeInterpreter

   # auth_type为API_KEY时创建示例
   client = CodeInterpreter(region="your_region", auth_type="API_KEY")
   code_interpreter = client.create_code_interpreter(
       name="your_code_interpreter_name",
       api_key_name="your_api_key_name"
   )

   # auth_type为IAM时创建示例
   demo_client = CodeInterpreter(region="your_region", auth_type="IAM")
   code_interpreter = demo_client.create_code_interpreter(
       name="your_code_interpreter_name",
       auth_type="IAM"
   )
   ```

4. 配置工具，这里以代码执行工具为例。（**原文不变**，三个示例均保留）

5. 集成4中配置的工具，以如下执行代码为例。（**原文不变**）

---

> **须知**
>
> 表1中“存量方法”列的方法暂时保留，后续不再更新，计划下线，建议您尽快切换到“新方法”列。各方法的请求类与响应类请参见表2，字段说明请参见表2中“参数说明”列的API参考链接。

通过SDK可调用的管理面方法请参考**表1**，各方法对应的请求类与响应类请参考**表2**，详细使用指导请参考[工具使用方法指引](https://github.com/huaweicloud/agentarts-sdk-python/blob/main/docs/cn/sdk_user_guide/tools_user_guide.md)。

**表1** 管理面方法对照（**表头改名 + 新增“新方法”列**）

| 存量方法（暂时保留） | 新方法 | 说明 |
| --- | --- | --- |
| create_code_interpreter | create_core_code_interpreter | 创建代码解释器 |
| list_code_interpreters | list_core_code_interpreters | 查询代码解释器列表 |
| update_code_interpreter | update_core_code_interpreter | 更新代码解释器 |
| get_code_interpreter | show_core_code_interpreter | 获取代码解释器详情 |
| delete_code_interpreter | delete_core_code_interpreter | 删除代码解释器 |

**表2** 管理面方法请求与响应类（**新增表**）

| 新方法 | 请求类 | 响应类 | 参数说明 |
| --- | --- | --- | --- |
| create_core_code_interpreter | CreateCoreCodeInterpreterRequest | CreateCoreCodeInterpreterResponse | [创建代码解释器](https://support.huaweicloud.com/api-agentarts/CreateCoreCodeInterpreter.html) |
| list_core_code_interpreters | ListCoreCodeInterpretersRequest | ListCoreCodeInterpretersResponse | [查询代码解释器列表](https://support.huaweicloud.com/api-agentarts/ListCoreCodeInterpreters.html) |
| show_core_code_interpreter | ShowCoreCodeInterpreterRequest | ShowCoreCodeInterpreterResponse | [查询代码解释器详情](https://support.huaweicloud.com/api-agentarts/ShowCoreCodeInterpreter.html) |
| update_core_code_interpreter | UpdateCoreCodeInterpreterRequest | UpdateCoreCodeInterpreterResponse | [更新代码解释器](https://support.huaweicloud.com/api-agentarts/UpdateCoreCodeInterpreter.html) |
| delete_core_code_interpreter | DeleteCoreCodeInterpreterRequest | DeleteCoreCodeInterpreterResponse | [删除代码解释器](https://support.huaweicloud.com/api-agentarts/DeleteCoreCodeInterpreter.html) |

请求类与响应类的字段说明、是否必选、取值范围，请参见表2中“参数说明”列的API参考链接。

**【新增】管理面方法调用示例**

查询代码解释器列表：

```python
from huaweicloudsdkagentarts.v1 import ListCoreCodeInterpretersRequest

resp = cp.sync_client.list_core_code_interpreters(
    ListCoreCodeInterpretersRequest(limit=10)
)
print(resp.total_count)
for item in resp.items or []:
    print(item.id, item.name)
```

获取代码解释器详情：

```python
from huaweicloudsdkagentarts.v1 import ShowCoreCodeInterpreterRequest

resp = cp.sync_client.show_core_code_interpreter(
    ShowCoreCodeInterpreterRequest(code_interpreter_id="your_code_interpreter_id")
)
```

更新代码解释器（更新请求体支持observability、tags、root_ca_certificates，其余配置在创建时确定）：

```python
from huaweicloudsdkagentarts.v1 import (
    UpdateCoreCodeInterpreterRequest,
    UpdateCoreCodeInterpreterRequestBody,
    CoreToolsTag,
)

resp = cp.sync_client.update_core_code_interpreter(
    UpdateCoreCodeInterpreterRequest(
        code_interpreter_id="your_code_interpreter_id",
        body=UpdateCoreCodeInterpreterRequestBody(
            tags=[CoreToolsTag(key="env", value="test")]
        ),
    )
)
```

删除代码解释器：

```python
from huaweicloudsdkagentarts.v1 import DeleteCoreCodeInterpreterRequest

cp.sync_client.delete_core_code_interpreter(
    DeleteCoreCodeInterpreterRequest(code_interpreter_id="your_code_interpreter_id")
)
```

---

通过SDK可调用的数据面方法请参考**表3**，详细使用指导请参考工具使用方法指引。

**表3** 数据面方法（**原文内容不变，表号由表2顺延为表3**，16个方法）

#### 流式调用

（**原文不变**，含参数表与两个示例）

---

## 改动清单

| 位置 | 改动 | 类型 |
| --- | --- | --- |
| 操作步骤3 创建代码解释器 | 前置须知 + 新增新调用方式示例（API_KEY / IAM 两种），原有示例保留并标注“暂时保留，后续计划下线” | 新增 + 保留 |
| 表1 前 | 新增须知，说明存量方法不再更新、建议切换 | 新增 |
| 表1 | 表头“方法”改为“存量方法（暂时保留）”，新增“新方法”列；保持三列 | 改表头 + 扩一列 |
| 表2（新增） | 新增“管理面方法请求与响应类”表：新方法 / 请求类 / 响应类 / 参数说明 | 新增表 |
| 表1、表2 后 | 新增列表/详情/更新/删除四个新调用示例 | 新增 |
| 原表2 数据面 | **表号顺延为表3**，内容不变；正文引用同步改为表3 | 表号变更 |
| 其余全部段落 | 原文不变 | 不变 |
