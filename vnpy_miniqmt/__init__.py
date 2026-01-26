"""
vnpy_miniqmt - miniQMT 交易接口模块

基于迅投 XtQuant 实现的 A 股交易接口，支持：
- 实时行情订阅
- 股票委托下单
- 委托撤单
- 账户查询
- 持仓查询
"""

from .miniqmt_gateway import MiniqmtGateway

__all__ = ["MiniqmtGateway"]
