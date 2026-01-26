"""
miniQMT 交易接口

基于迅投 XtQuant 实现的 A 股交易接口
"""

from datetime import datetime
from threading import Thread
from typing import Any

from vnpy.event import EventEngine
from vnpy.trader.gateway import BaseGateway
from vnpy.trader.object import (
    TickData,
    OrderData,
    TradeData,
    PositionData,
    AccountData,
    ContractData,
    OrderRequest,
    CancelRequest,
    SubscribeRequest,
)
from vnpy.trader.constant import (
    Direction,
    Exchange,
    Status,
    Product,
    OrderType,
)

from .miniqmt_constant import (
    EXCHANGE_VT2MINIQMT,
    DIRECTION_VT2MINIQMT,
    DIRECTION_MINIQMT2VT,
    ORDER_STATUS_MINIQMT2VT,
    ORDERTYPE_VT2MINIQMT,
    to_miniqmt_symbol,
    from_miniqmt_symbol,
)


class MiniqmtGateway(BaseGateway):
    """
    miniQMT 交易接口
    """

    default_name: str = "MINIQMT"

    default_setting: dict = {
        "账户ID": "",
        "客户端路径": "",
    }

    exchanges: list[Exchange] = [Exchange.SSE, Exchange.SZSE]

    def __init__(self, event_engine: EventEngine, gateway_name: str) -> None:
        """构造函数"""
        super().__init__(event_engine, gateway_name)

        self.td_api: MiniqmtTdApi | None = None
        self.md_api: MiniqmtMdApi | None = None

        self.orders: dict[str, OrderData] = {}
        self.order_count: int = 0

    def connect(self, setting: dict) -> None:
        """连接交易服务器"""
        account_id: str = setting["账户ID"]
        client_path: str = setting["客户端路径"]

        if not account_id:
            self.write_log("账户ID不能为空")
            return

        if not client_path:
            self.write_log("客户端路径不能为空")
            return

        # 创建交易接口
        self.td_api = MiniqmtTdApi(self)
        self.td_api.connect(account_id, client_path)

        # 创建行情接口
        self.md_api = MiniqmtMdApi(self)
        self.md_api.connect()

    def close(self) -> None:
        """关闭接口"""
        if self.td_api:
            self.td_api.close()
        if self.md_api:
            self.md_api.close()

    def subscribe(self, req: SubscribeRequest) -> None:
        """订阅行情"""
        if self.md_api:
            self.md_api.subscribe(req)

    def send_order(self, req: OrderRequest) -> str:
        """发送委托"""
        if not self.td_api:
            return ""

        self.order_count += 1
        orderid: str = f"{self.gateway_name}_{self.order_count}"

        order: OrderData = req.create_order_data(orderid, self.gateway_name)
        order.status = Status.SUBMITTING
        self.orders[orderid] = order
        self.on_order(order)

        self.td_api.send_order(req, orderid)

        return order.vt_orderid

    def cancel_order(self, req: CancelRequest) -> None:
        """撤销委托"""
        if self.td_api:
            self.td_api.cancel_order(req)

    def query_account(self) -> None:
        """查询账户"""
        if self.td_api:
            self.td_api.query_account()

    def query_position(self) -> None:
        """查询持仓"""
        if self.td_api:
            self.td_api.query_position()


