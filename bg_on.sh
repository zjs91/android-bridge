#!/system/bin/sh
# 打完游戏：把桥开回来
P=/data/data/com.termux/files/usr
export HOME=/data/data/com.termux/files/home
export PATH=$P/bin:$PATH
export LD_LIBRARY_PATH=$P/lib
pkill -f bridge.py 2>/dev/null
nohup $P/bin/python3 $HOME/bridge.py >> $HOME/bridge.log 2>&1 &
sleep 1
echo "桥已开启"
