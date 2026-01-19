#!/usr/bin/env bash
# 手动安装 ta-lib（不依赖 Homebrew）

set -e

echo "=== 手动安装 ta-lib ==="

TEMP_DIR=$(mktemp -d)
cd "$TEMP_DIR"

echo "📦 下载 ta-lib 源码..."
curl -L -o ta-lib-0.4.0-src.tar.gz http://prdownloads.sourceforge.net/ta-lib/ta-lib-0.4.0-src.tar.gz

echo "📂 解压源码..."
tar -xzf ta-lib-0.4.0-src.tar.gz
cd ta-lib

echo "🔧 配置和编译..."
./configure --prefix=/usr/local
make
sudo make install

echo "🧹 清理临时文件..."
cd -
rm -rf "$TEMP_DIR"

echo ""
echo "✅ ta-lib C 库安装完成！"
echo ""
echo "现在可以安装 Python 包："
echo "  export TA_INCLUDE_PATH=/usr/local/include"
echo "  export TA_LIBRARY_PATH=/usr/local/lib"
echo "  python3 -m pip install ta-lib==0.6.4"
