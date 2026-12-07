"""Asynchronous Python client for WGDashboard."""

from collections.abc import AsyncGenerator

import aiohttp
from aiointercept import aiointercept
import pytest

from aiowgdashboard import WGDashboardClient
from syrupy import SnapshotAssertion

from .const import API_KEY, URL
from .syrupy import WGDashboardSnapshotExtension


@pytest.fixture(name="snapshot")
def snapshot_assertion(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    """Return snapshot assertion fixture with the WGDashboard extension."""
    return snapshot.use_extension(WGDashboardSnapshotExtension)


@pytest.fixture
async def client() -> AsyncGenerator[WGDashboardClient]:
    """Return a WGDashboard client."""
    async with (
        aiohttp.ClientSession() as session,
        WGDashboardClient(URL, API_KEY, session=session) as wgdashboard_client,
    ):
        yield wgdashboard_client


@pytest.fixture(name="responses")
async def aiointercept_fixture() -> AsyncGenerator[aiointercept]:
    """Return aiointercept fixture."""
    async with aiointercept(mock_external_urls=True) as mocked_responses:
        yield mocked_responses
