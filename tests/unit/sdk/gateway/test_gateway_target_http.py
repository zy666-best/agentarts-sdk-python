"""
Unit tests for Gateway Target operations after migrating to the raw control-plane
channel. The generated client is faked (no network). The target create/show/update
responses wrap the target in ``target`` (a CoreGatewayTarget), which is the shape
the legacy raw JSON had and the CLI prints.
"""

from types import SimpleNamespace

import pytest
from huaweicloudsdkagentarts.v1 import (
    CoreGatewayTarget,
    CoreGatewayTargetSummary,
    CreateCoreGatewayTargetResponse,
    DeleteCoreGatewayTargetResponse,
    ListCoreGatewayTargetsResponse,
    ShowCoreGatewayTargetResponse,
    UpdateCoreGatewayTargetResponse,
)

from agentarts.sdk.gateway.gateway_client import GatewayClient


class FakeApi:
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
    """Test Gateway target client (control-plane channel)"""

    def test_create_gateway_target(self, install):
        api = install(FakeApi({"create_core_gateway_target": CreateCoreGatewayTargetResponse(
            target=CoreGatewayTarget(target_id="456", name="TestGatewayTarget-1234"))}))
        client = GatewayClient(verify_ssl=True)

        result = client.create_gateway_target(
            gateway_id="123", name="TestTarget", description="Test target")

        assert result.success
        assert result.data["target"]["target_id"] == "456"
        request = api.request_for("create_core_gateway_target")
        assert request.gateway_id == "123"
        assert request.body.name == "TestTarget"
        assert request.body.description == "Test target"

    def test_update_gateway_target(self, install):
        api = install(FakeApi({"update_core_gateway_target": UpdateCoreGatewayTargetResponse(
            target=CoreGatewayTarget(target_id="456", name="UpdatedTarget"))}))
        client = GatewayClient(verify_ssl=True)

        result = client.update_gateway_target(
            gateway_id="123", target_id="456", name="UpdatedTarget")

        assert result.success
        request = api.request_for("update_core_gateway_target")
        assert request.gateway_id == "123"
        assert request.target_id == "456"
        assert request.body.name == "UpdatedTarget"

    def test_update_gateway_target_no_params(self):
        client = GatewayClient(verify_ssl=True)
        with pytest.raises(ValueError):
            client.update_gateway_target(gateway_id="123", target_id="456")

    def test_delete_gateway_target(self, install):
        api = install(FakeApi({"delete_core_gateway_target": DeleteCoreGatewayTargetResponse()}))
        client = GatewayClient(verify_ssl=True)

        result = client.delete_gateway_target(gateway_id="123", target_id="456")

        assert result.success
        request = api.request_for("delete_core_gateway_target")
        assert request.gateway_id == "123"
        assert request.target_id == "456"

    def test_get_gateway_target(self, install):
        api = install(FakeApi({"show_core_gateway_target": ShowCoreGatewayTargetResponse(
            target=CoreGatewayTarget(target_id="456", name="TestTarget"))}))
        client = GatewayClient(verify_ssl=True)

        result = client.get_gateway_target(gateway_id="123", target_id="456")

        assert result.success
        assert result.data["target"]["target_id"] == "456"
        request = api.request_for("show_core_gateway_target")
        assert request.gateway_id == "123"
        assert request.target_id == "456"

    def test_list_gateway_targets(self, install):
        api = install(FakeApi({"list_core_gateway_targets": ListCoreGatewayTargetsResponse(
            targets=[CoreGatewayTargetSummary(target_id="456", name="TestTarget")], total=1)}))
        client = GatewayClient(verify_ssl=True)

        result = client.list_gateway_targets(gateway_id="123", limit=10, offset=0)

        assert result.success
        assert len(result.data["targets"]) == 1
        assert result.data["total"] == 1
        request = api.request_for("list_core_gateway_targets")
        assert request.gateway_id == "123"
        assert request.limit == 10
        assert request.offset == 0
