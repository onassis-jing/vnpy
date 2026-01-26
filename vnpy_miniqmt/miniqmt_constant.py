"""
miniQMT 常量映射定义
"""

from vnpy.trader.constant import Direction, Exchange, Status, OrderType


# 交易所映射: vnpy Exchange -> miniQMT 后缀
EXCHANGE_VT2MINIQMT: dict[Exchange, str] = {
    Exchange.SSE: ".SH",
    Exchange.SZSE: ".SZ",
}

EXCHANGE_MINIQMT2VT: dict[str, Exchange] = {
    ".SH": Exchange.SSE,
    ".SZ": Exchange.SZSE,
    "SH": Exchange.SSE,
    "SZ": Exchange.SZSE,
}


# 交易方向映射
# xtconstant.STOCK_BUY = 23, xtconstant.STOCK_SELL = 24
DIRECTION_VT2MINIQMT: dict[Direction, int] = {
    Direction.LONG: 23,   # STOCK_BUY
    Direction.SHORT: 24,  # STOCK_SELL
}

DIRECTION_MINIQMT2VT: dict[int, Direction] = {
    23: Direction.LONG,   # STOCK_BUY
    24: Direction.SHORT,  # STOCK_SELL
}


# 订单状态映射
# miniQMT 订单状态常量
ORDER_STATUS_MINIQMT2VT: dict[int, Status] = {
    0: Status.SUBMITTING,    # ORDER_UNREPORTED - 未报
    1: Status.SUBMITTING,    # ORDER_WAIT_REPORTING - 待报
    2: Status.NOTTRADED,     # ORDER_REPORTED - 已报
    3: Status.NOTTRADED,     # ORDER_REPORTED_CANCEL - 已报待撤
    4: Status.PARTTRADED,    # ORDER_PARTSUCC_CANCEL - 部成待撤
    5: Status.CANCELLED,     # ORDER_PART_CANCEL - 部撤
    6: Status.CANCELLED,     # ORDER_CANCELED - 已撤
    7: Status.PARTTRADED,    # ORDER_PART_SUCC - 部成
    8: Status.ALLTRADED,     # ORDER_SUCCEEDED - 已成
    9: Status.REJECTED,      # ORDER_JUNK - 废单
    10: Status.SUBMITTING,   # ORDER_UNKNOWN - 未知
}


# 订单类型映射
ORDERTYPE_VT2MINIQMT: dict[OrderType, int] = {
    OrderType.LIMIT: 11,     # LATEST_PRICE - 最新价
    OrderType.MARKET: 12,    # FIVE_LEVEL_MARKET - 五档即成剩撤
}

ORDERTYPE_MINIQMT2VT: dict[int, OrderType] = {
    11: OrderType.LIMIT,
    12: OrderType.MARKET,
}


def to_miniqmt_symbol(symbol: str, exchange: Exchange) -> str:
    """
    将 vnpy 格式的代码转换为 miniQMT 格式
    例如: 600000, Exchange.SSE -> 600000.SH
    """
    suffix = EXCHANGE_VT2MINIQMT.get(exchange, ".SH")
    return f"{symbol}{suffix}"


def from_miniqmt_symbol(code: str) -> tuple[str, Exchange]:
    """
    将 miniQMT 格式的代码转换为 vnpy 格式
    例如: 600000.SH -> (600000, Exchange.SSE)
    """
    if "." in code:
        symbol, suffix = code.rsplit(".", 1)
        exchange = EXCHANGE_MINIQMT2VT.get(suffix, Exchange.SSE)
    else:
        symbol = code
        exchange = Exchange.SSE
    return symbol, exchange
