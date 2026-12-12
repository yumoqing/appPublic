# t_42eeaa36 开发说明 — OBS-01 appPublic/rsa_key_rw.py:77 IndentationError

## 1. 结论

`appPublic/rsa_key_rw.py` 已可编译：`python3 -m py_compile appPublic/rsa_key_rw.py` rc=0，
`python3 -m compileall -q appPublic` rc=0（0 行输出）。def 数改前 16 / 改后 16，签名零变更。

分支 `feat/t_42eeaa36`（起点 `origin/main` = 4a99c45431fd5514ea84382064575a5cbe3fccb3）。
证据：`docs/evidence/t_42eeaa36/compile.txt`（改前/改后现跑原文 + 冒烟输出）。

## 2. 判定依据（为什么改这 4 处、为什么只改这 4 处）

文件本身长期处于「半写状态」，缩进 tab/空格混用，语法错误不止 line 77 一处。
py_compile 一次只报第一处，所以按「改到 rc=0」逐层推进，顺序与判定如下：

| # | 位置 | 原文 | 为何必须改 | 改法 |
|---|---|---|---|---|
| 1 | L74-77 `_sign` | docstring 1 tab；首句 `\t signature` = TAB+SPACE | 首句比 docstring 深 1 列 ⇒ `IndentationError: unexpected indent`（即卡面 OBS-01 的 line 77）；且 L82 `return signature` 为 4 空格，若不统一整块仍会「unindent does not match」 | 整块统一 4 空格（与文件 L8-71 其他顶层函数一致），不引入 tab |
| 2 | L85 `_verify` | `\ttry:`（列 8） | body(L86-92) 与 except(L93) 是 4/8 空格，`try:` 用 tab ⇒ 同块缩进不自洽 | `try:` 改 4 空格 |
| 3 | L117 `write_public_key` | `if self.pubkey is None:` body 仍 2 tab | if 无更深 body ⇒ IndentationError | 改 3 tab（同函数 L108-109 同构） |
| 4 | L126-127 `encode`/`decode` | 两个 `def` 相邻、均无 body | 空 body 是语法错误；**方法语义无法确定**（签名 `(self, data)` 无法判定是「公钥加密」还是「padding 方案」等） | 按卡面「最小可编译 + 明确 TODO + 不改签名」：body = TODO 注释 + `raise NotImplementedError(...)` |

范围纪律：只改「编译必需」的行；文件里另有多处 **运行时** 缺陷（下方 §3），本卡不改 ——
它们不影响编译，改它们属于语义改写，必须单独立卡并带用例，否则无法证明「语义不退化」。

## 3. 遗留缺陷（本卡未修，需单独卡；均非语法错、不影响编译）

| 位置 | 现状 | 影响 | 建议 |
|---|---|---|---|
| L93 `except InvalidSignature:` | `InvalidSignature` 从未 import（cryptography.exceptions） | 验签失败时抛 NameError 而非返回 False | 单独卡，补 import + 验签失败用例 |
| L101-102 `create_key` | `def create_key(selfi, ...)` / `aself.prikey = ...` | 方法不可调用（TypeError/NameError） | 单独卡，改回 `self` 并补用例 |
| L117 | `self.prikey.publib_key()` | 拼写错，应为 `public_key()` | 与上同卡处理 |
| L118 | `_write_public_key(..., fmt="pem")` 写死，忽略入参 `fmt` | `fmt="openssh"` 不生效 | 单独卡 |
| L111 | 调 `write_private_key(...)`（无下划线，模块内不存在） | NameError | 应为 `_write_private_key` |
| L121 | `_load_private_key(filepath, passowrd=password)` | 拼写错，TypeError | 应为 `password` |
| L135-151 `__main__` | 调 `load_private_key` / `write_private_key`（无下划线）+ 未定义的 `key` | 直接跑本文件即 NameError | 示例块重写或删除 |

## 4. 验证命令（可复跑）

```
python3 -m py_compile appPublic/rsa_key_rw.py     # rc=0
python3 -m compileall -q appPublic                # rc=0，0 行
git grep -c 'def ' -- appPublic/rsa_key_rw.py     # 16（与改前一致）
```
