#!/usr/bin/env python3
# 大肥鱼的安卓桥 v4 —— root 执行 + 截图 + 读界面 + 按名字点 + 等界面 + 收发文件 + 录屏 + 自升级
# 前台跑：python bridge.py    （屏幕上实时看我在做什么）
# 不想用了：Ctrl-C 或 pkill -f bridge.py
import json, os, re, subprocess, sys, threading, time, urllib.parse, urllib.request, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def _load_token():
    """口令：优先环境变量 BRIDGE_TOKEN，其次 ~/.bridge_token，都没有就自动生成。"""
    tok = os.environ.get("BRIDGE_TOKEN", "").strip()
    if tok:
        return tok
    f = os.path.join(os.path.expanduser("~"), ".bridge_token")
    if os.path.exists(f):
        t = open(f, encoding="utf-8").read().strip()
        if t:
            return t
    import secrets
    t = secrets.token_urlsafe(12)
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(t + "\n")
    try:
        os.chmod(f, 0o600)
    except Exception:
        pass
    return t


TOKEN = _load_token()
PORT = 8899
VER = 6
HOME = os.path.expanduser("~")
SELF = os.path.abspath(__file__)
SHOT = os.path.join(HOME, ".shot.png")
UI = "/data/local/tmp/ui.xml"
LOG = os.path.join(HOME, "bridge.log")

C_T, C_G, C_Y, C_R, C_D, C_0 = "\033[36m", "\033[32m", "\033[33m", "\033[31m", "\033[90m", "\033[0m"


def log(msg, plain=None):
    """打印到终端；如果输出已经被重定向进日志文件，就别再重复写一遍。"""
    line = plain if plain is not None else re.sub(r"\033\[[0-9;]*m", "", msg)
    print(msg, flush=True)
    if sys.stdout.isatty():
        try:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


def short(s, n=110):
    s = (s or "").strip().replace("\n", " ⏎ ")
    return s if len(s) <= n else s[:n] + "…"


