"""
Gateway client backed by the generated AgentArts control-plane SDK.

All management-plane calls are routed through ``ControlPlaneClient`` (the
generated ``AgentArtsClient``) instead of hand-written HTTP. The public method
signatures and ``RequestResult`` return values are preserved so the CLI is
unchanged.

Request fidelity: the generated request bodies declare every field the legacy
client sent, so only those fields are populated (the generated extras such as
``agent_gateway_id`` / ``is_check_permission`` are left unset and therefore not
serialized). Nested configuration objects are user-supplied JSON dicts; they are
assigned as-is and the upstream serializer
(``huaweicloudsdkcore.utils.http_utils.sanitize_for_serialization``) passes dicts
through unchanged, so the exact legacy payload is preserved (including any keys
the typed nested models do not declare). No supplement classes are required for
the gateway models.
"""

import json
from typing import Any

from huaweicloudsdkagentarts.v1 import (
    CreateCoreGatewayRequest,
    CreateCoreGatewayRequestBody,
    CreateCoreGatewayTargetRequest,
    CreateCoreGatewayTargetRequestBody,
    DeleteCoreGatewayRequest,
    DeleteCoreGatewayTargetRequest,
    ListCoreGatewaysRequest,
    ListCoreGatewayTargetsRequest,
    ShowCoreGatewayRequest,
    ShowCoreGatewayTargetRequest,
    UpdateCoreGatewayRequest,
    UpdateCoreGatewayRequestBody,
    UpdateCoreGatewayTargetRequest,
    UpdateCoreGatewayTargetRequestBody,
)
from huaweicloudsdkcore.exceptions.exceptions import SdkException, ServiceResponseException
from huaweicloudsdkcore.utils.http_utils import sanitize_for_serialization

from agentarts.sdk.service.http_client import RequestResult
from agentarts.sdk.service.iam_client import IAMClient
from agentarts.sdk.utils.common import generate_random_string


