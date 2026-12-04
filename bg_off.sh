#!/system/bin/sh
# 打游戏前：把桥关掉（ACE 这类反作弊会扫本地端口和 /data/local/tmp）
pkill -f bridge.py
echo "桥已关闭，可以开游戏了"