class MiniqmtTdApi:
    """
    miniQMT 交易接口
    """

    def __init__(self, gateway: MiniqmtGateway) -> None:
        """构造函数"""
        self.gateway: MiniqmtGateway = gateway
        self.gateway_name: str = gateway.gateway_name

        self.account_id: str = ""
        self.client_path: str = ""

        self.xt_trader: Any = None
        self.connected: bool = False

        # 本地委托号到 miniQMT 委托号的映射
        self.orderid_map: dict[str, int] = {}
        self.sysid_map: dict[int, str] = {}

    def connect(self, account_id: str, client_path: str) -> None:
        """连接交易服务器"""
        self.account_id = account_id
        self.client_path = client_path

        try:
            from xtquant.xttrader import XtQuantTrader
            from xtquant.xttype import StockAccount

            # 创建交易对象
            session_id = int(datetime.now().timestamp())
            self.xt_trader = XtQuantTrader(client_path, session_id)

            # 创建账户对象
            self.account = StockAccount(account_id)

            # 注册回调
            self.xt_trader.register_callback(self)

            # 启动交易线程
            self.xt_trader.start()

            # 连接服务器
            connect_result = self.xt_trader.connect()
            if connect_result != 0:
                self.gateway.write_log(f"交易服务器连接失败，错误码: {connect_result}")
                return

            # 订阅账户
            subscribe_result = self.xt_trader.subscribe(self.account)
            if subscribe_result != 0:
                self.gateway.write_log(f"账户订阅失败，错误码: {subscribe_result}")
                return

            self.connected = True
            self.gateway.write_log("交易服务器连接成功")

            # 查询账户和持仓
            self.query_account()
            self.query_position()

        except ImportError:
            self.gateway.write_log("请先安装 xtquant: pip install xtquant")
        except Exception as e:
            self.gateway.write_log(f"交易服务器连接异常: {e}")

    def close(self) -> None:
        """关闭接口"""
        if self.xt_trader:
            self.xt_trader.stop()
            self.connected = False
            self.gateway.write_log("交易服务器已断开")

    def send_order(self, req: OrderRequest, orderid: str) -> None:
        """发送委托"""
        if not self.connected:
            self.gateway.write_log("交易服务器未连接，无法下单")
            return

        try:
            from xtquant import xtconstant

            # 转换代码格式
            stock_code = to_miniqmt_symbol(req.symbol, req.exchange)

            # 转换交易方向
            order_type = DIRECTION_VT2MINIQMT.get(req.direction, xtconstant.STOCK_BUY)

            # 转换价格类型
            price_type = xtconstant.FIX_PRICE if req.type == OrderType.LIMIT else xtconstant.LATEST_PRICE

            # 发送委托
            seq = self.xt_trader.order_stock_async(
                self.account,
                stock_code,
                order_type,
                int(req.volume),
                price_type,
                req.price,
            )

            if seq < 0:
                self.gateway.write_log(f"委托发送失败，错误码: {seq}")
                # 更新订单状态为拒绝
                order = self.gateway.orders.get(orderid)
                if order:
                    order.status = Status.REJECTED
                    self.gateway.on_order(order)
            else:
                # 记录委托号映射
                self.orderid_map[orderid] = seq
                self.sysid_map[seq] = orderid

        except Exception as e:
            self.gateway.write_log(f"委托发送异常: {e}")

    def cancel_order(self, req: CancelRequest) -> None:
        """撤销委托"""
        if not self.connected:
            self.gateway.write_log("交易服务器未连接，无法撤单")
            return

        try:
            # 查找 miniQMT 委托号
            orderid = req.orderid
            if orderid not in self.orderid_map:
                self.gateway.write_log(f"未找到委托号: {orderid}")
                return

            sysid = self.orderid_map[orderid]

            # 发送撤单请求
            result = self.xt_trader.cancel_order_stock_async(self.account, sysid)
            if result < 0:
                self.gateway.write_log(f"撤单请求失败，错误码: {result}")

        except Exception as e:
            self.gateway.write_log(f"撤单异常: {e}")

    def query_account(self) -> None:
        """查询账户"""
        if not self.connected:
            return

        try:
            asset = self.xt_trader.query_stock_asset(self.account)
            if asset:
                account = AccountData(
                    accountid=self.account_id,
                    balance=asset.total_asset,
                    frozen=asset.total_asset - asset.cash,
                    gateway_name=self.gateway_name,
                )
                self.gateway.on_account(account)
        except Exception as e:
            self.gateway.write_log(f"查询账户异常: {e}")

    def query_position(self) -> None:
        """查询持仓"""
        if not self.connected:
            return

        try:
            positions = self.xt_trader.query_stock_positions(self.account)
            if positions:
                for pos in positions:
                    symbol, exchange = from_miniqmt_symbol(pos.stock_code)

                    position = PositionData(
                        symbol=symbol,
                        exchange=exchange,
                        direction=Direction.LONG,
                        volume=pos.volume,
                        frozen=pos.volume - pos.can_use_volume,
                        price=pos.avg_price,
                        pnl=pos.market_value - pos.volume * pos.avg_price,
                        gateway_name=self.gateway_name,
                    )
                    self.gateway.on_position(position)
        except Exception as e:
            self.gateway.write_log(f"查询持仓异常: {e}")

    # ---- XtQuantTraderCallback 回调方法 ----

    def on_disconnected(self) -> None:
        """连接断开回调"""
        self.connected = False
        self.gateway.write_log("交易服务器连接断开")

    def on_stock_order(self, order: Any) -> None:
        """委托回调"""
        try:
            # 查找本地委托号
            orderid = self.sysid_map.get(order.order_id)
            if not orderid:
                return

            symbol, exchange = from_miniqmt_symbol(order.stock_code)
            direction = DIRECTION_MINIQMT2VT.get(order.order_type, Direction.LONG)
            status = ORDER_STATUS_MINIQMT2VT.get(order.order_status, Status.SUBMITTING)

            order_data = OrderData(
                symbol=symbol,
                exchange=exchange,
                orderid=orderid,
                direction=direction,
                price=order.price,
                volume=order.order_volume,
                traded=order.traded_volume,
                status=status,
                datetime=datetime.now(),
                gateway_name=self.gateway_name,
            )
            self.gateway.on_order(order_data)

        except Exception as e:
            self.gateway.write_log(f"处理委托回调异常: {e}")

    def on_stock_trade(self, trade: Any) -> None:
        """成交回调"""
        try:
            # 查找本地委托号
            orderid = self.sysid_map.get(trade.order_id)
            if not orderid:
                return

            symbol, exchange = from_miniqmt_symbol(trade.stock_code)
            direction = DIRECTION_MINIQMT2VT.get(trade.order_type, Direction.LONG)

            trade_data = TradeData(
                symbol=symbol,
                exchange=exchange,
                orderid=orderid,
                tradeid=str(trade.traded_id),
                direction=direction,
                price=trade.traded_price,
                volume=trade.traded_volume,
                datetime=datetime.now(),
                gateway_name=self.gateway_name,
            )
            self.gateway.on_trade(trade_data)

        except Exception as e:
            self.gateway.write_log(f"处理成交回调异常: {e}")

    def on_order_error(self, order_error: Any) -> None:
        """委托错误回调"""
        self.gateway.write_log(f"委托错误: {order_error.error_msg}")

    def on_cancel_error(self, cancel_error: Any) -> None:
        """撤单错误回调"""
        self.gateway.write_log(f"撤单错误: {cancel_error.error_msg}")

    def on_order_stock_async_response(self, response: Any) -> None:
        """异步下单响应"""
        pass

    def on_cancel_order_stock_async_response(self, response: Any) -> None:
        """异步撤单响应"""
        pass


