class OfferNotFoundError(Exception):
    """Represent an offer missing from the Keitaro catalog."""

    def __init__(self, offer_id: int) -> None:
        self.offer_id: int = offer_id
        super().__init__(f"Offer {offer_id} was not found.")
