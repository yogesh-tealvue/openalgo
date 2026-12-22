# Mapping OpenAlgo API Request https://openalgo.in/docs
# Mapping aetram Broking Parameters https://symphonyfintech.com/xts-trading-front-end-api/

from utils.logging import get_logger

logger = get_logger(__name__)


def _as_number(value, default=0):
    """Return a JSON number for XTS price/quantity fields."""
    if value in (None, ""):
        return default
    text = str(value).strip()
    if text.isdecimal() or (text.startswith("-") and text[1:].isdecimal()):
        return int(text)
    number = float(value)
    return int(number) if number.is_integer() else number


def transform_data(data, token):
    """
    Transforms the new API request structure to the current expected structure.
    """
    # XTS expects numeric instrument, quantity, and price values in the JSON
    # body (not numeric strings).
    transformed = {
        "exchangeSegment": map_exchange(data["exchange"]),
        "exchangeInstrumentID": _as_number(token),
        "productType": map_product_type(data["product"]),
        "orderType": map_order_type(data["pricetype"]),
        "orderSide": data["action"].upper(),
        "timeInForce": "DAY",
        "disclosedQuantity": int(data.get("disclosed_quantity") or 0),
        "orderQuantity": int(data["quantity"]),
        "limitPrice": _as_number(data.get("price")),
        "stopPrice": _as_number(data.get("trigger_price")),
        "orderUniqueIdentifier": "openalgo",
    }
    logger.info(f"transformed data: {transformed}")
    return transformed


def transform_modify_order_data(data, token):
    return {
        "appOrderID": data["orderid"],
        "modifiedProductType": map_product_type(data["product"]),
        "modifiedOrderType": map_order_type(data["pricetype"]),
        "modifiedOrderQuantity": int(data["quantity"]),
        "modifiedDisclosedQuantity": int(data.get("disclosed_quantity") or 0),
        "modifiedLimitPrice": _as_number(data.get("price")),
        "modifiedStopPrice": _as_number(data.get("trigger_price")),
        "modifiedTimeInForce": "DAY",
        "orderUniqueIdentifier": "openalgo",
    }


def map_exchange(exchange):
    """
    Maps the new exchange to the existing exchange.
    """
    exchange_mapping = {
        "NSE": "NSECM",
        "BSE": "BSECM",
        "MCX": "MCXFO",
        "NFO": "NSEFO",
        "BFO": "BSEFO",
        "CDS": "NSECD",
        "EXCHANGE": "EXCHANGE",
    }
    return exchange_mapping.get(exchange, "EXCHANGE")


def map_order_type(pricetype):
    """
    Maps the new pricetype to the existing order type.
    """
    order_type_mapping = {
        "MARKET": "MARKET",
        "LIMIT": "LIMIT",
        "SL": "STOPLIMIT",
        "SL-M": "STOPMARKET",
    }
    return order_type_mapping.get(pricetype, "MARKET")  # Default to MARKET if not found


def map_product_type(product):
    """
    Maps the new product type to the existing product type.
    """
    product_type_mapping = {
        "CNC": "CNC",
        "NRML": "NRML",
        "MIS": "MIS",
    }
    return product_type_mapping.get(product, "MIS")  # Default to INTRADAY if not found


def reverse_map_product_type(exchange, product):
    """
    Reverse maps the broker product type to the OpenAlgo product type, considering the exchange.
    """
    # Exchange to OpenAlgo product type mapping for 'D'
    exchange_mapping = {
        "CNC": "CNC",
        "NRML": "NRML",
        "MIS": "MIS",
    }

    return exchange_mapping.get(product)