class MiniqmtMdApi:
    """
    miniQMT 行情接口
    """

    def __init__(self, gateway: MiniqmtGateway) -> None:
        """构造函数"""
        self.gateway: MiniqmtGateway = gateway
        self.gateway_name: str = gateway.gateway_name

        self.subscribed: set[str] = set()
        self.connected: bool = False
        self.thread: Thread | None = None
        self.active: bool = False

    def connect(self) -> None:
        """连接行情服务器"""
        try:
            from xtquant import xtdata

            # 连接行情服务器
            xtdata.connect()

            self.connected = True
            self.gateway.write_log("行情服务器连接成功")

        except ImportError:
            self.gateway.write_log("请先安装 xtquant: pip install xtquant")
        except Exception as e:
            self.gateway.write_log(f"行情服务器连接异常: {e}")

    def close(self) -> None:
        """关闭接口"""
        self.active = False
        self.connected = False

    def subscribe(self, req: SubscribeRequest) -> None:
        """订阅行情"""
        if not self.connected:
            self.gateway.write_log("行情服务器未连接，无法订阅")
            return

        try:
            from xtquant import xtdata

            # 转换代码格式
            stock_code = to_miniqmt_symbol(req.symbol, req.exchange)

            if stock_code in self.subscribed:
                return

            # 订阅行情，使用回调方式
            xtdata.subscribe_quote(
                stock_code,
                period="tick",
                count=-1,
                callback=self._on_tick_callback,
            )

            self.subscribed.add(stock_code)
            self.gateway.write_log(f"订阅行情: {stock_code}")

        except Exception as e:
            self.gateway.write_log(f"订阅行情异常: {e}")

    def _on_tick_callback(self, data: dict) -> None:
        """行情回调"""
        try:
            for stock_code, tick_data in data.items():
                if not tick_data:
                    continue

                # 获取最新的 tick
                tick_list = tick_data.get("tick", [])
                if not tick_list:
                    continue

                latest_tick = tick_list[-1] if isinstance(tick_list, list) else tick_list

                symbol, exchange = from_miniqmt_symbol(stock_code)

                tick = TickData(
                    symbol=symbol,
                    exchange=exchange,
                    datetime=datetime.now(),
                    name=stock_code,
                    last_price=latest_tick.get("lastPrice", 0),
                    volume=latest_tick.get("volume", 0),
                    turnover=latest_tick.get("amount", 0),
                    open_price=latest_tick.get("open", 0),
                    high_price=latest_tick.get("high", 0),
                    low_price=latest_tick.get("low", 0),
                    pre_close=latest_tick.get("lastClose", 0),
                    bid_price_1=latest_tick.get("bidPrice", [0, 0, 0, 0, 0])[0],
                    bid_price_2=latest_tick.get("bidPrice", [0, 0, 0, 0, 0])[1],
                    bid_price_3=latest_tick.get("bidPrice", [0, 0, 0, 0, 0])[2],
                    bid_price_4=latest_tick.get("bidPrice", [0, 0, 0, 0, 0])[3],
                    bid_price_5=latest_tick.get("bidPrice", [0, 0, 0, 0, 0])[4],
                    ask_price_1=latest_tick.get("askPrice", [0, 0, 0, 0, 0])[0],
                    ask_price_2=latest_tick.get("askPrice", [0, 0, 0, 0, 0])[1],
                    ask_price_3=latest_tick.get("askPrice", [0, 0, 0, 0, 0])[2],
                    ask_price_4=latest_tick.get("askPrice", [0, 0, 0, 0, 0])[3],
                    ask_price_5=latest_tick.get("askPrice", [0, 0, 0, 0, 0])[4],
                    bid_volume_1=latest_tick.get("bidVol", [0, 0, 0, 0, 0])[0],
                    bid_volume_2=latest_tick.get("bidVol", [0, 0, 0, 0, 0])[1],
                    bid_volume_3=latest_tick.get("bidVol", [0, 0, 0, 0, 0])[2],
                    bid_volume_4=latest_tick.get("bidVol", [0, 0, 0, 0, 0])[3],
                    bid_volume_5=latest_tick.get("bidVol", [0, 0, 0, 0, 0])[4],
                    ask_volume_1=latest_tick.get("askVol", [0, 0, 0, 0, 0])[0],
                    ask_volume_2=latest_tick.get("askVol", [0, 0, 0, 0, 0])[1],
                    ask_volume_3=latest_tick.get("askVol", [0, 0, 0, 0, 0])[2],
                    ask_volume_4=latest_tick.get("askVol", [0, 0, 0, 0, 0])[3],
                    ask_volume_5=latest_tick.get("askVol", [0, 0, 0, 0, 0])[4],
                    gateway_name=self.gateway_name,
                )
                self.gateway.on_tick(tick)

        except Exception as e:
            self.gateway.write_log(f"处理行情回调异常: {e}")
