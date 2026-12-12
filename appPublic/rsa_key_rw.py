
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend
from cryptography.exceptions import InvalidSignature

def _load_private_key(filepath: str, password: bytes = None):
    with open(filepath, "rb") as key_file:
        key_data = key_file.read()

    if b"BEGIN OPENSSH PRIVATE KEY" in key_data:
        return serialization.load_ssh_private_key(key_data, password=password, backend=default_backend())
    elif b"BEGIN RSA PRIVATE KEY" in key_data or b"BEGIN PRIVATE KEY" in key_data:
        return serialization.load_pem_private_key(key_data, password=password, backend=default_backend())
    else:
        raise ValueError("Unsupported private key format")

def _load_public_key(filepath: str):
    with open(filepath, "rb") as key_file:
        key_data = key_file.read()

    if key_data.startswith(b"ssh-"):
        return serialization.load_ssh_public_key(key_data, backend=default_backend())
    elif b"BEGIN PUBLIC KEY" in key_data:
        return serialization.load_pem_public_key(key_data, backend=default_backend())
    else:
        raise ValueError("Unsupported public key format")

def _write_public_key(public_key, filepath, fmt="pem"):
    if fmt.lower() == "pem":
        encoding = serialization.Encoding.PEM
        format = serialization.PublicFormat.SubjectPublicKeyInfo
    elif fmt.lower() == "openssh":
        encoding = serialization.Encoding.OpenSSH
        format = serialization.PublicFormat.OpenSSH
    else:
        raise ValueError("Unsupported format. Use: pem or openssh")

    pem = public_key.public_bytes(
        encoding=encoding,
        format=format
    )

    with open(filepath, "wb") as f:
        f.write(pem)

def _write_private_key(key, filepath, fmt="pkcs8", password: bytes = None):
    if fmt.lower() == "pkcs8":
        encoding = serialization.Encoding.PEM
        format = serialization.PrivateFormat.PKCS8
    elif fmt.lower() == "pkcs1":
        encoding = serialization.Encoding.PEM
        format = serialization.PrivateFormat.TraditionalOpenSSL
    elif fmt.lower() == "openssh":
        encoding = serialization.Encoding.PEM
        format = serialization.PrivateFormat.OpenSSH
    else:
        raise ValueError("Unsupported format. Use: pkcs1, pkcs8, openssh")

    encryption = serialization.NoEncryption() if password is None else serialization.BestAvailableEncryption(password)

    pem = key.private_bytes(
        encoding=encoding,
        format=format,
        encryption_algorithm=encryption
    )

    with open(filepath, "wb") as f:
        f.write(pem)


def _sign(prikey, data):
    """
    use prikey to sign bytes type data
    """
    signature = prikey.sign(
        data,
        padding.PKCS1v15(),  # 或者使用 PSS
        hashes.SHA256()
    )
    return signature

def _verify(pubkey, data, signature):
    try:
        pubkey.verify(
            signature,
            data,
            padding.PKCS1v15(),  # 与签名时一致
            hashes.SHA256()
        )
        return True
    except InvalidSignature:
        return False

class RSAer:
	def __init__(self):
		self.prikey = None
		self.pubkey = None
		
	def create_key(self, keylen=2048):
		self.prikey = rsa.generate_private_key(
			public_exponent=65537,
			key_size=keylen
		)

	def write_private_key(self, filepath, fmt="pkcs8", password: bytes = None):
		if self.prikey is None:
			raise Exception('private key is None')

		_write_private_key(self.prikey, filepath, fmt=fmt, password=password)
	
	def write_public_key(self, filepath, fmt="pem"):
		if self.prikey is None:
			raise Exception('private key is None')
		if self.pubkey is None:
			self.pubkey = self.prikey.public_key()
		_write_public_key(self.pubkey, filepath, fmt=fmt)

	def load_private_key(self, filepath, password=None):
		self.prikey = _load_private_key(filepath, password=password)
	
	def load_public_key(self, filepath):
		self.pubkey = _load_public_key(filepath)
	
	def encode(self, data):
		# TODO(t_42eeaa36): 原文件此方法体完全缺失，方法语义无法确定（公钥加密或
		# padding 约定未定）；按最小可编译处理，实现待单独卡。
		raise NotImplementedError("RSAer.encode not implemented (method body absent)")

	def decode(self, data):
		# TODO(t_42eeaa36): 同上，方法体缺失，私钥解密实现待单独卡。
		raise NotImplementedError("RSAer.decode not implemented (method body absent)")
		
	def sign(self, data):
		return _sign(self.prikey, data)

	def verify(self, data, signature):
		return _verify(self.pubkey, data, signature)

if __name__ == '__main__':
	# 示例（真实流程，均走模块内真名 `_load_*` / `_write_*`，落盘仅在临时目录）：
	# 生成密钥 -> 写私钥(带 password)/公钥 -> 签名/验签 -> 回读私钥再导出公钥
	import os
	import tempfile

	with tempfile.TemporaryDirectory(prefix="rsa_key_rw_demo_") as tmpdir:
		pri_path = os.path.join(tmpdir, "private_key.pem")
		pub_path = os.path.join(tmpdir, "public_key.pub")
		passphrase = b"your_passphrase"

		rsaer = RSAer()
		rsaer.create_key(2048)
		rsaer.write_private_key(pri_path, fmt="pkcs1", password=passphrase)
		rsaer.write_public_key(pub_path, fmt="pem")

		print("私钥类型:", type(rsaer.prikey))
		print("公钥类型:", type(rsaer.pubkey))

		signature = rsaer.sign(b"hello appPublic")
		print("验签(原文):", rsaer.verify(b"hello appPublic", signature))
		print("验签(篡改):", rsaer.verify(b"hello appPublic!", signature))

		# 私钥带 password 回读，再导出公钥（pem 与 openssh 两档）
		reader = RSAer()
		reader.load_private_key(pri_path, password=passphrase)
		print("私钥回读类型:", type(reader.prikey))
		reader.write_public_key(os.path.join(tmpdir, "public_from_private.pem"), fmt="pem")
		reader.write_public_key(os.path.join(tmpdir, "id_rsa.pub"), fmt="openssh")

