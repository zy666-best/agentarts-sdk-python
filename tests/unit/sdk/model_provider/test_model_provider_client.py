"""
Unit tests for the CustomModelProvider client after migrating it to the raw
control-plane channel (ControlPlaneClient + generated AgentArtsClient).

The generated client is faked, so no network access occurs. Assertions cover the
generated request fields (the exact payload the legacy client sent, including
None-removal and default injection) and the RequestResult adaptation.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from huaweicloudsdkagentarts.v1 import (
    BatchDisassociateModelProxiesResponse,
    CreateCustomModelProviderModelResponse,
    CreateCustomModelProviderResponse,
    CreateModelProxyResponse,
    DeleteCustomModelProviderModelResponse,
    DeleteCustomModelProviderResponse,
    ListCustomModelProviderModelsResponse,
    ListCustomModelProvidersResponse,
    ListModelManagementQuotasResponse,
    ShowCustomModelProviderModelResponse,
    ShowCustomModelProviderResponse,
    UpdateCustomModelProviderModelResponse,
    UpdateCustomModelProviderResponse,
    UpdateModelProxyResponse,
)

from agentarts.sdk.custom_model_provider.custom_model_provider_client import (
    CustomModelProviderClient,
)

_MOD = "agentarts.sdk.custom_model_provider.custom_model_provider_client"

_CREDENTIAL_CONFIGURATION = {
    "provider_configuration": {
        "credential_provider_type": "api_key",
        "credential_provider": {
            "api_key_credential_provider": {
                "provider_name": "aa-it-key",
                "credential_location": "header",
            }
        },
    }
}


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


def _responses():
    return {
        "create_custom_model_provider": CreateCustomModelProviderResponse(id="test-provider-id"),
        "update_custom_model_provider": UpdateCustomModelProviderResponse(id="test-provider-id"),
        "delete_custom_model_provider": DeleteCustomModelProviderResponse(),
        "show_custom_model_provider": ShowCustomModelProviderResponse(id="test-provider-id"),
        "list_custom_model_providers": ListCustomModelProvidersResponse(model_providers=[], total=0),
        "create_custom_model_provider_model": CreateCustomModelProviderModelResponse(id="test-model-id"),
        "update_custom_model_provider_model": UpdateCustomModelProviderModelResponse(id="test-model-id"),
        "delete_custom_model_provider_model": DeleteCustomModelProviderModelResponse(),
        "show_custom_model_provider_model": ShowCustomModelProviderModelResponse(id="test-model-id"),
        "list_custom_model_provider_models": ListCustomModelProviderModelsResponse(models=[], total=0),
        "create_model_proxy": CreateModelProxyResponse(gateway_id="test-gateway-id"),
        "update_model_proxy": UpdateModelProxyResponse(gateway_id="test-gateway-id"),
        "batch_disassociate_model_proxies": BatchDisassociateModelProxiesResponse(success_details=[]),
        "list_model_management_quotas": ListModelManagementQuotasResponse(quotas=[], total=0),
    }


class TestCustomModelProviderClient:
    """Test CustomModelProvider client (control-plane channel)"""

    # ------------------------------------------------------------------ #
    # Model provider management
    # ------------------------------------------------------------------ #
    def test_create_model_provider(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().create_model_provider(
            name="test-provider", base_url="https://example.com/v1",
            credential_configuration=_CREDENTIAL_CONFIGURATION)

        assert result.success is True
        body = api.request_for("create_custom_model_provider").body
        assert body.name == "test-provider"
        assert body.base_url == "https://example.com/v1"
        assert body.credential_configuration == _CREDENTIAL_CONFIGURATION
        assert body.network_configuration == {"network_mode": "public"}
        assert body.description is None
        assert body.tags is None

    def test_create_model_provider_with_explicit_configuration(self, install):
        api = install(FakeApi(_responses()))
        network_configuration = {"network_mode": "vpc", "vpc_config": {"vpc_id": "vpc-1"}}
        tags = [{"key": "Environment", "value": "test"}]
        result = CustomModelProviderClient().create_model_provider(
            name="test-provider", base_url="https://example.com/v1",
            credential_configuration=_CREDENTIAL_CONFIGURATION,
            network_configuration=network_configuration, description="Test provider", tags=tags)

        assert result.success is True
        body = api.request_for("create_custom_model_provider").body
        assert body.network_configuration == network_configuration
        assert body.description == "Test provider"
        assert body.tags == tags

    def test_update_model_provider(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().update_model_provider(
            model_provider_id="test-provider-id", description="Updated description")

        assert result.success is True
        request = api.request_for("update_custom_model_provider")
        assert request.custom_model_provider_id == "test-provider-id"
        assert request.body.description == "Updated description"
        assert request.body.name is None

    def test_update_model_provider_no_params(self):
        with pytest.raises(ValueError, match="At least one parameter"):
            CustomModelProviderClient().update_model_provider(model_provider_id="test-provider-id")

    def test_delete_model_provider(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().delete_model_provider(model_provider_id="test-provider-id")
        assert result.success is True
        assert api.request_for("delete_custom_model_provider").custom_model_provider_id == "test-provider-id"

    def test_get_model_provider(self, install):
        install(FakeApi(_responses()))
        result = CustomModelProviderClient().get_model_provider(model_provider_id="test-provider-id")
        assert result.success is True
        assert result.data == {"id": "test-provider-id"}

    def test_list_model_providers(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().list_model_providers(
            name="test-provider", model_provider_id="test-provider-id",
            tag_key_exists=["key1"], tag_key_matches=["key1"], tag_value_matches=["value1"],
            tag_match_policy="ALL", limit=10, offset=0)

        assert result.success is True
        request = api.request_for("list_custom_model_providers")
        assert request.name == "test-provider"
        assert request.id == "test-provider-id"
        assert request.tag_key_exists == ["key1"]
        assert request.tag_key_matches == ["key1"]
        assert request.tag_value_matches == ["value1"]
        assert request.tag_match_policy == "ALL"
        assert request.limit == 10
        assert request.offset == 0

    def test_list_model_providers_strips_none(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().list_model_providers()
        assert result.success is True
        request = api.request_for("list_custom_model_providers")
        assert request.name is None
        assert request.id is None
        assert request.limit is None
        assert request.offset is None

    # ------------------------------------------------------------------ #
    # Model service management
    # ------------------------------------------------------------------ #
    def test_create_model(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().create_model(
            model_provider_id="test-provider-id", model="qwen2.5-72b",
            model_service_name="my-model", type_=["completions"], protocol="openai",
            description="Test model")

        assert result.success is True
        request = api.request_for("create_custom_model_provider_model")
        assert request.custom_model_provider_id == "test-provider-id"
        assert request.body.model == "qwen2.5-72b"
        assert request.body.model_service_name == "my-model"
        assert request.body.type == ["completions"]
        assert request.body.protocol == "openai"
        assert request.body.description == "Test model"

    def test_create_model_without_description(self, install):
        api = install(FakeApi(_responses()))
        CustomModelProviderClient().create_model(
            model_provider_id="test-provider-id", model="qwen2.5-72b",
            model_service_name="my-model", type_=["completions"], protocol="openai")
        assert api.request_for("create_custom_model_provider_model").body.description is None

    def test_update_model(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().update_model(
            model_provider_id="test-provider-id", model_id="test-model-id", description="Updated description")
        assert result.success is True
        request = api.request_for("update_custom_model_provider_model")
        assert request.custom_model_provider_id == "test-provider-id"
        assert request.model_id == "test-model-id"
        assert request.body.description == "Updated description"
        assert request.body.model is None

    def test_update_model_no_params(self):
        with pytest.raises(ValueError, match="At least one parameter"):
            CustomModelProviderClient().update_model(model_provider_id="test-provider-id", model_id="test-model-id")

    def test_delete_model(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().delete_model(model_provider_id="test-provider-id", model_id="test-model-id")
        assert result.success is True
        request = api.request_for("delete_custom_model_provider_model")
        assert request.custom_model_provider_id == "test-provider-id"
        assert request.model_id == "test-model-id"

    def test_get_model(self, install):
        install(FakeApi(_responses()))
        result = CustomModelProviderClient().get_model(model_provider_id="test-provider-id", model_id="test-model-id")
        assert result.success is True
        assert result.data == {"id": "test-model-id"}

    def test_list_models(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().list_models(
            model_provider_id="test-provider-id", model_service_name="my-model",
            model_id="test-model-id", limit=10, offset=0)
        assert result.success is True
        request = api.request_for("list_custom_model_provider_models")
        assert request.custom_model_provider_id == "test-provider-id"
        assert request.model_service_name == "my-model"
        assert request.id == "test-model-id"
        assert request.limit == 10
        assert request.offset == 0

    def test_list_models_strips_none(self, install):
        api = install(FakeApi(_responses()))
        CustomModelProviderClient().list_models(model_provider_id="test-provider-id")
        request = api.request_for("list_custom_model_provider_models")
        assert request.model_service_name is None
        assert request.id is None
        assert request.limit is None
        assert request.offset is None

    # ------------------------------------------------------------------ #
    # Model proxy management
    # ------------------------------------------------------------------ #
    def test_create_model_proxy(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().create_model_proxy(
            custom_model_provider_id="test-provider-id", name="test-proxy", agency_name="TestAgency")

        assert result.success is True
        body = api.request_for("create_model_proxy").body
        assert body.custom_model_provider_id == "test-provider-id"
        assert body.name == "test-proxy"
        assert body.inbound_authorizer_type == "iam"
        assert body.agency_name == "TestAgency"
        assert body.description is None
        assert body.agent_gateway_id is None
        assert body.tags is None

    def test_create_model_proxy_with_default_agency(self, install):
        api = install(FakeApi(_responses()))
        with patch(f"{_MOD}.IAMClient") as mock_iam_client, patch(f"{_MOD}.generate_random_string", return_value="abcdefgh"):
            mock_iam_instance = MagicMock()
            mock_iam_client.return_value = mock_iam_instance
            mock_iam_instance.create_agency_with_policy.return_value = MagicMock()
            result = CustomModelProviderClient().create_model_proxy(custom_model_provider_id="test-provider-id")

        assert result.success is True
        mock_iam_instance.create_agency_with_policy.assert_called_once()
        body = api.request_for("create_model_proxy").body
        assert body.name == "model-proxy-abcdefgh"
        assert body.agency_name == "AgentArtsCoreGateway"
        assert body.custom_model_provider_id == "test-provider-id"
        assert body.inbound_authorizer_type == "iam"

    def test_create_model_proxy_with_agency_409_error(self, install):
        api = install(FakeApi(_responses()))
        with patch(f"{_MOD}.IAMClient") as mock_iam_client:
            mock_iam_instance = MagicMock()
            mock_iam_client.return_value = mock_iam_instance
            mock_iam_instance.create_agency_with_policy.side_effect = Exception("409 Conflict: Agency already exists")
            result = CustomModelProviderClient().create_model_proxy(custom_model_provider_id="test-provider-id")
        assert result.success is True
        assert api.request_for("create_model_proxy").body.agency_name == "AgentArtsCoreGateway"

    def test_create_model_proxy_with_agency_non_409_error(self, install):
        install(FakeApi(_responses()))
        with patch(f"{_MOD}.IAMClient") as mock_iam_client:
            mock_iam_instance = MagicMock()
            mock_iam_client.return_value = mock_iam_instance
            mock_iam_instance.create_agency_with_policy.side_effect = Exception("500 Internal Server Error")
            with pytest.raises(ValueError, match="Failed to create agency"):
                CustomModelProviderClient().create_model_proxy(custom_model_provider_id="test-provider-id")

    def test_update_model_proxy(self, install):
        api = install(FakeApi(_responses()))
        tags = [{"key": "Environment", "value": "test"}]
        result = CustomModelProviderClient().update_model_proxy(gateway_id="test-gateway-id", tags=tags)
        assert result.success is True
        request = api.request_for("update_model_proxy")
        assert request.gateway_id == "test-gateway-id"
        assert request.body.tags == tags

    def test_update_model_proxy_no_params(self):
        with pytest.raises(ValueError, match="At least one parameter"):
            CustomModelProviderClient().update_model_proxy(gateway_id="test-gateway-id")

    def test_batch_disassociate_model_proxies(self, install):
        api = install(FakeApi(_responses()))
        unbindings = [{"custom_model_provider_id": "test-provider-id", "gateway_id": "test-gateway-id"}]
        result = CustomModelProviderClient().batch_disassociate_model_proxies(unbindings=unbindings)
        assert result.success is True
        assert api.request_for("batch_disassociate_model_proxies").body.unbindings == unbindings

    # ------------------------------------------------------------------ #
    # Model management quotas
    # ------------------------------------------------------------------ #
    def test_list_model_management_quotas(self, install):
        api = install(FakeApi(_responses()))
        result = CustomModelProviderClient().list_model_management_quotas(
            custom_model_provider_id="test-provider-id", limit=10, offset=0)
        assert result.success is True
        request = api.request_for("list_model_management_quotas")
        assert request.custom_model_provider_id == "test-provider-id"
        assert request.limit == 10
        assert request.offset == 0

    def test_list_model_management_quotas_strips_none(self, install):
        api = install(FakeApi(_responses()))
        CustomModelProviderClient().list_model_management_quotas()
        request = api.request_for("list_model_management_quotas")
        assert request.custom_model_provider_id is None
        assert request.limit is None
        assert request.offset is None
