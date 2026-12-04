# 大肥鱼 Android Bridge

用一台电脑（或一台 iPhone 上的本地沙箱）通过局域网**指挥一台已 root 的安卓手机**：点按、滑动、按文字找元素、等界面、截图、读界面结构、收发文件、装 APK、录屏。

手机端只有一个 Python 文件，跑起来就是一个带口令的本地 HTTP 服务；控制端用 `curl` / Node 脚本调它的接口即可。

> 在红米 K60 Pro（HyperOS 3 / Android 16，KernelSU）上实测通过。

---

## 为什么是这种架构

安卓没有 iOS 那种现成的 XCUITest 遥控通道。但安卓有更好的东西：**它本身就是一个 Linux，root 之后 `input`、`uiautomator`、`screencap`、`am`、`pm` 全都能用**。

所以思路变成：在手机上开一个小小的 HTTP 服务，把 shell 命令包成接口；控制端只要能发 HTTP 请求，就能操作这台手机。

```
┌────────────────┐       局域网 (HTTP)        ┌──────────────────────┐
│  控制端         │  ───────────────────────▶ │  安卓手机             │
│  curl / Node   │                           │  bridge.py (root)    │
│                │  ◀─────────────────────── │  ├─ su -c ...        │
└────────────────┘      JSON / PNG / MP4      │  ├─ screencap        │
                                              │  ├─ uiautomator dump │
                                              │  └─ input tap        │
                                              └──────────────────────┘
```

---

## 前置条件

