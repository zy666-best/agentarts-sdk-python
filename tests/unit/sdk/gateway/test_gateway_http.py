"""
Unit tests for the Gateway client after migrating it to the raw control-plane
channel (ControlPlaneClient + generated AgentArtsClient).

The generated client is faked, so no network access occurs. Assertions cover the
generated request fields (the exact payload the legacy client sent) and the
RequestResult adaptation, which must stay unchanged for the CLI.
"""

from types import SimpleNamespace

import pytest
from huaweicloudsdkagentarts.v1 import (
    CreateCoreGatewayResponse,
    DeleteCoreGatewayResponse,
    ListCoreGatewaysResponse,
    ShowCoreGatewayResponse,
    UpdateCoreGatewayResponse,
)
from huaweicloudsdkcore.exceptions.exceptions import ClientRequestException, SdkError

from agentarts.sdk.gateway.gateway_client import GatewayClient


class FakeApi:
    """Records generated-client calls and returns canned response objects."""

    def __init__(self, responses=None, error=None):
        self.calls = []
        self._responses = responses or {}
        self._error = error

    def __getattr__(self, name):
        def _call(request):
            self.calls.append((name, request))
            if self._error is not None:
                raise self._error
            return self._responses.get(name)
        return _call

    def request_for(self, name):
        return next(req for meth, req in self.calls if meth == name)


@pytest.fixture
def install(monkeypatch):
    def _install(api):
        monkeypatch.setattr(
            "agentarts.sdk.service.ControlPlaneClient",
            lambda *a, **k: SimpleNamespace(sync_client=api),
        )
        return api
    return _install


class TestGatewayClient:
    """Test Gateway client (control-plane channel)"""

    def test_create_gateway(self, install):
        api = install(FakeApi({"create_core_gateway": CreateCoreGatewayResponse(
            gateway_id="123", name="TestGateway-1234")}))
        client = GatewayClient(verify_ssl=True)

        result = client.create_gateway(
            name="TestGateway", description="Test gateway",
            protocol_type="mcp", authorizer_type="iam", agency_name="TestAgency",
        )

        assert result.success
        assert result.data["gateway_id"] == "123"
        body = api.request_for("create_core_gateway").body
        assert body.name == "TestGateway"
        assert body.description == "Test gateway"
        assert body.protocol_type == "mcp"
        assert body.authorizer_type == "iam"
        assert body.agency_name == "TestAgency"
        # generated extras the legacy never sent stay unset
        assert body.agent_gateway_id is None
        assert body.is_check_permission is None

    def test_update_gateway(self, install):
        api = install(FakeApi({"update_core_gateway": UpdateCoreGatewayResponse(
            gateway_id="123", description="Updated gateway")}))
        client = GatewayClient(verify_ssl=True)

        result = client.update_gateway(gateway_id="123", description="Updated gateway")

        assert result.success
        request = api.request_for("update_core_gateway")
        assert request.gateway_id == "123"
        assert request.body.description == "Updated gateway"

    def test_update_gateway_no_params(self):
        client = GatewayClient(verify_ssl=True)
        with pytest.raises(ValueError):
            client.update_gateway(gateway_id="123")

    def test_delete_gateway(self, install):
        api = install(FakeApi({"delete_core_gateway": DeleteCoreGatewayResponse()}))
        client = GatewayClient(verify_ssl=True)

        result = client.delete_gateway(gateway_id="123")

        assert result.success
        assert api.request_for("delete_core_gateway").gateway_id == "123"

    def test_get_gateway(self, install):
        api = install(FakeApi({"show_core_gateway": ShowCoreGatewayResponse(
            gateway_id="123", name="TestGateway")}))
        client = GatewayClient(verify_ssl=True)

        result = client.get_gateway(gateway_id="123")

        assert result.success
        assert result.data["gateway_id"] == "123"
        assert api.request_for("show_core_gateway").gateway_id == "123"

    def test_list_gateways(self, install):
        api = install(FakeApi({"list_core_gateways": ListCoreGatewaysResponse(
            gateways=[], total=1)}))
        client = GatewayClient(verify_ssl=True)

        result = client.list_gateways(name="Test", limit=10, offset=0)

        assert result.success
        assert result.data["total"] == 1
        request = api.request_for("list_core_gateways")
        assert request.name == "Test"
        assert request.limit == 10
        assert request.offset == 0

    def test_service_error_maps_to_request_result(self, install):
        install(FakeApi(error=ClientRequestException(
            404, SdkError(error_code="AGENTARTS.0001", error_msg="not found"))))
        client = GatewayClient(verify_ssl=True)

        result = client.get_gateway(gateway_id="missing")

        assert result.success is False
        assert result.status_code == 404
        assert result.data == {"error_code": "AGENTARTS.0001", "error_msg": "not found"}
        assert result.error == "not found"
