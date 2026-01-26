from vnpy.event import EventEngine

from vnpy.trader.engine import MainEngine
from vnpy.trader.ui import MainWindow, create_qapp

# 交易接口
from vnpy_miniqmt import MiniqmtGateway  # miniQMT A股交易接口

from vnpy_ctastrategy import CtaStrategyApp
from vnpy_ctabacktester import CtaBacktesterApp
from vnpy_datamanager import DataManagerApp
from vnpy_paperaccount import PaperAccountApp  # 添加仿真账户应用


def main():
    """主函数"""
    qapp = create_qapp()

    event_engine = EventEngine()

    main_engine = MainEngine(event_engine)

    # 添加 miniQMT 交易接口
    main_engine.add_gateway(MiniqmtGateway)
    
    # 添加应用
    main_engine.add_app(CtaStrategyApp)
    main_engine.add_app(CtaBacktesterApp)
    main_engine.add_app(DataManagerApp)
    main_engine.add_app(PaperAccountApp)  # 添加仿真账户应用

    main_window = MainWindow(main_engine, event_engine)
    main_window.showMaximized()

    qapp.exec()


if __name__ == "__main__":
    main()