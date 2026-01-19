#!/usr/bin/env bash
# 修复 macOS 上 ta-lib 安装问题

set -e

echo "=== 修复 ta-lib 安装问题 ==="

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
    TA_LIB_PATH="/opt/homebrew"
    if [ ! -d "$TA_LIB_PATH/include/ta-lib" ]; then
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

# 安装 ta-lib Python 包
echo "📦 正在安装 ta-lib Python 包..."
python3 -m pip install --no-cache-dir ta-lib==0.6.4 || {
    echo ""
    echo "如果仍然失败，请尝试手动指定路径："
    echo "  export TA_INCLUDE_PATH=\"$TA_INCLUDE_PATH\""
    echo "  export TA_LIBRARY_PATH=\"$TA_LIBRARY_PATH\""
    echo "  python3 -m pip install --no-cache-dir ta-lib==0.6.4"
    exit 1
}

echo ""
echo "✅ ta-lib 安装成功！"
echo ""
echo "现在可以继续安装 vnpy："
echo "  python3 -m pip install ."
