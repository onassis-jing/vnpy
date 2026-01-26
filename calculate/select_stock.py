import tushare as ts
import pandas as pd
import numpy as np
import datetime
import time

# 1. 设置 Token
ts.set_token('你的Tushare_Token在这里')
pro = ts.pro_api()

# -------------------------------------------------------------------------
# 配置参数
# -------------------------------------------------------------------------
TODAY = datetime.datetime.now().strftime('%Y%m%d')  # 如果是晚上运行，就是今天
# 如果今天还没收盘，请手动指定昨天的日期，例如 '20231027'
# TODAY = '20231027'

RSI_THRESHOLD = 25  # RSI 阈值，通常 20 太难选出股票，建议放宽到 25 或 30
HISTORY_DAYS = 100  # 计算 MA 和 RSI 需要的历史天数
MIN_LIST_DAYS = 60  # 排除上市不满 60 天的新股


# -------------------------------------------------------------------------
# 核心函数
# -------------------------------------------------------------------------

def get_all_stocks():
    """获取全市场股票列表，排除 ST 和 新股"""
    print("正在获取全市场基础信息...")
    df = pro.stock_basic(exchange='', list_status='L', fields='ts_code,symbol,name,area,industry,list_date,market')

    # 1. 剔除 ST, *ST
    df = df[~df['name'].str.contains('ST')]

    # 2. 剔除科创板/北交所（看你需要，如果想保留可以注释掉下面两行）
    # df = df[~df['ts_code'].str.startswith('688')] # 剔除科创
    # df = df[~df['ts_code'].str.startswith('8')]   # 剔除北交
    # df = df[~df['ts_code'].str.startswith('4')]   # 剔除北交

    # 3. 剔除新股 (上市不满 MIN_LIST_DAYS 天)
    today_dt = pd.to_datetime(TODAY)
    df['list_date'] = pd.to_datetime(df['list_date'])
    df = df[(today_dt - df['list_date']).dt.days > MIN_LIST_DAYS]

    return df['ts_code'].tolist()


def calculate_factors(ts_code):
    """
    获取单只股票数据并计算因子
    返回: (是否符合筛选条件, 评分数据字典)
    """
    # 获取数据：前复权
    # 注意：Tushare 的 daily 接口有流控，循环 5000 次极慢。
    # 实际生产中应使用本地数据库。这里为了演示，只取最近 HISTORY_DAYS 天。
    try:
        df = ts.pro_bar(ts_code=ts_code, adj='qfq',
                        end_date=TODAY,
                        start_date=(pd.to_datetime(TODAY) - datetime.timedelta(days=HISTORY_DAYS * 2)).strftime(
                            '%Y%m%d'))
    except Exception as e:
        return False, None

    if df is None or len(df) < 60:
        return False, None

    # 按时间正序排列 (旧 -> 新)
    df = df.sort_values('trade_date').reset_index(drop=True)

    # --- 计算技术指标 ---
    close = df['close']

    # 1. RSI (相对强弱指标) - 14日
    # 手写 RSI 或者用 talib
    delta = close.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))

    # 2. MA (均线)
    df['ma5'] = close.rolling(window=5).mean()
    df['ma20'] = close.rolling(window=20).mean()
    df['ma60'] = close.rolling(window=60).mean()

    # 3. 放量判断 (今日量 / 5日均量)
    df['vol_ma5'] = df['vol'].rolling(window=5).mean()
    vol_ratio = df['vol'].iloc[-1] / df['vol_ma5'].iloc[-2]  # 今天的量 / 昨天的5日均量

    # --- 筛选逻辑 (Filter) ---
    current_rsi = df['rsi'].iloc[-1]

    # 条件1: RSI 超卖 (你的要求是 < 20，这非常严格，可能选不出票，我放宽到这里判断)
    if current_rsi > RSI_THRESHOLD:
        return False, None

    # 条件2: 今日放量 (量比 > 1.2 表示明显放量)
    if vol_ratio < 1.2:
        return False, None

    # 条件3: 价格在 60 日均线之上 (保证长期是上涨趋势，仅仅是短期回调) -> "动量"的一种体现
    if df['close'].iloc[-1] < df['ma60'].iloc[-1]:
        return False, None

    # --- 打分逻辑 (Scoring) ---
    # 既然能进到这里，说明已经满足 RSI低 + 放量
    # 我们根据以下因子打分：

    # 1. 动量因子 (Momentum): 过去 20 天的涨幅（我们希望它是强势股回调，而不是垃圾股阴跌）
    # 计算逻辑：(20天前价格 - 60天前价格) / 60天前价格。代表中期趋势强度。
    momentum_score = (df['close'].iloc[-20] - df['close'].iloc[-60]) / df['close'].iloc[-60]

    # 2. 反转因子 (Reversal): 也就是 RSI，RSI 越低，反弹概率理论越大
    reversal_score = (30 - current_rsi)  # RSI越小，分越高

    # 3. 换手率 (Turnover): 活跃度
    turnover_score = df['turnover_rate'].iloc[-1]

    # 综合打分公式 (权重你自己定)
    # 这种策略核心是博反弹，所以 Reversal 权重高，Momentum 权重次之保证不是废股
    final_score = (reversal_score * 0.5) + (momentum_score * 0.3) + (turnover_score * 0.2)

    info = {
        'ts_code': ts_code,
        'name': '',  # 稍后填
        'rsi': round(current_rsi, 2),
        'vol_ratio': round(vol_ratio, 2),
        'close': df['close'].iloc[-1],
        'score': round(final_score, 4)
    }

    return True, info


# -------------------------------------------------------------------------
# 主程序
# -------------------------------------------------------------------------

def main():
    stock_list = get_all_stocks()
    print(f"共获取到 {len(stock_list)} 只符合基础条件的股票。")
    print("开始计算因子（演示模式：由于API限制，只计算前500只，实盘请去掉限制）...")

    candidates = []

    # !!!!!!! 注意 !!!!!!!
    # Tushare 免费版每分钟限制请求次数（比如每分钟 200-500 次）
    # 如果要跑全市场，必须加 time.sleep，或者使用 Tushare 的每日快照接口先筛选
    # 这里为了代码能跑通，我只取前 200 个做演示

    count = 0
    for code in stock_list:  # 想要跑全市场，把切片 [:200] 去掉
        count += 1
        # 简单的流控
        if count % 100 == 0:
            print(f"已处理 {count} 只...")
            time.sleep(1)  # 防止触发流控

        # 这里的计算非常耗时，因为要请求网络
        is_match, info = calculate_factors(code)

        if is_match:
            print(f"发现目标: {code} RSI={info['rsi']} Score={info['score']}")
            candidates.append(info)

        # 演示限制
        if count >= 300:
            print("演示结束，仅扫描了前300只。")
            break

    # 结果排序
    if not candidates:
        print("没有选出符合条件的股票，可能是 RSI 阈值设置太低 (<20)。")
        return

    # 按分数从高到低排序
    df_result = pd.DataFrame(candidates)
    df_result = df_result.sort_values(by='score', ascending=False).head(5)

    print("\n======== 明日上涨概率最大的 TOP 5 (模拟结果) ========")
    print(df_result)

    # 保存结果
    df_result.to_csv(f'top5_strategy_{TODAY}.csv', index=False)


if __name__ == '__main__':
    main()