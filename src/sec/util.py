from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA44PrivateKey
from cryptography import x509
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
)


type Key = MLDSA44PrivateKey
type Cert = x509.Certificate


def bundle_cert(cert: Cert) -> str:
    cert_b = cert.public_bytes(Encoding.PEM)
    return cert_b.decode("utf-8")


def bundle_private(key: Key, cert: Cert) -> str:
    cert_b = cert.public_bytes(Encoding.PEM)
    key_b = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    return (key_b + cert_b).decode("utf-8")
