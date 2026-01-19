#!/usr/bin/env bash
# 完整的 ta-lib 安装脚本（需要先安装 Homebrew）

set -e

echo "=== VeighNa ta-lib 安装脚本 ==="
echo ""

# 检查 Homebrew
if ! command -v brew &> /dev/null; then
    # 尝试查找 Homebrew 的非标准路径
    if [ -f "/opt/homebrew/bin/brew" ]; then
        eval "$(/opt/homebrew/bin/brew shellenv)"
    elif [ -f "/usr/local/bin/brew" ]; then
        export PATH="/usr/local/bin:$PATH"
    else
        echo "❌ 错误：未找到 Homebrew"
        echo ""
        echo "请先安装 Homebrew："
        echo "  /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
        echo ""
        echo "如果是 Apple Silicon Mac，安装后执行："
        echo "  echo 'eval \"\$(/opt/homebrew/bin/brew shellenv)\"' >> ~/.zshrc"
        echo "  eval \"\$(/opt/homebrew/bin/brew shellenv)\""
        exit 1
    fi
fi

echo "✅ 检测到 Homebrew: $(brew --version | head -1)"
echo ""

# 检查并安装 ta-lib C 库
if ! command -v ta-lib-config &> /dev/null; then
    echo "📦 正在安装 ta-lib C 库（这可能需要几分钟）..."
    export HOMEBREW_NO_AUTO_UPDATE=true
    brew install ta-lib
else
    echo "✅ ta-lib C 库已安装"
fi

# 获取 ta-lib 安装路径
TA_LIB_PREFIX=$(brew --prefix ta-lib)
TA_INCLUDE_PATH="$TA_LIB_PREFIX/include"
TA_LIBRARY_PATH="$TA_LIB_PREFIX/lib"

echo ""
echo "📁 ta-lib 安装路径: $TA_LIB_PREFIX"
echo ""

# 设置环境变量
export TA_INCLUDE_PATH="$TA_INCLUDE_PATH"
export TA_LIBRARY_PATH="$TA_LIBRARY_PATH"
export C_INCLUDE_PATH="$TA_INCLUDE_PATH:$C_INCLUDE_PATH"
export LIBRARY_PATH="$TA_LIBRARY_PATH:$LIBRARY_PATH"
export DYLD_LIBRARY_PATH="$TA_LIBRARY_PATH:$DYLD_LIBRARY_PATH"

echo "🔧 环境变量已设置："
echo "   TA_INCLUDE_PATH=$TA_INCLUDE_PATH"
echo "   TA_LIBRARY_PATH=$TA_LIBRARY_PATH"
echo ""

# 安装 ta-lib Python 包
echo "📦 正在安装 ta-lib Python 包..."
python3 -m pip install --no-cache-dir ta-lib==0.6.4

echo ""
echo "✅ ta-lib Python 包安装成功！"
echo ""

# 验证安装
echo "🔍 验证安装..."
python3 -c "import talib; print('✅ ta-lib 导入成功！版本:', talib.__version__)" || {
    echo "⚠️  警告：ta-lib 导入失败，但包已安装"
}

echo ""
echo "✅ 完成！现在可以安装 VeighNa："
echo "   cd $(pwd)"
echo "   python3 -m pip install ."
echo ""
