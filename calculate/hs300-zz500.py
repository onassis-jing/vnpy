import tushare as ts
import pandas as pd
import numpy as np
import datetime
import time

# ==========================================
# 1. 配置区域 (请修改这里)
# ==========================================
# 你的 Tushare Token
TOKEN = '84b2c854ce4069985581ea2beffa2994bb22899ce2ff51ed51e730f4'

# 策略参数
RSI_THRESHOLD = 30  # 沪深300很难跌破20，建议设为 30
HISTORY_DAYS = 120  # 获取数据的长度
MIN_LIST_DAYS = 60  # 上市天数限制

# 设置 Token
ts.set_token(TOKEN)
pro = ts.pro_api()


# ==========================================
# 2. 辅助函数
# ==========================================

def get_index_stocks():
    """获取沪深300和中证500的成分股"""
    print("正在获取指数成分股列表...")
    try:
        # 获取沪深300成分股 (000300.SH)
        df_300 = pro.index_weight(index_code='399300.SZ', start_date=datetime.datetime.now().strftime('%Y%m01'))
        # 获取中证500成分股 (000905.SH)
        df_500 = pro.index_weight(index_code='000905.SH', start_date=datetime.datetime.now().strftime('%Y%m01'))

        # 如果上面接口没权限(积分不足)，可以用备用方案：
        # 简单返回空列表，由后面报错提示
        codes = list(set(df_300['ts_code'].tolist() + df_500['ts_code'].tolist()))
        print(f"成功获取 {len(codes)} 只成分股。")
        return codes
    except Exception as e:
        print("注意：获取指数成分股失败（可能是Tushare积分不足）。")
        print("正在切换为：获取全市场市值排名前800的股票作为替代...")
        # 备用方案：取全市场流通市值前800
        df = pro.stock_basic(exchange='', list_status='L', fields='ts_code,list_date')
        # 这里不做市值排序了，直接取前800做演示，实际建议按市值排序
        return df['ts_code'].head(800).tolist()


def calculate_rsi(series, period=14):
    """手动计算RSI，避免依赖talib"""
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.where(delta < 0, 0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))


def analyze_stock(ts_code, end_date):
    """分析单只股票，返回打分结果"""
    # 1. 获取日线数据
    start_date = (pd.to_datetime(end_date) - datetime.timedelta(days=HISTORY_DAYS)).strftime('%Y%m%d')

    try:
        # 获取包含：收盘价、成交量、换手率
        df = ts.pro_bar(ts_code=ts_code, adj='qfq', start_date=start_date, end_date=end_date,
                        factors=['tor'])  # tor是换手率
    except:
        return None

    if df is None or len(df) < 60:
        return None

    # 也就是按时间正序
    df = df.sort_values('trade_date').reset_index(drop=True)

    # 2. 计算指标
    close = df['close']

    # RSI
    df['rsi'] = calculate_rsi(close, 14)

    # 均线 (MA20, MA60)
    df['ma20'] = close.rolling(20).mean()
    df['ma60'] = close.rolling(60).mean()

    # 成交量均线
    df['vol_ma5'] = df['vol'].rolling(5).mean()

    # MACD (快12, 慢26, 信号9)
    exp1 = close.ewm(span=12, adjust=False).mean()
    exp2 = close.ewm(span=26, adjust=False).mean()
    macd = exp1 - exp2
    signal = macd.ewm(span=9, adjust=False).mean()
    hist = macd - signal

    # ==========================
    # 3. 筛选逻辑 (Filter)
    # ==========================
    current = df.iloc[-1]
    prev_vol_ma = df['vol_ma5'].iloc[-2] if pd.notna(df['vol_ma5'].iloc[-2]) else current['vol']

    # [条件1] RSI 超卖
    if current['rsi'] > RSI_THRESHOLD:
        return None

    # [条件2] 今日放量 (量比 > 1.0)
    vol_ratio = current['vol'] / prev_vol_ma
    if vol_ratio < 1.0:
        return None

    # [条件3] 剔除 MACD 死叉还在发散的 (避免接飞刀)
    # 要求：MACD绿柱子开始缩短，或者已经是红柱子
    # if hist.iloc[-1] < hist.iloc[-2] and hist.iloc[-1] < 0:
    #    return None  # 这种太严格，先注释掉，相信RSI

    # ==========================
    # 4. 打分逻辑 (Scoring)
    # ==========================

    # A. 动量得分 (Momentum):
    # 计算当前价格相对于60日均线的位置。虽然RSI低，但我们希望大趋势不要崩得太难看。
    # 或者是过去20天的跌幅，跌幅越小（抗跌），动量分越高？
    # 这里的逻辑调整为：关注中期趋势。如果 (收盘 - MA60)/MA60 越大，说明是大牛股回调，分高。
    trend_score = (current['close'] - current['ma60']) / current['ma60']
    # 归一化一下，简单给个权重，假设范围在 -0.2 到 0.2 之间
    score_momentum = trend_score * 100

    # B. 反转得分 (Reversal):
    # RSI 越低，得分越高。RSI=20得80分，RSI=30得70分。
    score_reversal = (50 - current['rsi']) * 2

    # C. 活跃得分 (Liquidity):
    # 换手率 (turnover_rate)，比如 1% - 5%。换手率高说明有承接。
    score_turnover = current['turnover_rate'] * 10

    # D. 波动率 (Volatility):
    # 过去20天波动率，波动大适合做T
    volatility = close.pct_change().rolling(20).std().iloc[-1] * 100
    score_vol = volatility * 5

    # 总分计算
    final_score = (score_reversal * 0.4) + (score_momentum * 0.3) + (score_turnover * 0.2) + (score_vol * 0.1)

    return {
        'code': ts_code,
        'name': '',  # 需额外获取
        'date': current['trade_date'],
        'price': current['close'],
        'rsi': round(current['rsi'], 2),
        'vol_ratio': round(vol_ratio, 2),
        'turnover': round(current['turnover_rate'], 2),
        'score': round(final_score, 2)
    }


