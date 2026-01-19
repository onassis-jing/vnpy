from vnpy.event import EventEngine
from vnpy.trader.engine import MainEngine
from vnpy.trader.ui import MainWindow, create_qapp

# 不导入任何外部应用模块，只使用核心功能
# 我们将动态检查并仅加载可用的应用


def main():
    """主函数"""
    qapp = create_qapp()

    event_engine = EventEngine()
    main_engine = MainEngine(event_engine)


    # 首先设置数据库为 MySQL
    try:
        from vnpy.trader.setting import SETTINGS

        # MySQL 数据库设置
        main_engine.config_engine.update_setting("database.database", "mysql")
        main_engine.config_engine.update_setting("database.host", "127.0.0.1")
        main_engine.config_engine.update_setting("database.port", 3306)
        main_engine.config_engine.update_setting("database.user", "root")
        main_engine.config_engine.update_setting("database.password", "jingxuyao25")  # 填入你的密码
        main_engine.config_engine.update_setting("database.database_name", "vnpy")  # 填入你的数据库名
        
        print("MySQL 数据库配置已设置")
    except Exception as e:
        print(f"数据库配置设置出错: {e}")

    # 检查并加载可用的应用
    apps_to_load = []
    
    # 尝试加载 CTA 策略应用
    try:
        from vnpy_ctastrategy import CtaStrategyApp
        apps_to_load.append(CtaStrategyApp)
        print("CTA策略模块已加载")
    except ImportError:
        print("警告: 未找到 CTA 策略模块 (vnpy_ctastrategy)")

    # 尝试加载 CTA 回测应用
    try:
        from vnpy_ctabacktester import CtaBacktesterApp
        apps_to_load.append(CtaBacktesterApp)
        print("CTA回测模块已加载")
    except ImportError:
        print("警告: 未找到 CTA 回测模块 (vnpy_ctabacktester)")

    # 尝试加载数据管理应用
    try:
        from vnpy_datamanager import DataManagerApp
        apps_to_load.append(DataManagerApp)
        print("数据管理模块已加载")
    except ImportError:
        print("警告: 未找到数据管理模块 (vnpy_datamanager)")

    # 尝试加载仿真账户应用
    try:
        from vnpy_paperaccount import PaperAccountApp
        apps_to_load.append(PaperAccountApp)
        print("仿真账户模块已加载")
    except ImportError:
        print("警告: 未找到仿真账户模块 (vnpy_paperaccount)")

    # 添加所有可用的应用
    for app_class in apps_to_load:
        main_engine.add_app(app_class)

    main_window = MainWindow(main_engine, event_engine)
    main_window.showMaximized()

    qapp.exec()


if __name__ == "__main__":
    main()
