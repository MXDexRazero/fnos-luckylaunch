#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 luckylaunch/ 目录打成 fnOS .fpk（在 NAS 上用官方 fnpack 构建）

凭据来源（优先级从高到低）：
  1) 环境变量 FNOS_HOST / FNOS_USER / FNOS_PASS
  2) 当前目录或家目录下的 .fnos_env（KEY=VALUE 每行一条）

用法：
  python build_fpk.py pack    # 构建并取回 ./luckylaunch.fpk
  python build_fpk.py install # 构建 + 安装到 NAS
  python build_fpk.py verify  # 查看运行状态
"""
import io
import os
import sys
import tarfile
import time

import paramiko


def load_env_file():
    for path in (os.path.join(os.getcwd(), ".fnos_env"),
                 os.path.expanduser("~/.fnos_env")):
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            break


load_env_file()

HOST = os.environ.get("FNOS_HOST", "")
USER = os.environ.get("FNOS_USER", "")
PASS = os.environ.get("FNOS_PASS", "")

APP = "luckylaunch"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "luckylaunch")
WORK = "/tmp/%s-build" % APP
FNPACK = "/usr/local/bin/fnpack"


def run(c, cmd, sudo=False, timeout=300):
    if sudo:
        cmd = "echo %s | sudo -S -p '' bash -lc %s" % (shq(PASS), shq(cmd))
    _in, out, err = c.exec_command(cmd, timeout=timeout)
    o = out.read().decode("utf-8", "replace")
    e = err.read().decode("utf-8", "replace")
    return o.strip(), e.strip()


def shq(s):
    return "'" + s.replace("'", "'\\''") + "'"


def make_tar(src):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for dirpath, dirnames, filenames in os.walk(src):
            dirnames.sort()
            for fn in sorted(filenames):
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, src).replace("\\", "/")
                if rel.endswith(".pyc") or "/__pycache__/" in rel:
                    continue
                ti = tf.gettarinfo(full, arcname=rel)
                ti.uid = ti.gid = 0
                ti.uname = ti.gname = "root"
                exec_bit = rel.startswith("cmd/") or rel.startswith("app/bin/")
                ti.mode = 0o755 if exec_bit else 0o644
                with open(full, "rb") as fh:
                    tf.addfile(ti, fh)
    return buf.getvalue()


def connect():
    if not (HOST and USER and PASS):
        sys.exit(
            "缺少 NAS 凭据。设置环境变量 FNOS_HOST / FNOS_USER / FNOS_PASS，"
            "或在当前目录写一个 .fnos_env：\n"
            "  FNOS_HOST=192.168.1.10\n  FNOS_USER=your_user\n  FNOS_PASS=your_password"
        )
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, 22, USER, PASS, timeout=15, allow_agent=False, look_for_keys=False)
    return c


def build(c):
    print("[1/4] 打包目录 -> tar.gz")
    data = make_tar(SRC)
    print("      %d bytes" % len(data))

    print("[2/4] 上传到 %s" % WORK)
    run(c, "rm -rf %s" % WORK, sudo=True)
    run(c, "mkdir -p %s/pack" % WORK, sudo=False)
    sftp = c.open_sftp()
    with sftp.open(WORK + "/pack.tar.gz", "wb") as f:
        f.write(data)
    sftp.close()

    print("[3/4] fnpack build")
    out, err = run(
        c,
        "cd %s && tar -xzf pack.tar.gz -C pack && chmod 755 pack/app/bin/* pack/cmd/* && "
        "%s build -d pack 2>&1 | tail -15" % (WORK, FNPACK),
        sudo=True,
    )
    print(out or err)
    out, _ = run(c, "ls -la %s/*.fpk 2>/dev/null" % WORK, sudo=True)
    print(out)

    print("[4/4] 取回 fpk")
    dst = os.path.join(os.path.dirname(SRC), APP + ".fpk")
    sftp = c.open_sftp()
    sftp.get("%s/%s.fpk" % (WORK, APP), dst)
    sftp.close()
    print("OK -> %s (%d bytes)" % (dst, os.path.getsize(dst)))
    return dst


def install(c, fpk):
    print("[1/3] 卸载旧版（如存在）")
    print(run(c, "appcenter-cli uninstall %s 2>&1 | tail -2" % APP, sudo=True)[0])
    time.sleep(3)

    print("[2/3] 上传并安装")
    remote_fpk = "/tmp/%s.fpk" % APP
    sftp = c.open_sftp()
    sftp.put(fpk, remote_fpk)
    sftp.close()
    out, err = run(
        c,
        "appcenter-cli install-fpk %s 2>&1 | tail -8" % remote_fpk,
        sudo=True,
        timeout=420,
    )
    print(out or err)
    time.sleep(6)


def verify(c):
    print("=== manifest ===")
    print(run(c, "grep -E '^(appname|version|service_port)' /var/apps/%s/manifest" % APP, sudo=True)[0])
    print("=== 进程 ===")
    print(run(c, "ps aux | grep -E '/%s/' | grep -v grep | head -3" % APP, sudo=False)[0])
    print("=== 监听 ===")
    print(run(c, "ss -tlnp 2>/dev/null | grep 18110", sudo=True)[0])
    print("=== socket ===")
    print(run(c, "ls -l /var/apps/%s/target/app.sock" % APP, sudo=True)[0])
    print("=== 配置 ===")
    print(run(c, "cat /vol2/@appdata/%s/luckylaunch.conf" % APP, sudo=True)[0])
    print("=== 日志 ===")
    print(run(c, "tail -n 12 /vol2/@appdata/%s/luckylaunch.log" % APP, sudo=True)[0])
    print("=== healthz ===")
    print(run(c, "curl -s -m 6 http://127.0.0.1:18110/healthz", sudo=False)[0])


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "pack"
    c = connect()
    try:
        if action == "pack":
            build(c)
        elif action == "install":
            fpk = build(c)
            install(c, fpk)
            verify(c)
        elif action == "verify":
            verify(c)
        else:
            sys.exit("unknown action: %s" % action)
    finally:
        c.close()


if __name__ == "__main__":
    main()
