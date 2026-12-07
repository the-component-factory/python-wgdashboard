"""Asynchronous Python client for WGDashboard."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import aiohttp
from aiohttp.hdrs import METH_GET, METH_POST
from aiointercept import CallbackResult, aiointercept
import pytest

from aiowgdashboard import (
    WGDashboardAuthenticationError,
    WGDashboardClient,
    WGDashboardConnectionError,
    WGDashboardError,
)

from . import load_fixture
from .const import API_KEY, HEADERS, URL

if TYPE_CHECKING:
    from syrupy import SnapshotAssertion


async def test_get_version(responses: aiointercept, client: WGDashboardClient) -> None:
    """Test retrieving the version."""
    responses.get(f"{URL}/api/getDashboardVersion", body=load_fixture("version.json"))
    assert await client.get_version() == "v4.3.4"
    responses.assert_called_once_with(
        f"{URL}/api/getDashboardVersion", METH_GET, headers=HEADERS
    )


async def test_get_configurations(
    responses: aiointercept, client: WGDashboardClient, snapshot: SnapshotAssertion
) -> None:
    """Test retrieving the configurations."""
    responses.get(
        f"{URL}/api/getWireguardConfigurations",
        body=load_fixture("configurations.json"),
    )
    assert await client.get_configurations() == snapshot
    responses.assert_called_once_with(
        f"{URL}/api/getWireguardConfigurations", METH_GET, headers=HEADERS
    )


async def test_get_configuration_info(
    responses: aiointercept, client: WGDashboardClient, snapshot: SnapshotAssertion
) -> None:
    """Test retrieving a configuration with its peers."""
    responses.get(
        f"{URL}/api/getWireguardConfigurationInfo?configurationName=wg0",
        body=load_fixture("configuration_info.json"),
    )
    info = await client.get_configuration_info("wg0")
    assert info == snapshot
    phone, laptop = info.peers
    assert phone.connected
    assert phone.data_sent == 2.0
    assert phone.data_received == 1.0
    assert not laptop.connected
    responses.assert_called_once_with(
        f"{URL}/api/getWireguardConfigurationInfo",
        METH_GET,
        params={"configurationName": "wg0"},
        headers=HEADERS,
    )


async def test_toggle_configuration(
    responses: aiointercept, client: WGDashboardClient
) -> None:
    """Test bringing an interface up or down."""
    responses.get(
        f"{URL}/api/toggleWireguardConfiguration?configurationName=wg0",
        json={"status": True, "message": None, "data": False},
    )
    assert await client.toggle_configuration("wg0") is False
    responses.assert_called_once_with(
        f"{URL}/api/toggleWireguardConfiguration",
        METH_GET,
        params={"configurationName": "wg0"},
        headers=HEADERS,
    )


@pytest.mark.parametrize(
    ("method", "endpoint"),
    [
        pytest.param("restrict_peers", "restrictPeers", id="restrict"),
        pytest.param("allow_access_peers", "allowAccessPeers", id="allow"),
    ],
)
async def test_peer_access(
    responses: aiointercept, client: WGDashboardClient, method: str, endpoint: str
) -> None:
    """Test restricting and allowing peers."""
    responses.post(
        f"{URL}/api/{endpoint}/wg0",
        json={"status": True, "message": "Allow access successfully", "data": None},
    )
    await getattr(client, method)("wg0", ["peer-key"])
    responses.assert_called_once_with(
        f"{URL}/api/{endpoint}/wg0",
        METH_POST,
        json={"peers": ["peer-key"]},
        headers=HEADERS,
    )


async def test_url_with_prefix(responses: aiointercept) -> None:
    """Test that the client keeps the app prefix of the URL."""
    responses.get(
        "https://example.com/wgd/api/getDashboardVersion",
        body=load_fixture("version.json"),
    )
    async with (
        aiohttp.ClientSession() as session,
        WGDashboardClient(
            "https://example.com/wgd/", API_KEY, session=session
        ) as client,
    ):
        assert await client.get_version() == "v4.3.4"


async def test_own_session(responses: aiointercept) -> None:
    """Test that the client makes and closes its own session."""
    responses.get(f"{URL}/api/getDashboardVersion", body=load_fixture("version.json"))
    async with WGDashboardClient(URL, API_KEY) as client:
        assert await client.get_version() == "v4.3.4"
        assert client.session is not None
    assert client.session.closed


async def test_unauthorized(responses: aiointercept, client: WGDashboardClient) -> None:
    """Test that a rejected API key raises an authentication error."""
    responses.get(
        f"{URL}/api/getWireguardConfigurations",
        status=401,
        json={"status": False, "message": "API Key does not exist", "data": None},
    )
    with pytest.raises(WGDashboardAuthenticationError):
        await client.get_configurations()


@pytest.mark.parametrize(
    ("status", "kwargs"),
    [
        pytest.param(
            200,
            {"json": {"status": False, "message": "No config", "data": None}},
            id="status_false",
        ),
        pytest.param(
            404,
            {"json": {"status": True, "message": None, "data": None}},
            id="not_found",
        ),
        pytest.param(500, {"body": "Internal Server Error"}, id="not_json"),
        pytest.param(200, {"json": ["unexpected"]}, id="not_an_object"),
        pytest.param(
            200, {"json": {"status": True, "message": None}}, id="missing_data"
        ),
    ],
)
async def test_errors(
    responses: aiointercept,
    client: WGDashboardClient,
    status: int,
    kwargs: dict[str, object],
) -> None:
    """Test that failed requests raise WGDashboardError."""
    responses.get(f"{URL}/api/getWireguardConfigurations", status=status, **kwargs)
    with pytest.raises(WGDashboardError):
        await client.get_configurations()


async def test_connection_error(
    responses: aiointercept, client: WGDashboardClient
) -> None:
    """Test that a connection error raises WGDashboardConnectionError."""
    responses.get(f"{URL}/api/getWireguardConfigurations", exception=True)
    with pytest.raises(WGDashboardConnectionError):
        await client.get_configurations()


async def test_timeout(responses: aiointercept) -> None:
    """Test that a timeout raises WGDashboardConnectionError."""

    async def slow_response(*_args: object, **_kwargs: object) -> CallbackResult:
        await asyncio.sleep(1)
        return CallbackResult(body=load_fixture("configurations.json"))

    responses.get(f"{URL}/api/getWireguardConfigurations", callback=slow_response)
    async with (
        aiohttp.ClientSession() as session,
        WGDashboardClient(URL, API_KEY, session=session, request_timeout=0) as client,
    ):
        with pytest.raises(WGDashboardConnectionError):
            await client.get_configurations()
