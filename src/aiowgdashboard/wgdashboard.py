"""Asynchronous Python client for WGDashboard."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Any, Self

from aiohttp import ClientError, ClientSession
from aiohttp.hdrs import METH_GET, METH_POST
from mashumaro.exceptions import InvalidFieldValue, MissingField
import orjson
from yarl import URL

from aiowgdashboard.exceptions import (
    WGDashboardAuthenticationError,
    WGDashboardConnectionError,
    WGDashboardError,
)
from aiowgdashboard.models import (
    Configuration,
    ConfigurationInfo,
    ConfigurationInfoResponse,
    ConfigurationsResponse,
    ToggleResponse,
    VersionResponse,
)

if TYPE_CHECKING:
    from collections.abc import Callable

VERSION = "1"

API_KEY_HEADER = "wg-dashboard-apikey"


def _decode[T](decoder: Callable[[bytes], T], body: bytes) -> T:
    """Decode a response body and raise WGDashboardError when it does not match."""
    try:
        return decoder(body)
    except (
        MissingField,
        InvalidFieldValue,
        orjson.JSONDecodeError,  # pylint: disable=no-member
    ) as err:
        msg = f"Unable to parse the response of WGDashboard: {err}"
        raise WGDashboardError(msg) from err


@dataclass
class WGDashboardClient:
    """Main class for handling connections with WGDashboard.

    The URL is the address of the dashboard, with the app prefix if one is
    set, for example http://192.168.1.2:10086.
    """

    url: URL | str
    api_key: str
    session: ClientSession | None = None
    request_timeout: int = 10
    _close_session: bool = False

    def _api_url(self, endpoint: str) -> URL:
        url = URL(self.url)
        return url.with_path(f"{url.path.rstrip('/')}/api/{endpoint}")

    async def _request(
        self,
        endpoint: str,
        *,
        method: str = METH_GET,
        params: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
    ) -> bytes:
        """Handle a request to WGDashboard and return the body.

        WGDashboard answers errors with status 200 and "status": false, so
        this checks the status in the body too.
        """
        url = self._api_url(endpoint)
        if self.session is None:
            self.session = ClientSession()
            self._close_session = True

        headers = {
            "User-Agent": f"python-wgdashboard/{VERSION}",
            API_KEY_HEADER: self.api_key,
        }

        try:
            async with asyncio.timeout(self.request_timeout):
                response = await self.session.request(
                    method, url, headers=headers, params=params, json=json
                )
                body = await response.read()
        except TimeoutError as err:
            msg = f"Timeout occurred while connecting to {url}"
            raise WGDashboardConnectionError(msg) from err
        except ClientError as err:
            msg = f"Error occurred while communicating with {url}: {err}"
            raise WGDashboardConnectionError(msg) from err

        if response.status == HTTPStatus.UNAUTHORIZED:
            msg = f"Authentication failed for {url}"
            raise WGDashboardAuthenticationError(msg)

        try:
            payload = orjson.loads(body)  # pylint: disable=no-member
        except orjson.JSONDecodeError as err:  # pylint: disable=no-member
            msg = f"Unexpected response with status {response.status} from {url}"
            raise WGDashboardError(msg) from err

        if (
            response.status >= HTTPStatus.BAD_REQUEST
            or not isinstance(payload, dict)
            or payload.get("status") is not True
        ):
            detail = payload.get("message") if isinstance(payload, dict) else None
            msg = f"Request to {url} failed (status {response.status}): {detail}"
            raise WGDashboardError(msg)

        return body

    async def get_version(self) -> str:
        """Return the version of WGDashboard, for example "v4.3.4"."""
        body = await self._request("getDashboardVersion")
        return _decode(VersionResponse.from_json, body).data

    async def get_configurations(self) -> list[Configuration]:
        """Return all WireGuard and AmneziaWG configurations."""
        body = await self._request("getWireguardConfigurations")
        return _decode(ConfigurationsResponse.from_json, body).data

    async def get_configuration_info(self, name: str) -> ConfigurationInfo:
        """Return a configuration with its peers and restricted peers."""
        body = await self._request(
            "getWireguardConfigurationInfo", params={"configurationName": name}
        )
        return _decode(ConfigurationInfoResponse.from_json, body).data

    async def toggle_configuration(self, name: str) -> bool:
        """Bring the interface of a configuration up or down.

        WGDashboard only toggles the interface, so check the status first.
        WGDashboard brings the interface up again at its next start only when
        this call brought it up. Return the new status.
        """
        body = await self._request(
            "toggleWireguardConfiguration", params={"configurationName": name}
        )
        return _decode(ToggleResponse.from_json, body).data

    async def restrict_peers(self, configuration: str, peer_ids: list[str]) -> None:
        """Block peers. WGDashboard removes them from the interface."""
        await self._request(
            f"restrictPeers/{configuration}",
            method=METH_POST,
            json={"peers": peer_ids},
        )

    async def allow_access_peers(self, configuration: str, peer_ids: list[str]) -> None:
        """Unblock restricted peers. WGDashboard adds them to the interface."""
        await self._request(
            f"allowAccessPeers/{configuration}",
            method=METH_POST,
            json={"peers": peer_ids},
        )

    async def close(self) -> None:
        """Close open client session."""
        if self.session and self._close_session:
            await self.session.close()

    async def __aenter__(self) -> Self:
        """Async enter."""
        return self

    async def __aexit__(self, *_exc_info: object) -> None:
        """Async exit."""
        await self.close()
