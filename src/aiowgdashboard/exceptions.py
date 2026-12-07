"""Asynchronous Python client for WGDashboard."""


class WGDashboardError(Exception):
    """Generic exception."""


class WGDashboardConnectionError(WGDashboardError):
    """WGDashboard cannot be reached."""


class WGDashboardAuthenticationError(WGDashboardError):
    """WGDashboard rejected the API key.

    WGDashboard also rejects every request with an API key when the API key
    function is turned off in its settings.
    """