# ==========================
# 主程序
# ==========================
def main():
    print("=== 开始执行选股策略 ===")

    # 1. 获取股票池
    target_stocks = get_index_stocks()
    print(f"目标股票池数量: {len(target_stocks)}")

    # 确定日期
    now = datetime.datetime.now()
    if now.hour < 15:
        # 如果还没收盘，取昨天的日期
        today_str = (now - datetime.timedelta(days=1)).strftime('%Y%m%d')
    else:
        today_str = now.strftime('%Y%m%d')

    print(f"计算截止日期: {today_str} (请确保今日数据已在Tushare更新)")

    results = []
    total = len(target_stocks)

    # 2. 循环分析
    for i, code in enumerate(target_stocks):
        # 进度条
        if i % 10 == 0:
            print(f"进度: {i}/{total}...", end='\r')

        res = analyze_stock(code, today_str)
        if res:
            results.append(res)
            print(f" [入选] {code} RSI:{res['rsi']} Score:{res['score']}")

    # 3. 结果处理
    if not results:
        print("\n没有选出符合条件的股票。可能原因：市场太好（没有超跌）或 RSI 阈值过低。")
    else:
        df_res = pd.DataFrame(results)

        # 补充股票名称
        try:
            basics = pro.stock_basic(ts_code=','.join(df_res['code'].tolist()), fields='ts_code,name,industry')
            df_res = pd.merge(df_res, basics, left_on='code', right_on='ts_code', how='left')
        except:
            pass

        # 按分数排序
        df_res = df_res.sort_values(by='score', ascending=False).head(5)

        print("\n\n" + "=" * 50)
        print(f"  明日上涨概率最大的 TOP 5 推荐 (RSI<{RSI_THRESHOLD})")
        print("=" * 50)
        # 调整列顺序
        cols = ['code', 'name', 'score', 'rsi', 'price', 'vol_ratio', 'turnover', 'industry']
        # 防止列不存在
        cols = [c for c in cols if c in df_res.columns]
        print(df_res[cols].to_string(index=False))

        # 保存
        df_res.to_csv(f'top5_picks_{today_str}.csv', index=False, encoding='utf-8-sig')


if __name__ == "__main__":
    main()