"""
Unit tests for the Gateway client's request-building behavior after migrating to
the raw control-plane channel: default name/configuration generation, IAM agency
auto-creation (unchanged), and update validation. The generated client is faked.
"""

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from huaweicloudsdkagentarts.v1 import (
    CreateCoreGatewayResponse,
    CreateCoreGatewayTargetResponse,
    DeleteCoreGatewayResponse,
    DeleteCoreGatewayTargetResponse,
    ListCoreGatewaysResponse,
    ListCoreGatewayTargetsResponse,
    ShowCoreGatewayResponse,
    ShowCoreGatewayTargetResponse,
    UpdateCoreGatewayResponse,
    UpdateCoreGatewayTargetResponse,
)

from agentarts.sdk.gateway.gateway_client import GatewayClient

_MOD = "agentarts.sdk.gateway.gateway_client"


class FakeApi:
    def __init__(self, responses=None):
        self.calls = []
        self._responses = responses or {}

    def __getattr__(self, name):
        def _call(request):
            self.calls.append((name, request))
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


def _gateway_responses():
    return {
        "create_core_gateway": CreateCoreGatewayResponse(gateway_id="g"),
        "update_core_gateway": UpdateCoreGatewayResponse(gateway_id="g"),
        "delete_core_gateway": DeleteCoreGatewayResponse(),
        "show_core_gateway": ShowCoreGatewayResponse(gateway_id="g"),
        "list_core_gateways": ListCoreGatewaysResponse(gateways=[], total=0),
        "create_core_gateway_target": CreateCoreGatewayTargetResponse(),
        "update_core_gateway_target": UpdateCoreGatewayTargetResponse(),
        "delete_core_gateway_target": DeleteCoreGatewayTargetResponse(),
        "show_core_gateway_target": ShowCoreGatewayTargetResponse(),
        "list_core_gateway_targets": ListCoreGatewayTargetsResponse(targets=[], total=0),
    }


class TestGatewayClient:
    """Test Gateway client request building"""

    def test_create_gateway(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().create_gateway(
            name="test-gateway", description="Test gateway", agency_name="TestAgency")
        assert result.success
        assert api.request_for("create_core_gateway").body.agency_name == "TestAgency"

    def test_create_gateway_with_default_agency(self, install):
        api = install(FakeApi(_gateway_responses()))
        with patch(f"{_MOD}.IAMClient") as mock_iam_client:
            mock_iam_instance = Mock()
            mock_iam_client.return_value = mock_iam_instance
            mock_iam_instance.create_agency_with_policy.return_value = Mock()
            result = GatewayClient().create_gateway(name="test-gateway", description="Test gateway")
        assert result.success
        mock_iam_instance.create_agency_with_policy.assert_called_once()
        assert api.request_for("create_core_gateway").body.agency_name == "AgentArtsCoreGateway"

    def test_create_gateway_with_agency_409_error(self, install):
        api = install(FakeApi(_gateway_responses()))
        with patch(f"{_MOD}.IAMClient") as mock_iam_client:
            mock_iam_instance = Mock()
            mock_iam_client.return_value = mock_iam_instance
            mock_iam_instance.create_agency_with_policy.side_effect = Exception("409 Conflict: Agency already exists")
            result = GatewayClient().create_gateway(name="test-gateway", description="Test gateway")
        assert result.success
        assert api.request_for("create_core_gateway").body.agency_name == "AgentArtsCoreGateway"

    def test_create_gateway_with_agency_non_409_error(self, install):
        install(FakeApi(_gateway_responses()))
        with patch(f"{_MOD}.IAMClient") as mock_iam_client:
            mock_iam_instance = Mock()
            mock_iam_client.return_value = mock_iam_instance
            mock_iam_instance.create_agency_with_policy.side_effect = Exception("500 Internal Server Error")
            with pytest.raises(ValueError, match="Failed to create agency"):
                GatewayClient().create_gateway(name="test-gateway", description="Test gateway")

    def test_update_gateway(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().update_gateway(gateway_id="test-gateway-id", description="Updated description")
        assert result.success
        assert api.request_for("update_core_gateway").gateway_id == "test-gateway-id"

    def test_update_gateway_no_params(self):
        with pytest.raises(ValueError, match="At least one parameter"):
            GatewayClient().update_gateway(gateway_id="test-gateway-id")

    def test_delete_gateway(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().delete_gateway(gateway_id="test-gateway-id")
        assert result.success
        assert api.request_for("delete_core_gateway").gateway_id == "test-gateway-id"

    def test_get_gateway(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().get_gateway(gateway_id="test-gateway-id")
        assert result.success
        assert api.request_for("show_core_gateway").gateway_id == "test-gateway-id"

    def test_list_gateways(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().list_gateways(name="test-gateway")
        assert result.success
        assert api.request_for("list_core_gateways").name == "test-gateway"

    def test_create_gateway_target(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().create_gateway_target(
            gateway_id="test-gateway-id", name="test-target", description="Test target")
        assert result.success
        assert api.request_for("create_core_gateway_target").body.name == "test-target"

    def test_update_gateway_target(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().update_gateway_target(
            gateway_id="test-gateway-id", target_id="test-target-id", name="updated-target")
        assert result.success
        assert api.request_for("update_core_gateway_target").target_id == "test-target-id"

    def test_update_gateway_target_no_params(self):
        with pytest.raises(ValueError, match="At least one parameter"):
            GatewayClient().update_gateway_target(gateway_id="test-gateway-id", target_id="test-target-id")

    def test_delete_gateway_target(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().delete_gateway_target(gateway_id="test-gateway-id", target_id="test-target-id")
        assert result.success
        assert api.request_for("delete_core_gateway_target").target_id == "test-target-id"

    def test_get_gateway_target(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().get_gateway_target(gateway_id="test-gateway-id", target_id="test-target-id")
        assert result.success
        assert api.request_for("show_core_gateway_target").target_id == "test-target-id"

    def test_list_gateway_targets(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().list_gateway_targets(gateway_id="test-gateway-id")
        assert result.success
        assert api.request_for("list_core_gateway_targets").gateway_id == "test-gateway-id"

    def test_create_gateway_with_default_name(self, install):
        api = install(FakeApi(_gateway_responses()))
        with patch(f"{_MOD}.generate_random_string", return_value="abcdefgh"), patch(f"{_MOD}.IAMClient"):
            result = GatewayClient().create_gateway(description="Test gateway")
        assert result.success
        assert api.request_for("create_core_gateway").body.name == "gateway-abcdefgh"

    def test_create_gateway_with_default_configurations(self, install):
        api = install(FakeApi(_gateway_responses()))
        result = GatewayClient().create_gateway(name="test-gateway", agency_name="TestAgency")
        assert result.success
        body = api.request_for("create_core_gateway").body
        assert body.log_delivery_configuration == {"enabled": False}
        assert body.outbound_network_configuration == {"network_mode": "public"}

    def test_create_gateway_target_with_default_name(self, install):
        api = install(FakeApi(_gateway_responses()))
        with patch(f"{_MOD}.generate_random_string", return_value="abcdefgh"):
            result = GatewayClient().create_gateway_target(gateway_id="test-gateway-id", description="Test target")
        assert result.success
        body = api.request_for("create_core_gateway_target").body
        assert body.name == "target-abcdefgh"
        assert body.credential_provider_configuration == {"credential_provider_type": "none"}
