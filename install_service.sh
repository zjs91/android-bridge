#!/system/bin/sh
# 把桥从 Termux 搬到 root 常驻服务：/data/adb/service.d（Magisk / KernelSU 都认）
P=/data/data/com.termux/files/usr
H=/data/data/com.termux/files/home

echo "== 1. 找源文件"
if $P/bin/curl -s -m 10 -o /data/local/tmp/bridge.py http://192.168.1.5:8766/bridge.py; then
  echo "   已下载最新版"
else
  SRC=$(ls $H/bridge.py* 2>/dev/null | head -1)
  cp "$SRC" /data/local/tmp/bridge.py && echo "   下载失败，用本地: $SRC"
fi
ls -l /data/local/tmp/bridge.py || exit 1

echo "== 2. 写开机服务"
mkdir -p /data/adb/service.d
cat > /data/adb/service.d/dafeiyu_bridge.sh <<'SVC'
#!/system/bin/sh
sleep 15
P=/data/data/com.termux/files/usr
export HOME=/data/data/com.termux/files/home
export PATH=$P/bin:$PATH
export LD_LIBRARY_PATH=$P/lib
pkill -f "bridge.py" 2>/dev/null
$P/bin/python3 /data/local/tmp/bridge.py >> $HOME/bridge.log 2>&1 &
SVC
chmod 755 /data/adb/service.d/dafeiyu_bridge.sh
echo "   /data/adb/service.d/dafeiyu_bridge.sh"

echo "== 3. 杀掉旧的冻结进程"
pkill -f "bridge.py" 2>/dev/null
sleep 1

echo "== 4. 起新的"
sh /data/adb/service.d/dafeiyu_bridge.sh
sleep 4

echo "== 5. 自检"
$P/bin/curl -s -m 5 http://127.0.0.1:8899/ping
echo ""
ls -l $H/bridge.log 2>/dev/null
