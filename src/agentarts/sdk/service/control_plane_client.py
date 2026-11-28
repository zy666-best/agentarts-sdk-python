"""Raw control-plane channel backed by the generated Huawei Cloud AgentArts SDK.

The generated clients are exposed as-is so that control-plane APIs added upstream
become callable by bumping the ``huaweicloudsdkagentarts`` version alone, without
declaring wrapper methods here.
"""

from __future__ import annotations

from huaweicloudsdkagentarts.v1 import AgentArtsAsyncClient, AgentArtsClient
from huaweicloudsdkcore.http.http_config import HttpConfig
from huaweicloudsdkcore.region.region import Region

from agentarts.sdk.utils.constant import get_control_plane_endpoint, get_region
from agentarts.sdk.utils.metadata import create_credential
from agentarts.sdk.utils.user_agent import build_user_agent


class ControlPlaneClient:
    """Holder of the generated AgentArts control-plane clients.

    Args:
        region: Huawei Cloud region, e.g. ``cn-southwest-2``. Auto-detected when omitted.
        verify_ssl: ``True`` to verify, ``False`` to skip, or a CA bundle path.
        timeout: Request timeout in seconds.
        endpoint: Override the control-plane endpoint. Defaults to
            ``AGENTARTS_CONTROL_ENDPOINT`` or the region-derived URL.
        sync_client: Pre-built client to inject instead of constructing one.
        async_client: Pre-built async client to inject instead of constructing one.

    Example:
        >>> from huaweicloudsdkagentarts.v1 import ListCoreRuntimesRequest
        >>> cp = ControlPlaneClient("cn-southwest-2")
        >>> resp = cp.sync_client.list_core_runtimes(ListCoreRuntimesRequest())
    """

    def __init__(
        self,
        region: str | None = None,
        *,
        verify_ssl: bool | str = True,
        timeout: float = 30.0,
        endpoint: str | None = None,
        sync_client: AgentArtsClient | None = None,
        async_client: AgentArtsAsyncClient | None = None,
    ) -> None:
        self.region = region or get_region()
        self.endpoint = endpoint or get_control_plane_endpoint(self.region)

        if sync_client is not None and async_client is not None:
            self.sync_client = sync_client
            self.async_client = async_client
            return

        http_config = HttpConfig.get_default_config()
        http_config.timeout = timeout
        http_config.user_agent = build_user_agent()
        if isinstance(verify_ssl, str):
            http_config.ssl_ca_cert = verify_ssl
        else:
            http_config.ignore_ssl_verification = not verify_ssl

        sdk_region = Region(id=self.region, endpoint=self.endpoint)
        credentials = create_credential()

        self.sync_client = sync_client or (
            AgentArtsClient.new_builder()
            .with_region(sdk_region)
            .with_http_config(http_config)
            .with_credentials(credentials)
            .build()
        )
        self.async_client = async_client or (
            AgentArtsAsyncClient.new_builder()
            .with_region(sdk_region)
            .with_http_config(http_config)
            .with_credentials(credentials)
            .build()
        )