- 一台已 root 的安卓手机（Magisk 或 KernelSU 均可）
- 手机上装好 [Termux](https://f-droid.org/packages/com.termux/)（建议 F-Droid 版）
- 两台设备在**同一个局域网**
- 手机端有 Python：`pkg install python curl`

---

## 安装（推荐：常驻服务）

把 `bridge.py` 放到 `/data/local/tmp/`，再交给 Magisk/KernelSU 的 `service.d` 开机自启。这样**锁屏、关掉 Termux、重启手机都不会断**。

```sh
# 1. 下载到 Termux 家目录（别放 /data/local/tmp，反作弊会扫那个目录）
/data/data/com.termux/files/usr/bin/curl -s -o ~/bridge.py <bridge.py 的地址>

# 2. 写开机服务
su -c 'mkdir -p /data/adb/service.d'
su -c 'cat > /data/adb/service.d/android_bridge.sh <<"EOF"
#!/system/bin/sh
sleep 15
P=/data/data/com.termux/files/usr
export HOME=/data/data/com.termux/files/home
export PATH=$P/bin:$PATH
export LD_LIBRARY_PATH=$P/lib
pkill -f "bridge.py" 2>/dev/null
$P/bin/python3 $HOME/bridge.py >> $HOME/bridge.log 2>&1 &
EOF'
su -c 'chmod 755 /data/adb/service.d/android_bridge.sh && sh /data/adb/service.d/android_bridge.sh'

# 3. 自检
/data/data/com.termux/files/usr/bin/curl -s http://127.0.0.1:8899/ping
```

看到 `{"ok": true, "who": "android-bridge", "ver": 6, ...}` 就成了。

**临时用法**（调试时用，关掉 Termux 就停）：

```sh
cd ~ && python bridge.py
```

### 口令

第一次运行会自动生成口令，存在手机 `~/.bridge_token`（权限 600）；也可以用环境变量 `BRIDGE_TOKEN` 覆盖。

控制端从同一个文件读，或者：

```sh
export BRIDGE_TOKEN='你的口令'
```

---

## 实时日志

桥运行在 root 服务里，屏幕上不显示；它把每一步写进 `~/bridge.log`：

```sh
tail -f ~/bridge.log
```

格式是「一条命令 + 它的结果 + 真实输出」：

```
12:13:14 ▶ getprop ro.product.model
        ✓ 成功 · 0.03s
        │ 22127RK46C
```

## 打游戏前临时关掉

《和平精英》这类腾讯 ACE 反作弊会扫本地端口和 `/data/local/tmp`，桥开着容易被判异常。仓库里带了两个开关：

```sh
su -c ~/bg_off.sh    # 开游戏前
su -c ~/bg_on.sh     # 玩完
```

## 接口

所有接口都要带 `t=<口令>`。地址默认 `http://手机IP:8899`。

| 接口 | 说明 |
|---|---|
| `GET /ping` | 存活检查，返回版本号 |
| `GET /?c=<命令>` | 用 root 跑任意 shell，返回 `{code, out, err}` |
| `GET /shot` | 截屏，返回 PNG |
| `GET /ui` | `uiautomator dump`，返回界面 XML |
| `GET /tapText?q=文字&i=0` | **按文字找元素并点击**，返回点到的坐标 |
| `GET /wait?q=文字&ms=8000` | **等某个文字出现在界面上**，超时返回失败 |
| `GET /file?p=/路径` | 下载手机上的文件 |
| `POST /put?p=/路径` | 上传文件到手机 |
| `GET /install?p=/路径.apk` | `pm install -r -d` 安装 APK |
| `GET /rec?ms=6000` | 录屏，返回 MP4 |
| `GET /log?n=40` | 最近的操作日志 |
| `GET /update?u=<新版本地址>` | 下载新版本并自我重启 |

### 例子

```sh
# 按名字点「设置」
curl -s "http://192.168.1.7:8899/tapText?t=$BRIDGE_TOKEN&q=设置"

# 等「蓝牙」出现（最多 6 秒），再点它
curl -s "http://192.168.1.7:8899/wait?t=$BRIDGE_TOKEN&q=蓝牙&ms=6000"
curl -s "http://192.168.1.7:8899/tapText?t=$BRIDGE_TOKEN&q=蓝牙"

# 打开一个 App
curl -s "http://192.168.1.7:8899/?t=$BRIDGE_TOKEN&c=am start -n com.android.settings/.MainSettings"

# 截个屏存下来
curl -s "http://192.168.1.7:8899/shot?t=$BRIDGE_TOKEN" -o shot.png
```

---

## 控制端小工具

`andc.js` —— 命令行操作：

```sh
node andc.js ping                 # 存活
node andc.js exec 'wm size'       # 跑命令
node andc.js shot a.png           # 截图
node andc.js tap 720 1600         # 按坐标点
node andc.js key KEYCODE_HOME     # 按键
node andc.js find 设置            # 找元素并打印坐标
```

`andui.js` —— 列出当前屏幕上的所有文字元素和坐标：

```sh
node andui.js          # 全部
node andui.js 蓝牙     # 只看含「蓝牙」的
```

---

## 安全

- **只绑局域网**，不要暴露到公网；要远程用请走 Tailscale/WireGuard 之类的隧道
- 口令存在手机本地，别提交进仓库（`.bridge_token` 已在 `.gitignore`）
- 这等于把 root shell 的入口开在局域网里，**只在你信得过的网络里跑**
- 不用了：`su -c 'pkill -f bridge.py'`，或删掉 `/data/adb/service.d/android_bridge.sh`

---

## 踩过的坑

1. **HyperOS/MIUI 会冻结后台 App**。把桥挂在 Termux 里，锁屏一会儿就没响应了（TCP 还能连上，但一个字节都不回），因为它跟着 Termux 一起被冻结。解决办法就是本文推荐的 `service.d` 常驻服务。
2. **`uiautomator dump` 会有几百毫秒延迟**。点完立刻 dump，经常拿到旧界面。所以有了 `/wait`：等目标文字真的出现再操作。
3. **别用固定坐标点**。分辨率、DPI、主题一换就全错。按文字找元素稳得多。
4. **粘贴命令时小心全角空格**。`bridge.py　` 和 `bridge.py` 是两个文件，报错信息会直接指出来。
5. **`pkill -f bridge.py` 会连自己一起杀**。如果你是通过桥发起的请求里执行它，那个请求的 shell 命令行也含 `bridge.py`，会被一并杀掉，桥就起不来了。远程重启请分两步，或换个匹配串。
6. **升级后重启又变回旧版**。`/update` 写的是 `__file__` 所在路径；如果服务启动的是 A 路径、升级写到了 B 路径，重启后就会跑回旧版本。所以安装脚本里把路径统一成 `$HOME/bridge.py`。
7. **Python 作用域陷阱**。函数内部写了 `import urllib.request`，会让整个函数里的 `urllib` 变成局部变量，函数开头用 `urllib.parse` 就报 `UnboundLocalError`。所以导入都写在文件顶部。

---

## 许可

MIT
