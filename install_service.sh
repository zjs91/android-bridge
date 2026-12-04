#!/system/bin/sh
# 把桥装成 root 常驻服务：/data/adb/service.d（Magisk / KernelSU 都认）
#
# 用法（在 Termux 里）：
#   su -c "sh install_service.sh"
#
# 想换脚本地址：SRC_URL=... su -c "sh install_service.sh"
set -e

SRC_URL="${SRC_URL:-http://192.168.1.5:8766/bridge.py}"   # 改成你放 bridge.py 的地方
P=/data/data/com.termux/files/usr
H=/data/data/com.termux/files/home
TARGET="$H/bridge.py"

echo "== 1. 取脚本"
if [ -f "$SRC_URL" ]; then
  cp "$SRC_URL" "$TARGET" && echo "   用本地文件"
else
  $P/bin/curl -s -m 20 -o "$TARGET" "$SRC_URL" && echo "   已下载: $SRC_URL"
fi
grep -m1 '^VER' "$TARGET" || { echo "   下载失败，退出"; exit 1; }

echo "== 2. 写开机服务"
mkdir -p /data/adb/service.d
cat > /data/adb/service.d/dafeiyu_bridge.sh <<SVC
#!/system/bin/sh
sleep 15
P=/data/data/com.termux/files/usr
export HOME=/data/data/com.termux/files/home
export PATH=\$P/bin:\$PATH
export LD_LIBRARY_PATH=\$P/lib
pkill -f "bridge.py" 2>/dev/null
\$P/bin/python3 \$HOME/bridge.py >> \$HOME/bridge.log 2>&1 &
SVC
chmod 755 /data/adb/service.d/dafeiyu_bridge.sh
echo "   /data/adb/service.d/dafeiyu_bridge.sh"

echo "== 3. 重启服务"
pkill -f "bridge.py" 2>/dev/null
sleep 1
sh /data/adb/service.d/dafeiyu_bridge.sh

echo "== 4. 自检"
sleep 4
$P/bin/curl -s -m 5 http://127.0.0.1:8899/ping
echo ""
echo "   日志: $H/bridge.log（Termux 里 tail -f 看实时）"
