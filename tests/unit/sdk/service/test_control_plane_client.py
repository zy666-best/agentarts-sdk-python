"""Unit tests for the raw control-plane channel (FE2026112500229 SF-1).

Covers construction, region/endpoint resolution, timeout/retry/SSL propagation,
credential-error passthrough and log redaction. No network calls are made.
"""

import logging

import pytest
from huaweicloudsdkagentarts.v1 import AgentArtsAsyncClient, AgentArtsClient

from agentarts.sdk.service import ControlPlaneClient
from agentarts.sdk.service import control_plane_client as cpc

REGION = "cn-southwest-2"
EXPECTED_ENDPOINT = "https://agentarts.cn-southwest-2.myhuaweicloud.com"
FAKE_AK = "unit-test-ak"
FAKE_SK = "unit-test-sk"


@pytest.fixture
def creds_env(monkeypatch):
    monkeypatch.setenv("HUAWEICLOUD_SDK_AK", FAKE_AK)
    monkeypatch.setenv("HUAWEICLOUD_SDK_SK", FAKE_SK)
    # Without a project id the upstream credential chain calls IAM during build().
    monkeypatch.setenv("HUAWEICLOUD_SDK_PROJECT_ID", "unit-test-project")
    monkeypatch.setenv("HUAWEICLOUD_SDK_REGION", REGION)
    monkeypatch.delenv("AGENTARTS_CONTROL_ENDPOINT", raising=False)


def test_region_and_endpoint(creds_env):
    cp = ControlPlaneClient(REGION)
    assert cp.region == REGION
    assert cp.endpoint == EXPECTED_ENDPOINT


def test_exposes_generated_clients(creds_env):
    cp = ControlPlaneClient(REGION)
    assert isinstance(cp.sync_client, AgentArtsClient)
    assert isinstance(cp.async_client, AgentArtsAsyncClient)


def test_region_resolved_from_env(creds_env):
    cp = ControlPlaneClient()
    assert cp.region == REGION
    assert cp.endpoint == EXPECTED_ENDPOINT


def test_endpoint_argument_wins(creds_env):
    cp = ControlPlaneClient(REGION, endpoint="https://example.internal")
    assert cp.endpoint == "https://example.internal"


def test_endpoint_env_override(creds_env, monkeypatch):
    monkeypatch.setenv("AGENTARTS_CONTROL_ENDPOINT", "https://env.internal")
    cp = ControlPlaneClient(REGION)
    assert cp.endpoint == "https://env.internal"


def test_timeout_and_retry_propagated(creds_env):
    cp = ControlPlaneClient(REGION, timeout=12.0, retry_times=3)
    assert cp.timeout == 12.0
    assert cp.retry_times == 3
    assert cp.sync_client._config.timeout == 12.0
    assert cp.sync_client._config.retry_times == 3


def test_retry_defaults_to_zero(creds_env):
    cp = ControlPlaneClient(REGION)
    assert cp.retry_times == 0
    assert cp.sync_client._config.retry_times == 0


def test_ssl_verified_by_default(creds_env):
    cp = ControlPlaneClient(REGION)
    assert cp.sync_client._config.ignore_ssl_verification is False


def test_ssl_can_be_disabled(creds_env):
    cp = ControlPlaneClient(REGION, verify_ssl=False)
    assert cp.sync_client._config.ignore_ssl_verification is True


def test_ssl_ca_bundle_path(creds_env, tmp_path):
    ca = tmp_path / "ca.pem"
    ca.write_text("dummy")
    cp = ControlPlaneClient(REGION, verify_ssl=str(ca))
    assert cp.sync_client._config.ssl_ca_cert == str(ca)


def test_injected_clients_bypass_credential_chain(monkeypatch):
    def boom():
        raise AssertionError("credential chain must not run when clients are injected")

    monkeypatch.setattr(cpc, "create_credential", boom)
    sync, async_ = object(), object()
    cp = ControlPlaneClient(REGION, sync_client=sync, async_client=async_)
    assert cp.sync_client is sync
    assert cp.async_client is async_


def test_credential_error_is_not_swallowed(creds_env, monkeypatch):
    class CredentialFailure(Exception):
        pass

    def boom():
        raise CredentialFailure("no credentials")

    monkeypatch.setattr(cpc, "create_credential", boom)
    with pytest.raises(CredentialFailure):
        ControlPlaneClient(REGION)


def test_construction_log_omits_secrets(creds_env, caplog):
    with caplog.at_level(logging.INFO, logger=cpc.__name__):
        ControlPlaneClient(REGION, timeout=15.0, retry_times=2)

    text = caplog.text
    assert FAKE_AK not in text
    assert FAKE_SK not in text
    assert REGION in text
    assert EXPECTED_ENDPOINT in text
    assert "retry_times=2" in text


def test_unreachable_endpoint_raises_sdk_error(creds_env):
    """FE ch.9: an invalid endpoint surfaces as an upstream SDK error, not a swallowed one."""
    from huaweicloudsdkagentarts.v1 import ListCoreRuntimesRequest
    from huaweicloudsdkcore.exceptions.exceptions import SdkException

    cp = ControlPlaneClient(REGION, endpoint="https://127.0.0.1:1", timeout=1.0)
    with pytest.raises(SdkException):
        cp.sync_client.list_core_runtimes(ListCoreRuntimesRequest(limit=1))
