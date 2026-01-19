from vnpy.trader.database import get_database
from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.object import BarData
from datetime import datetime
from vnpy.trader.setting import SETTINGS
import sys

def test_mysql_connection():
    """测试 MySQL 连接"""
    # 首先设置数据库配置为 MySQL
    SETTINGS["database.name"] = "mysql"
    SETTINGS["database.host"] = "127.0.0.1"
    SETTINGS["database.port"] = 3306
    SETTINGS["database.user"] = "root"
    SETTINGS["database.password"] = "jingxuyao25"  # 请替换为你的实际密码
    SETTINGS["database.database"] = "vnpy"
    
    try:
        # 获取数据库实例
        db = get_database()
        print(f"数据库类型: {type(db)}")
        print("数据库连接成功")
        
        # 测试插入一条数据
        test_bar = BarData(
            symbol="TEST",
            exchange=Exchange.SSE,
            datetime=datetime.now(),
            interval=Interval.MINUTE,  # 添加必须的 interval 参数
            open_price=100.0,
            high_price=101.0,
            low_price=99.0,
            close_price=100.5,
            volume=1000,
            turnover=100000.0,
            open_interest=0,
            gateway_name="TEST"
        )
        
        # 尝试保存数据
        db.save_bar_data([test_bar])
        print("测试数据保存成功")
        
        # 尝试读取数据
        bars = db.load_bar_data(
            symbol="TEST",
            exchange=Exchange.SSE,
            interval=Interval.MINUTE,  # 指定时间间隔
            start=datetime(2023, 1, 1),
            end=datetime.now()
        )
        print(f"读取到 {len(bars)} 条测试数据")
        
    except Exception as e:
        print(f"数据库操作失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_mysql_connection()