def sh(cmd, timeout=180):
    try:
        p = subprocess.run(["su", "-c", cmd], capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as e:
        return -1, "", repr(e)


def log_lines(out, err="", limit=15):
    """把命令输出逐行打出来，让看日志的人知道结果长什么样。"""
    text = (out or err or "").strip()
    if not text:
        return
    lines = text.splitlines()
    for l in lines[:limit]:
        log("        " + C_D + "│ " + l[:160] + C_0)
    if len(lines) > limit:
        log("        " + C_D + "│ …还有 %d 行" % (len(lines) - limit) + C_0)


def dump_nodes():
    sh("uiautomator dump " + UI + " >/dev/null 2>&1")
    try:
        xml = open(UI, "r", encoding="utf-8", errors="replace").read()
    except Exception:
        return []
    out = []
    for m in re.finditer(r"<node[^>]*>", xml):
        s = m.group(0)
        def g(k):
            x = re.search(k + r'="([^"]*)"', s)
            return x.group(1) if x else ""
        b = re.search(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", g("bounds"))
        if not b:
            continue
        label = g("text") or g("content-desc")
        if not label:
            continue
        out.append({
            "label": label, "text": g("text"), "desc": g("content-desc"),
            "x1": int(b.group(1)), "y1": int(b.group(2)), "x2": int(b.group(3)), "y2": int(b.group(4)),
        })
    return out


class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _bytes(self, data, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _ok(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        return q, q.get("t", [""])[0] == TOKEN

    def _stamp(self):
        return C_D + time.strftime("%H:%M:%S") + C_0

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        p = u.path

        if p == "/ping":
            return self._json({"ok": True, "who": "android-bridge", "ver": VER, "port": PORT})
        if q.get("t", [""])[0] != TOKEN:
            log(self._stamp() + " " + C_R + "✗ 口令不对，已拒绝" + C_0)
            return self._json({"error": "bad token"}, 403)

        if p == "/shot":
            log(self._stamp() + " " + C_Y + "📸 截屏" + C_0)
            t0 = time.time()
            code, out, err = sh("screencap -p " + SHOT)
            if not os.path.exists(SHOT):
                log("      " + C_R + "截图失败 " + short(err) + C_0)
                return self._json({"code": code, "err": err}, 500)
            data = open(SHOT, "rb").read()
            log("        " + C_G + "✓ %d KB · %.2fs" % (len(data) // 1024, time.time() - t0) + C_0)
            return self._bytes(data, "image/png")

        if p == "/ui":
            log(self._stamp() + " " + C_Y + "🔍 读界面结构" + C_0)
            sh("uiautomator dump " + UI + " >/dev/null 2>&1")
            try:
                data = open(UI, "r", encoding="utf-8", errors="replace").read()
            except Exception as e:
                return self._json({"error": "dump failed", "detail": repr(e)}, 500)
            log("      " + C_G + "✓ %d 个节点" % data.count("<node") + C_0)
            return self._bytes(data.encode(), "application/xml; charset=utf-8")

        if p == "/tapText":
            qs = q.get("q", [""])[0]
            idx = int(q.get("i", ["0"])[0] or 0)
            log(self._stamp() + " " + C_T + "👆 按名字点：" + qs + C_0)
            nodes = [n for n in dump_nodes() if qs and qs in n["label"]]
            if not nodes:
                log("      " + C_R + "屏幕上没找到「%s」" % qs + C_0)
                return self._json({"ok": False, "error": "not found", "q": qs}, 404)
            if idx >= len(nodes):
                idx = len(nodes) - 1
            n = nodes[idx]
            cx, cy = (n["x1"] + n["x2"]) // 2, (n["y1"] + n["y2"]) // 2
            sh("input tap %d %d" % (cx, cy))
            log("      " + C_G + "✓ 点到「%s」 %d,%d（共 %d 个匹配）" % (n["label"], cx, cy, len(nodes)) + C_0)
            return self._json({"ok": True, "label": n["label"], "x": cx, "y": cy, "matches": len(nodes)})

        if p == "/wait":
            qs = q.get("q", [""])[0]
            ms = int(q.get("ms", ["8000"])[0] or 8000)
            log(self._stamp() + " " + C_T + "⏳ 等界面出现：" + qs + "（最多 %dms）" % ms + C_0)
            t0 = time.time()
            while (time.time() - t0) * 1000 < ms:
                hit = [n for n in dump_nodes() if qs and qs in n["label"]]
                if hit:
                    log("      " + C_G + "✓ 等到了 %.1fs「%s」" % (time.time() - t0, hit[0]["label"]) + C_0)
                    return self._json({"ok": True, "label": hit[0]["label"], "sec": round(time.time() - t0, 2)})
                time.sleep(0.4)
            log("      " + C_R + "✗ 超时，没等到" + C_0)
            return self._json({"ok": False, "error": "timeout", "q": qs})

        if p == "/rec":
            ms = int(q.get("ms", ["6000"])[0] or 6000)
            sec = max(1, min(180, ms // 1000))
            log(self._stamp() + " " + C_Y + "🎬 录屏 %d 秒" % sec + C_0)
            sh("screenrecord --time-limit %d /data/local/tmp/rec.mp4" % sec, timeout=sec + 20)
            path = "/data/local/tmp/rec.mp4"
            if not os.path.exists(path):
                return self._json({"error": "record failed"}, 500)
            data = open(path, "rb").read()
            log("      " + C_G + "✓ %.1f MB" % (len(data) / 1048576.0) + C_0)
            return self._bytes(data, "video/mp4")

        if p == "/file":
            path = q.get("p", [""])[0]
            if not path or not os.path.exists(path):
                return self._json({"error": "not found", "p": path}, 404)
            mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
            log(self._stamp() + " " + C_Y + "📂 取文件 " + path + C_0)
            return self._bytes(open(path, "rb").read(), mime)

        if p == "/install":
            path = q.get("p", [""])[0]
            log(self._stamp() + " " + C_T + "📦 安装 " + path + C_0)
            code, out, err = sh("pm install -r -d '%s'" % path)
            log("      " + (C_G if "Success" in out else C_R) + "✓ " + short(out or err) + C_0)
            return self._json({"code": code, "out": out, "err": err})

        if p == "/log":
            n = int(q.get("n", ["40"])[0] or 40)
            try:
                lines = open(LOG, "r", encoding="utf-8", errors="replace").read().splitlines()
            except Exception:
                lines = []
            return self._bytes("\n".join(lines[-n:]).encode(), "text/plain; charset=utf-8")

        if p == "/update":
            url = q.get("u", [""])[0]
            log(self._stamp() + " " + C_T + "⬆️ 自升级 " + short(url, 70) + C_0)
            try:
                new = urllib.request.urlopen(url, timeout=20).read()
                compile(new, "bridge.py", "exec")
                open(SELF, "wb").write(new)
                log("      " + C_G + "✓ 新版本已落盘，准备重启" + C_0)
                threading.Timer(0.6, lambda: os.execv(sys.executable, [sys.executable, SELF])).start()
                return self._json({"ok": True, "restarting": True, "bytes": len(new)})
            except Exception as e:
                log("      " + C_R + "✗ 升级失败 " + short(repr(e)) + C_0)
                return self._json({"ok": False, "error": repr(e)}, 500)

        cmd = q.get("c", [""])[0]
        if not cmd:
            return self._json({"error": "no cmd"}, 400)
        log(self._stamp() + " " + C_T + "▶ " + short(cmd) + C_0)
        t0 = time.time()
        code, out, err = sh(cmd)
        dt = time.time() - t0
        mark = C_G + "✓ 成功" + C_0 if code == 0 else C_R + "✗ 退出码 %d" % code + C_0
        log("        %s · %.2fs" % (mark, dt))
        log_lines(out, err)
        return self._json({"code": code, "out": out[-30000:], "err": err[-4000:]})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        n = int(self.headers.get("Content-Length", 0) or 0)
        body = self.rfile.read(n) if n else b""

        if u.path == "/put":
            if q.get("t", [""])[0] != TOKEN:
                return self._json({"error": "bad token"}, 403)
            path = q.get("p", ["/sdcard/Download/bridge_upload.bin"])[0]
            os.makedirs(os.path.dirname(path) or "/", exist_ok=True)
            open(path, "wb").write(body)
            log(self._stamp() + " " + C_Y + "📥 收文件 %s（%d KB）" % (path, len(body) // 1024) + C_0)
            return self._json({"ok": True, "path": path, "bytes": len(body)})

        try:
            d = json.loads(body.decode() or "{}")
        except Exception:
            d = {}
        if d.get("t") != TOKEN:
            return self._json({"error": "bad token"}, 403)
        cmd = d.get("c", "")
        log(self._stamp() + " " + C_T + "▶ " + short(cmd) + C_0)
        code, out, err = sh(cmd)
        return self._json({"code": code, "out": out[-30000:], "err": err[-4000:]})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    log("")
    log(C_G + "  ╭────────────────────────────────────╮" + C_0)
    log(C_G + "  │  大肥鱼的安卓桥 v4 · 已上线        │" + C_0)
    log(C_G + "  ╰────────────────────────────────────╯" + C_0)
    log(C_D + "  端口 %d · 只在家里的局域网 · 实时显示我做了什么" % PORT + C_0)
    log(C_D + "  会按名字点、等界面、传文件、装 APK、录屏，还能自己升级" + C_0)
    log("")
    try:
        ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
    except KeyboardInterrupt:
        log(C_R + "  桥已关闭" + C_0)
