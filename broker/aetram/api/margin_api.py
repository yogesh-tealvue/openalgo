from utils.logging import get_logger

logger = get_logger(__name__)


def calculate_margin_api(positions, auth):
    """
    Calculate margin requirement for a basket of positions.

    Note: Aetram Trades does not provide a margin calculator API.

    Args:
        positions: List of positions in OpenAlgo format
        auth: Authentication token for Aetram Trades

    Raises:
        NotImplementedError: Aetram Trades does not support margin calculator API
    """
    logger.warning("Aetram Trades does not provide margin calculator API")
    raise NotImplementedError("Aetram Trades does not support margin calculator API")
