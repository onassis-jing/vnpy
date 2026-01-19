#!/usr/bin/env bash
# 自动修复 macOS 上 ta-lib 安装问题

set -e

echo "=== 自动修复 ta-lib 安装问题 ==="
echo ""

# 检查操作系统
if [[ "$OSTYPE" == "darwin"* ]]; then
    echo "✓ 检测到 macOS 系统"
else
    echo "⚠️  警告: 此脚本专为 macOS 设计"
fi

# 检查 Homebrew 是否安装
if ! command -v brew &> /dev/null; then
    echo "❌ 未检测到 Homebrew"
    echo ""
    echo "请先安装 Homebrew（如果还没有安装）："
    echo "  /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
    echo ""
    echo "或者如果 Homebrew 安装在非标准路径，请确保它在 PATH 中"
    exit 1
fi

echo "✓ 检测到 Homebrew"

# 检查 ta-lib C 库是否已安装
if ! command -v ta-lib-config &> /dev/null; then
    echo "📦 正在安装 ta-lib C 库..."
    export HOMEBREW_NO_AUTO_UPDATE=true
    brew install ta-lib
else
    echo "✓ ta-lib C 库已安装"
fi

# 检查 ta-lib 安装路径
TA_LIB_PATH=$(brew --prefix ta-lib 2>/dev/null || echo "/usr/local")
if [ ! -d "$TA_LIB_PATH/include/ta-lib" ]; then
    # 尝试其他常见路径
    if [ -d "/opt/homebrew/include/ta-lib" ]; then
        TA_LIB_PATH="/opt/homebrew"
    elif [ -d "/usr/local/include/ta-lib" ]; then
        TA_LIB_PATH="/usr/local"
    else
        echo "⚠️  警告：无法找到 ta-lib 头文件，尝试使用默认路径"
        TA_LIB_PATH="/usr/local"
    fi
fi

echo "📁 ta-lib 安装路径: $TA_LIB_PATH"

# 设置编译环境变量
export TA_INCLUDE_PATH="$TA_LIB_PATH/include"
export TA_LIBRARY_PATH="$TA_LIB_PATH/lib"

echo ""
echo "🔧 设置编译环境变量："
echo "   TA_INCLUDE_PATH=$TA_INCLUDE_PATH"
echo "   TA_LIBRARY_PATH=$TA_LIBRARY_PATH"
echo ""

# 尝试安装 ta-lib Python 包
echo "📦 正在安装 ta-lib Python 包..."
pip install --no-cache-dir --upgrade pip

# 尝试多种安装方式
if ! pip install --no-cache-dir ta-lib==0.6.4; then
    echo "⚠️  标准安装失败，尝试使用环境变量..."
    env TA_INCLUDE_PATH="$TA_INCLUDE_PATH" TA_LIBRARY_PATH="$TA_LIBRARY_PATH" pip install --no-cache-dir ta-lib==0.6.4 || {
        echo ""
        echo "❌ 安装失败，尝试最后的解决方法..."
        echo "   请尝试手动运行以下命令："
        echo ""
        echo "   export TA_INCLUDE_PATH=\"$TA_INCLUDE_PATH\""
        echo "   export TA_LIBRARY_PATH=\"$TA_LIBRARY_PATH\""
        echo "   pip install --no-cache-dir ta-lib==0.6.4"
        exit 1
    }
fi

echo ""
echo "✅ ta-lib 安装成功！"
echo ""
echo "验证安装..."
python3 -c "import talib; print('✅ ta-lib 导入成功！版本:', talib.__version__)" 2>/dev/null || {
    echo "⚠️  警告：ta-lib 导入测试失败，但安装已完成"
    echo "   重启终端或重新加载环境变量后再次尝试导入"
}

echo ""
echo "🎉 修复完成！现在可以继续安装 VeighNa 了"
echo "   例如：cd /Users/xuyaojing/Downloads/工作文件下载/vnpy-4.3.0 && pip install ."
echo ""