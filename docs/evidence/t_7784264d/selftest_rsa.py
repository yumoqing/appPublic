#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""t_7784264d 自测：appPublic/rsa_key_rw.py L-01..L-07 逐条用例。

用法（在 appPublic 仓根目录执行）：
    python3 docs/evidence/t_7784264d/selftest_rsa.py          # 跑全部 C1..C5
    python3 docs/evidence/t_7784264d/selftest_rsa.py C1       # 只跑某条

约束：不依赖网络；所有落盘文件写 tempfile 临时目录，绝不写仓库内文件。
末行固定输出 SELFTEST_RC=0/1，并以该值作进程退出码。
"""
import ast
import io
import os
import subprocess
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

SRC = os.path.join(REPO_ROOT, "appPublic", "rsa_key_rw.py")

from appPublic.rsa_key_rw import (  # noqa: E402
    RSAer,
    _load_private_key,
    _write_private_key,
)

RESULTS = []


def record(case, ok, detail):
    RESULTS.append((case, ok, detail))
    print("%s: %s | %s" % (case, "PASS" if ok else "FAIL", detail))


# ---------------------------------------------------------------- C1 (L-01)
def case_c1():
    """合法签名验签 True；篡改数据/签名验签 False（bool），全程不得 NameError。"""
    with tempfile.TemporaryDirectory(prefix="rsa_c1_") as tmp:
        pri = os.path.join(tmp, "pri.pem")
        pub = os.path.join(tmp, "pub.pem")
        r = RSAer()
        r.create_key(2048)
        r.write_private_key(pri, fmt="pkcs8")
        r.write_public_key(pub, fmt="pem")
        r.load_public_key(pub)

        data = b"t_7784264d payload"
        sig = r.sign(data)
        ok_valid = r.verify(data, sig)
        tampered_data = r.verify(data + b"x", sig)
        bad_sig = r.sign(data)[:-1] + bytes([sig[-1] ^ 0xFF])
        tampered_sig = r.verify(data, bad_sig)

        checks = [
            ("valid==True", ok_valid is True, ok_valid),
            ("tampered_data is bool False", tampered_data is False, repr(tampered_data)),
            ("tampered_sig is bool False", tampered_sig is False, repr(tampered_sig)),
            ("type(tampered_data) is bool", isinstance(tampered_data, bool), type(tampered_data).__name__),
        ]
        ok = all(c[1] for c in checks)
        return ok, "; ".join("%s=%s" % (c[0], c[2]) for c in checks)


# ---------------------------------------------------------------- C2 (L-02)
def case_c2():
    """create_key 生成 2048 与 4096 位密钥各一次，落盘并可被 _load_private_key 回读。"""
    out = []
    ok = True
    with tempfile.TemporaryDirectory(prefix="rsa_c2_") as tmp:
        for bits in (2048, 4096):
            path = os.path.join(tmp, "key_%d.pem" % bits)
            r = RSAer()
            r.create_key(bits)
            r.write_private_key(path, fmt="pkcs8")
            size = os.path.getsize(path)
            back = _load_private_key(path)
            got_bits = back.key_size
            item_ok = size > 0 and got_bits == bits
            ok = ok and item_ok
            out.append("create_key(%d): file_bytes=%d readback_key_size=%d %s"
                       % (bits, size, got_bits, "OK" if item_ok else "MISMATCH"))
    return ok, " | ".join(out)


# ------------------------------------------------------------ C3 (L-03/L-04)
def case_c3():
    """public_key() 可调用；fmt=pem 输出含 PEM 头，fmt=openssh 输出以 ssh- 开头（两档分别断言）。"""
    with tempfile.TemporaryDirectory(prefix="rsa_c3_") as tmp:
        r = RSAer()
        r.create_key(2048)
        pub = r.prikey.public_key()          # L-03: 必须可调用（原为 publib_key()）
        callable_ok = pub is not None and pub.key_size == 2048

        pem_path = os.path.join(tmp, "pub.pem")
        ssh_path = os.path.join(tmp, "id_rsa.pub")
        r.write_public_key(pem_path, fmt="pem")
        r.write_public_key(ssh_path, fmt="openssh")   # L-04: 必须真正用入参 fmt
        with io.open(pem_path, "rb") as f:
            pem_bytes = f.read()
        with io.open(ssh_path, "rb") as f:
            ssh_bytes = f.read()

        pem_ok = pem_bytes.lstrip().startswith(b"-----BEGIN PUBLIC KEY-----")
        ssh_ok = ssh_bytes.startswith(b"ssh-")
        ok = callable_ok and pem_ok and ssh_ok
        return ok, ("public_key()=%s; pem_head=%r pem_ok=%s; openssh_head=%r ssh_ok=%s"
                    % (callable_ok, pem_bytes[:26], pem_ok, ssh_bytes[:8], ssh_ok))


# ------------------------------------------------------------ C4 (L-05/L-06)
def case_c4():
    """私钥带 password 写出（走 _write_private_key）+ _load_private_key(..., password=) 回读成功。

    格式取 fmt="pkcs1"：`_load_private_key` 只识别 `BEGIN RSA PRIVATE KEY` / `BEGIN PRIVATE KEY`
    两种 PEM 头，加密 PKCS8（`BEGIN ENCRYPTED PRIVATE KEY`）是既有独立缺陷（见 dev-note 遗留），
    不在本卡 L-01..L-07 范围。加密后的 PKCS1 PEM 带 `Proc-Type: 4,ENCRYPTED`，可正常回读。
    """
    with tempfile.TemporaryDirectory(prefix="rsa_c4_") as tmp:
        path = os.path.join(tmp, "pri_enc.pem")
        pw = b"correct horse battery staple"
        r = RSAer()
        r.create_key(2048)
        r.write_private_key(path, fmt="pkcs1", password=pw)   # L-05: 原 NameError
        with io.open(path, "rb") as f:
            body = f.read()
        encrypted_marker = b"ENCRYPTED" in body

        direct = _load_private_key(path, password=pw)          # L-06: 原 TypeError
        direct_ok = direct.key_size == 2048
        via_class = RSAer()
        via_class.load_private_key(path, password=pw)
        class_ok = via_class.prikey is not None and via_class.prikey.key_size == 2048

        # 负向：密码错必须抛异常，不得静默通过
        wrong_pw_raised = False
        try:
            _load_private_key(path, password=b"wrong")
        except Exception:
            wrong_pw_raised = True

        ok = encrypted_marker and direct_ok and class_ok and wrong_pw_raised
        return ok, ("encrypted_marker=%s direct_readback=%s class_readback=%s wrong_pw_raised=%s"
                    % (encrypted_marker, direct_ok, class_ok, wrong_pw_raised))


# ---------------------------------------------------------------- C5 (L-07)
def case_c5():
    """示例块可跑（python3 -m appPublic.rsa_key_rw rc=0）且源码内无裸名 load_private_key(...)/write_private_key(...) 调用。"""
    proc = subprocess.run(
        [sys.executable, "-m", "appPublic.rsa_key_rw"],
        cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180,
    )
    out = proc.stdout.decode("utf-8", "replace")
    rc_ok = proc.returncode == 0
    no_nameerror = "NameError" not in out and "Traceback" not in out

    with io.open(SRC, "r", encoding="utf-8") as f:
        src = f.read()
    tree = ast.parse(src)
    bare = {"load_private_key", "write_private_key", "load_public_key",
            "write_public_key", "create_key"}
    bare_calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in bare:
            bare_calls.append("%s@line%s" % (node.func.id, node.lineno))
    bare_ok = not bare_calls

    ok = rc_ok and no_nameerror and bare_ok
    first_lines = " / ".join(l for l in out.strip().splitlines()[:4])
    return ok, ("module_run_rc=%d no_nameerror=%s bare_calls=%s sample_output=%r"
                % (proc.returncode, no_nameerror, bare_calls or "none", first_lines))


CASES = {"C1": case_c1, "C2": case_c2, "C3": case_c3, "C4": case_c4, "C5": case_c5}


def main(argv):
    wanted = [a.upper() for a in argv[1:]] or list(CASES)
    for name in wanted:
        fn = CASES.get(name)
        if fn is None:
            print("unknown case %r" % name)
            print("SELFTEST_RC=1")
            return 1
        try:
            ok, detail = fn()
        except Exception:
            ok, detail = False, traceback.format_exc().strip().splitlines()[-1]
        record(name, ok, detail)

    all_ok = all(r[1] for r in RESULTS)
    print("SELFTEST_SUMMARY " + " ".join("%s=%s" % (c, "PASS" if o else "FAIL") for c, o, _ in RESULTS))
    print("SELFTEST_RC=%d" % (0 if all_ok else 1))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))