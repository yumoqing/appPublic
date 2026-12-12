# dev-note：appPublic `rsa_key_rw.py` L-01..L-07 语义缺陷修复（t_7784264d）

- 卡号：`t_7784264d`（dev）　分支：`feat/t_7784264d`　基线：`main` = `fc352a8`
- 唯一被改代码文件：`appPublic/rsa_key_rw.py`（171 行，CRLF 与 Tab 缩进原样保留，diff 仅 5 处 hunk + 示例块）
- 证据：`docs/evidence/t_7784264d/{compile.txt,selftest.txt,selftest_rsa.py,dev-note.md}`
- 缺陷正本：doit 过程仓 `docs/07-pm/reviews/QA-t_42eeaa36-r1.md` §4 表（L-01..L-07）

## 1. 逐条映射（缺陷 → 改动行 → 对应用例）

| 编号 | 原缺陷 | 改动后行号 | 改动内容 | 验收用例 |
|---|---|---|---|---|
| L-01 | `except InvalidSignature:` 未导入 → 验签失败 `NameError` | `:7` 新增 import；`:94-95` 异常分支 `return False` | `from cryptography.exceptions import InvalidSignature` | **C1**（硬门槛）：合法签名 → `True`；篡改数据 → `False`（bool）；篡改签名 → `False`（bool）；无 `NameError` |
| L-02 | `def create_key(selfi, ...)` + `aself.prikey` → `NameError` | `:102-103` | 参数改 `self`，函数体改 `self.prikey` | **C2**：`create_key(2048)` 与 `create_key(4096)` 各一次，落盘 + `_load_private_key` 回读 `key_size` 分别 2048/4096 |
| L-03 | `self.prikey.publib_key()` → `AttributeError` | `:118` | 改 `self.prikey.public_key()` | **C3**：`prikey.public_key()` 可调用（原 `publib_key` 已 0 命中） |
| L-04 | `_write_public_key(..., fmt="pem")` 写死，忽略入参 | `:119` | 传 `fmt=fmt` | **C3**：`fmt="pem"` 输出以 `-----BEGIN PUBLIC KEY-----` 开头；`fmt="openssh"` 输出以 `ssh-` 开头（两档分别断言，非只测 pem） |
| L-05 | 调 `write_private_key(...)`（模块内只有 `_write_private_key`）→ `NameError` | `:112` | 改 `_write_private_key(...)` | **C4**：`RSAer.write_private_key(fmt="pkcs1", password=pw)` 成功落盘且文件含 `ENCRYPTED` 标记 |
| L-06 | `_load_private_key(filepath, passowrd=password)` → `TypeError` | `:122` | 改 `password=password` | **C4**：`_load_private_key(path, password=pw)` 直接回读 + `RSAer.load_private_key(path, password=pw)` 类路径回读；错密码必须抛异常 |
| L-07 | `__main__` 调 `load_private_key`/`write_private_key`（无下划线）+ 未定义 `key` | `:142-171` | **按真实流程重写**（非删除）：生成 2048 密钥 → 写加密私钥/公钥 → 签名与验签（含篡改）→ 带 password 回读 → 再导出 pem/openssh 公钥；全部落 `tempfile.TemporaryDirectory`，不写仓库内文件 | **C5**：`python3 -m appPublic.rsa_key_rw` rc=0 且输出无 `Traceback/NameError`；AST 扫描「裸名调用 `load_private_key(`/`write_private_key(`…」= 0 命中 |

## 2. 原始缺陷串清零（compile.txt §6，现跑）

`selfi`/`aself`/`publib_key`/`passowrd` 全部 0 命中；`fmt="pem")` 写死 0 命中；`InvalidSignature` import 1 处；AST 裸名调用 `none`。

## 3. 结构与编译（compile.txt §1-§3，现跑）

- `python3 -m py_compile appPublic/rsa_key_rw.py` rc=0；`python3 -m compileall -q appPublic` rc=0
  （`-f` 强制重编译时仍有 5 条既有 SyntaxWarning：`argsConvert.py:82`、`ipgetter.py:134-136`、`receiveMail.py:89`，**不属本卡，未动那三个文件**）
- 卡面命令 `grep -c '^    def \|^def '`：main=6 / feat=6（**该方法体用 Tab 缩进**，该正则只匹配顶层 6 个 def）
- 缩进无关命令 `grep -cP '^\s+def |^def '`：main=16 / feat=16
- AST 签名集：`MAIN_DEF_COUNT 16`、`FEAT_DEF_COUNT 16`、`FUNC_NAME_SET_IDENTICAL= True`（16 个函数名逐一相同，无增删改名）
- `SIG_DELTA_ONLY_L02= True`：签名集唯一差异就是 L-02 的 `create_key(selfi, keylen)` → `create_key(self, keylen)`（本卡要求的改名）
- 缩进风格未改（Tab 原样），因此 diff 只有 5 处定点 hunk + `__main__` 块，无格式噪声

## 4. 遗留（不属本卡，未改）

1. **L-08**：`encode`/`decode` 仍为 `NotImplementedError` 桩（`:127`、`:132`）——**沿用桩，语义另议**（公钥加密/私钥解密与 padding 约定未定；全仓无调用方）。
2. **既有独立缺陷（本次 C4 现跑发现，未修）**：`_load_private_key`（`:12-17`）只识别
   `BEGIN OPENSSH PRIVATE KEY` / `BEGIN RSA PRIVATE KEY` / `BEGIN PRIVATE KEY` 三种头，
   **不识别 `BEGIN ENCRYPTED PRIVATE KEY`**，故「`fmt="pkcs8"` + password」写出的加密 PKCS8 私钥无法回读（抛 `ValueError: Unsupported private key format`）。
   本卡 C4 因此改用 `fmt="pkcs1"`（传统 OpenSSL 加密 PEM，头为 `BEGIN RSA PRIVATE KEY` + `Proc-Type: 4,ENCRYPTED`）证明 L-05/L-06 已修好；
   该 loader 缺口属另一条语义缺陷，建议下一张 appPublic 卡处理（改 `:14` 判断加 `BEGIN ENCRYPTED PRIVATE KEY`，属语义变更不属 L-01..L-07）。
3. `argsConvert.py:82`、`ipgetter.py:134-136`、`receiveMail.py:89` 的 5 条既有 SyntaxWarning，仍按上轮口径并入下次常规清理卡。

## 5. 自测复现方式

```bash
cd <appPublic 仓根>
python3 docs/evidence/t_7784264d/selftest_rsa.py       # 全量，末行 SELFTEST_RC=0
python3 docs/evidence/t_7784264d/selftest_rsa.py C1    # 单条（每条均可单独跑、带独立退出码）
```

脚本不依赖网络，所有落盘文件写 `tempfile` 临时目录，运行后不产生仓库内改动。
