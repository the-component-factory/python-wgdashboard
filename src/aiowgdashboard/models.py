"""Models for WGDashboard."""

from __future__ import annotations

from dataclasses import dataclass, field

from mashumaro import field_options
from mashumaro.mixins.orjson import DataClassORJSONMixin

# WGDashboard sets the status of a peer to "running" when its latest handshake
# is less than 3 minutes old.
PEER_STATUS_RUNNING = "running"


@dataclass(frozen=True)
class DataUsage(DataClassORJSONMixin):
    """Data usage of a configuration in GiB, from the view of the server."""

    total: float = field(metadata=field_options(alias="Total"))
    sent: float = field(metadata=field_options(alias="Sent"))
    received: float = field(metadata=field_options(alias="Receive"))


@dataclass(frozen=True)
class Configuration(DataClassORJSONMixin):
    """A WireGuard or AmneziaWG configuration, which is one interface."""

    name: str = field(metadata=field_options(alias="Name"))
    # True when the interface is up.
    status: bool = field(metadata=field_options(alias="Status"))
    public_key: str = field(metadata=field_options(alias="PublicKey"))
    address: str = field(metadata=field_options(alias="Address"))
    listen_port: str = field(metadata=field_options(alias="ListenPort"))
    # "wg" for WireGuard or "awg" for AmneziaWG.
    protocol: str = field(metadata=field_options(alias="Protocol"))
    connected_peers: int = field(metadata=field_options(alias="ConnectedPeers"))
    total_peers: int = field(metadata=field_options(alias="TotalPeers"))
    data_usage: DataUsage = field(metadata=field_options(alias="DataUsage"))


@dataclass(frozen=True)
class Peer(DataClassORJSONMixin):
    """A peer of a configuration.

    The data amounts are in GiB, from the view of the server. The total
    values count since the interface started. The cumulative values count the
    earlier runs of the interface.
    """

    # The public key of the peer.
    id: str
    name: str
    status: str
    # The time since the latest handshake, for example "0:01:23", or
    # "No Handshake". WGDashboard updates it every 10 seconds.
    latest_handshake: str
    allowed_ip: str
    endpoint: str
    total_sent: float
    total_receive: float
    total_data: float
    cumu_sent: float
    cumu_receive: float
    cumu_data: float

    @property
    def connected(self) -> bool:
        """Return True if the latest handshake is less than 3 minutes old."""
        return self.status == PEER_STATUS_RUNNING

    @property
    def data_sent(self) -> float:
        """Return the data in GiB that the server sent to the peer."""
        return self.cumu_sent + self.total_sent

    @property
    def data_received(self) -> float:
        """Return the data in GiB that the server received from the peer."""
        return self.cumu_receive + self.total_receive


@dataclass(frozen=True)
class ConfigurationInfo(DataClassORJSONMixin):
    """A configuration with its peers."""

    configuration: Configuration = field(
        metadata=field_options(alias="configurationInfo")
    )
    peers: list[Peer] = field(metadata=field_options(alias="configurationPeers"))
    # Peers that WGDashboard removed from the interface to block them.
    restricted_peers: list[Peer] = field(
        metadata=field_options(alias="configurationRestrictedPeers")
    )


@dataclass(frozen=True)
class ConfigurationsResponse(DataClassORJSONMixin):
    """Response of the getWireguardConfigurations endpoint."""

    data: list[Configuration]


@dataclass(frozen=True)
class ConfigurationInfoResponse(DataClassORJSONMixin):
    """Response of the getWireguardConfigurationInfo endpoint."""

    data: ConfigurationInfo


@dataclass(frozen=True)
class ToggleResponse(DataClassORJSONMixin):
    """Response of the toggleWireguardConfiguration endpoint."""

    # The new status of the interface.
    data: bool


@dataclass(frozen=True)
class VersionResponse(DataClassORJSONMixin):
    """Response of the getDashboardVersion endpoint."""

    data: str
