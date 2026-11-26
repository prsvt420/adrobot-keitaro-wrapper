class KeitaroClientError(Exception):
    """Represent a failure while communicating with Keitaro."""


class KeitaroHTTPError(KeitaroClientError):
    """Represent an unsuccessful HTTP response from Keitaro."""

    def __init__(self, status_code: int) -> None:
        self.status_code: int = status_code
        super().__init__(f"Keitaro returned HTTP {status_code}.")
