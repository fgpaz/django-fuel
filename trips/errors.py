class TripError(Exception):
    """A trip that cannot be planned, with a message fit for the API client."""


class LocationNotFound(TripError):
    pass


class NoRoute(TripError):
    pass


class OutOfFuel(TripError):
    pass


class MapServiceUnavailable(TripError):
    pass
