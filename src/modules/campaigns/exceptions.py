class CampaignNotFoundError(Exception):
    """Represent a campaign missing from Keitaro."""

    def __init__(self, campaign_id: int) -> None:
        self.campaign_id: int = campaign_id
        super().__init__(f"Campaign {campaign_id} was not found.")


class CampaignStreamNotFoundError(Exception):
    """Represent a stream missing from the selected campaign."""

    def __init__(self, campaign_id: int, stream_id: int) -> None:
        self.campaign_id: int = campaign_id
        self.stream_id: int = stream_id
        super().__init__(campaign_id, stream_id)

    def __str__(self) -> str:
        """Describe the missing stream within its campaign."""
        return (
            f"Stream {self.stream_id} was not found "
            f"in campaign {self.campaign_id}."
        )


class StreamOffersNotSupportedError(Exception):
    """Represent a stream that does not route traffic to offers."""

    def __init__(self, stream_id: int) -> None:
        self.stream_id: int = stream_id
        super().__init__(f"Stream {stream_id} does not support offers.")


class OfferNotFoundError(Exception):
    """Represent an offer missing from the Keitaro catalog."""

    def __init__(self, offer_id: int) -> None:
        self.offer_id: int = offer_id
        super().__init__(f"Offer {offer_id} was not found.")