class GatewayClient:
    """
    Gateway client for MCP (Model Context Protocol) gateway operations.

    Thin adapter over ``ControlPlaneClient``; every method builds the generated
    request, calls the generated ``AgentArtsClient`` and wraps the outcome in a
    ``RequestResult`` (success body, or the service error code/message).
    """

    def __init__(self, verify_ssl: bool = True):
        self.verify_ssl = verify_ssl
        self._control = None

    def _api(self):
        """Lazily build the generated control-plane client (AK/SK credential chain)."""
        if self._control is None:
            from agentarts.sdk.service import ControlPlaneClient

            self._control = ControlPlaneClient(verify_ssl=self.verify_ssl)
        return self._control.sync_client

    def _execute(self, call) -> RequestResult:
        """Run a generated-client call and adapt it to the legacy RequestResult.

        Success → ``data`` is the serialized response body (same shape the legacy
        raw JSON had). Service errors → ``data`` carries error_code/error_msg so
        the CLI's ``_handle_error`` prints the identical message. Transport
        errors → ``status_code=0`` and ``error`` set, matching BaseHTTPClient.
        """
        try:
            response = call(self._api())
            data = sanitize_for_serialization(response) if response is not None else None
            return RequestResult(success=True, status_code=200, data=data)
        except ServiceResponseException as e:
            return RequestResult(
                success=False,
                status_code=e.status_code,
                data={"error_code": e.error_code, "error_msg": e.error_msg},
                error=e.error_msg,
            )
        except SdkException as e:
            # Keep BaseHTTPClient's wording so CLI output is unchanged on transport failure.
            return RequestResult(success=False, status_code=0, error=f"Request error: {e}")

    def create_gateway(
        self,
        name: str | None = None,
        description: str | None = None,
        protocol_type: str | None = "mcp",
        authorizer_type: str | None = "iam",
        agency_name: str | None = None,
        authorizer_configuration: dict[str, Any] | None = None,
        protocol_configuration: dict[str, Any] | None = None,
        log_delivery_configuration: dict[str, Any] | None = None,
        outbound_network_configuration: dict[str, Any] | None = None,
        tags: list[dict[str, str]] | None = None
    ) -> RequestResult:
        """
        Create a new gateway.

        Args:
            name: Gateway name, default is gateway-<random-string>
            description: Gateway description
            protocol_type: Protocol type, default is "mcp"
            authorizer_type: Authorizer type, can be "custom_jwt", "iam", or "api_key", default is "iam"
            agency_name: Agency name
            authorizer_configuration: Authorizer configuration
            protocol_configuration: Protocol configuration, e.g. {"mcp": {"search_configuration": {...}}}
            log_delivery_configuration: Log delivery configuration
            outbound_network_configuration: Outbound network configuration
            tags: Resource tags list

        Returns:
            RequestResult: Result of the API call

        Raises:
            ValueError: If agency creation fails and no agency_name is provided
        """
        # Set default name if not provided
        if name is None:
            name = f"gateway-{generate_random_string(8)}"

        # Handle agency_name if not provided
        if agency_name is None:
            # Create IAM client
            iam_client = IAMClient(verify_ssl=self.verify_ssl)

            # Agency configuration
            agency_name = "AgentArtsCoreGateway"
            # Set service principal to service.WorkloadSandboxMetadata
            service_principal = "service.WorkloadSandboxMetadata"
            trust_policy = {
                "Version": "5.0",
                "Statement": [
                    {
                        "Action": ["sts:agencies:assume"],
                        "Effect": "Allow",
                        "Principal": {
                            "Service": [service_principal]
                        }
                    }
                ]
            }

            # Convert trust_policy to JSON string
            trust_policy_str = json.dumps(trust_policy)

            try:
                # Try to create the agency with policy
                iam_client.create_agency_with_policy(
                    agency_name=agency_name,
                    trust_policy=trust_policy_str,
                    policy_name="AgentArtsCoreGatewayIdentityAgencyPolicy"
                )
            except Exception as e:
                # Check if the error is a 409 Conflict (agency already exists)
                if "409" not in str(e):
                    msg = (
                        f"Failed to create agency with policy. Please provide a valid agency_name parameter. "
                        f"Error: {e!s}"
                    )
                    raise ValueError(
                        msg
                    )
                # If agency already exists (409), assume it has the correct policy and continue

        if log_delivery_configuration is None:
            log_delivery_configuration = {"enabled": False}

        if outbound_network_configuration is None:
            outbound_network_configuration = {"network_mode": "public"}

        body = CreateCoreGatewayRequestBody(
            name=name,
            description=description,
            protocol_type=protocol_type,
            authorizer_type=authorizer_type,
            agency_name=agency_name,
            authorizer_configuration=authorizer_configuration,
            protocol_configuration=protocol_configuration,
            log_delivery_configuration=log_delivery_configuration,
            outbound_network_configuration=outbound_network_configuration,
            tags=tags,
        )
        request = CreateCoreGatewayRequest(body=body)
        return self._execute(lambda api: api.create_core_gateway(request))

    def update_gateway(
        self,
        gateway_id: str,
        description: str | None = None,
        protocol_configuration: dict[str, Any] | None = None,
        log_delivery_configuration: dict[str, Any] | None = None,
        tags: list[dict[str, str]] | None = None
    ) -> RequestResult:
        """
        Update an existing gateway.

        Args:
            gateway_id: Gateway ID
            description: Gateway description
            protocol_configuration: Protocol configuration
            log_delivery_configuration: Log delivery configuration
            tags: Resource tags list

        Returns:
            RequestResult: Result of the API call

        Raises:
            ValueError: If all optional parameters are None
        """
        # Validate that not all optional parameters are None
        if all(param is None for param in [
            description,
            protocol_configuration,
            log_delivery_configuration,
            tags
        ]):
            updateable_fields = [
                "description",
                "protocol_configuration",
                "log_delivery_configuration",
                "tags"
            ]
            msg = f"At least one parameter must be provided for update. Available fields: {', '.join(updateable_fields)}"
            raise ValueError(msg)

        body = UpdateCoreGatewayRequestBody(
            description=description,
            protocol_configuration=protocol_configuration,
            log_delivery_configuration=log_delivery_configuration,
            tags=tags,
        )
        request = UpdateCoreGatewayRequest(gateway_id=gateway_id, body=body)
        return self._execute(lambda api: api.update_core_gateway(request))

    def delete_gateway(self, gateway_id: str) -> RequestResult:
        """
        Delete a gateway.

        Args:
            gateway_id: Gateway ID

        Returns:
            RequestResult: Result of the API call
        """
        request = DeleteCoreGatewayRequest(gateway_id=gateway_id)
        return self._execute(lambda api: api.delete_core_gateway(request))

    def get_gateway(self, gateway_id: str) -> RequestResult:
        """
        Get details of a gateway.

        Args:
            gateway_id: Gateway ID

        Returns:
            RequestResult: Result of the API call
        """
        request = ShowCoreGatewayRequest(gateway_id=gateway_id)
        return self._execute(lambda api: api.show_core_gateway(request))

    def list_gateways(
        self,
        name: str | None = None,
        status: str | None = None,
        gateway_id: str | None = None,
        tag_key_exists: list[str] | None = None,
        tag_key_matches: list[str] | None = None,
        tag_value_matches: list[str] | None = None,
        tag_match_policy: str | None = None,
        limit: int | None = None,
        offset: int | None = None
    ) -> RequestResult:
        """
        List gateways with optional filters.

        Args:
            name: Gateway name filter
            status: Gateway status filter
            gateway_id: Gateway ID filter
            tag_key_exists: Filter by tag key existence
            tag_key_matches: Filter by tag key-value pairs (keys)
            tag_value_matches: Filter by tag key-value pairs (values)
            tag_match_policy: Tag match policy, "ALL" or "ANY"
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            RequestResult: Result of the API call
        """
        request = ListCoreGatewaysRequest(
            name=name,
            status=status,
            gateway_id=gateway_id,
            tag_key_exists=tag_key_exists,
            tag_key_matches=tag_key_matches,
            tag_value_matches=tag_value_matches,
            tag_match_policy=tag_match_policy,
            limit=limit,
            offset=offset,
        )
        return self._execute(lambda api: api.list_core_gateways(request))

    def create_gateway_target(
        self,
        gateway_id: str,
        name: str | None = None,
        description: str | None = None,
        target_configuration: dict[str, Any] | None = None,
        credential_provider_configuration: dict[str, Any] | None = None
    ) -> RequestResult:
        """
        Create a new gateway target.

        Args:
            gateway_id: Gateway ID
            name: Target name, default is target-<random-string>
            description: Target description
            target_configuration: Target configuration
            credential_provider_configuration: Credential provider configuration

        Returns:
            RequestResult: Result of the API call
        """
        # Set default name if not provided
        if name is None:
            name = f"target-{generate_random_string(8)}"

        # Set default credential provider configuration if not provided
        if credential_provider_configuration is None:
            credential_provider_configuration = {"credential_provider_type": "none"}

        body = CreateCoreGatewayTargetRequestBody(
            name=name,
            description=description,
            target_configuration=target_configuration,
            credential_provider_configuration=credential_provider_configuration,
        )
        request = CreateCoreGatewayTargetRequest(gateway_id=gateway_id, body=body)
        return self._execute(lambda api: api.create_core_gateway_target(request))

    def update_gateway_target(
        self,
        gateway_id: str,
        target_id: str,
        name: str | None = None,
        description: str | None = None,
        target_configuration: dict[str, Any] | None = None,
        credential_provider_configuration: dict[str, Any] | None = None
    ) -> RequestResult:
        """
        Update an existing gateway target.

        Args:
            gateway_id: Gateway ID
            target_id: Target ID
            name: Target name
            description: Target description
            target_configuration: Target configuration
            credential_provider_configuration: Credential provider configuration

        Returns:
            RequestResult: Result of the API call

        Raises:
            ValueError: If all optional parameters are None
        """
        # Validate that not all optional parameters are None
        if all(param is None for param in [
            name,
            description,
            target_configuration,
            credential_provider_configuration
        ]):
            updateable_fields = [
                "name",
                "description",
                "target_configuration",
                "credential_provider_configuration"
            ]
            msg = f"At least one parameter must be provided for update. Available fields: {', '.join(updateable_fields)}"
            raise ValueError(msg)

        body = UpdateCoreGatewayTargetRequestBody(
            name=name,
            description=description,
            target_configuration=target_configuration,
            credential_provider_configuration=credential_provider_configuration,
        )
        request = UpdateCoreGatewayTargetRequest(gateway_id=gateway_id, target_id=target_id, body=body)
        return self._execute(lambda api: api.update_core_gateway_target(request))

    def delete_gateway_target(self, gateway_id: str, target_id: str) -> RequestResult:
        """
        Delete a gateway target.

        Args:
            gateway_id: Gateway ID
            target_id: Target ID

        Returns:
            RequestResult: Result of the API call
        """
        request = DeleteCoreGatewayTargetRequest(gateway_id=gateway_id, target_id=target_id)
        return self._execute(lambda api: api.delete_core_gateway_target(request))

    def get_gateway_target(self, gateway_id: str, target_id: str) -> RequestResult:
        """
        Get details of a gateway target.

        Args:
            gateway_id: Gateway ID
            target_id: Target ID

        Returns:
            RequestResult: Result of the API call
        """
        request = ShowCoreGatewayTargetRequest(gateway_id=gateway_id, target_id=target_id)
        return self._execute(lambda api: api.show_core_gateway_target(request))

    def list_gateway_targets(
        self,
        gateway_id: str,
        limit: int | None = None,
        offset: int | None = None
    ) -> RequestResult:
        """
        List gateway targets with pagination.

        Args:
            gateway_id: Gateway ID
            limit: Maximum number of results
            offset: Offset for pagination

        Returns:
            RequestResult: Result of the API call
        """
        request = ListCoreGatewayTargetsRequest(gateway_id=gateway_id, limit=limit, offset=offset)
        return self._execute(lambda api: api.list_core_gateway_targets(request))
