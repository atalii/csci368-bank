from datetime import UTC, datetime, timedelta
from traceback import print_exc, print_exception
from typing import Tuple
from enum import Enum

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA44PrivateKey
from cryptography.x509.extensions import BasicConstraints, SubjectKeyIdentifier
from cryptography.x509.general_name import UnsupportedGeneralNameType
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.x509.verification import VerificationError

from sec.util import Key, Cert, bundle_cert, bundle_private

__ALL__ = ["CA"]


class CA:
    """This is an ephemeral root CA."""

    def __init__(self):
        self._root_key, self._root_cert = gen_root()
        self._store = x509.verification.Store([self._root_cert])
        self._verifier_builder = x509.verification.PolicyBuilder().store(self._store)

    def bundle_private(self):
        return bundle_private(self._root_key, self._root_cert)

    def bundle_public(self):
        return bundle_cert(self._root_cert)

    def new_cert(self, server=False) -> Tuple[Key, Cert]:
        """Generate a new client certificate signed by us."""
        return gen_leaf(self._root_key, self._root_cert, server)

    def verify_client(self, leaf: Cert) -> bool:
        """Check if a certificate came from us."""

        t = datetime.now(UTC)
        verifier = self._verifier_builder.time(t).build_client_verifier()

        try:
            verifier.verify(leaf, [self._root_cert])
            return True
        except VerificationError as e:
            return False
        except UnsupportedGeneralNameType:
            return False


def gen_root() -> tuple[Key, Cert]:
    key = MLDSA44PrivateKey.generate()

    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Oregon"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "Portland"),
            x509.NameAttribute(
                NameOID.ORGANIZATION_NAME, "Pacific Northwest Hypodata Unlimited"
            ),
        ]
    )

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(UTC))
        .not_valid_after(datetime.now(UTC) + timedelta(days=7))
        .add_extension(
            x509.KeyUsage(
                digital_signature=False,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=False,
        )
        .add_extension(BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False
        )
        .sign(key, None)
    )

    return (key, cert)


def gen_leaf(root_key: Key, root_cert: Cert, server: bool) -> tuple[Key, Cert]:
    key = MLDSA44PrivateKey.generate()

    subject = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Oregon"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "Portland"),
            x509.NameAttribute(
                NameOID.ORGANIZATION_NAME, "Pacific Northwest Hypodata Unlimited Client"
            ),
        ]
    )

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(root_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(UTC))
        .not_valid_after(datetime.now(UTC) + timedelta(days=3))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=server,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=False,
        )
        .add_extension(
            x509.ExtendedKeyUsage(
                [
                    ExtendedKeyUsageOID.SERVER_AUTH,
                    ExtendedKeyUsageOID.CLIENT_AUTH,
                ]
            ),
            critical=False,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_subject_key_identifier(
                root_cert.extensions.get_extension_for_class(
                    x509.SubjectKeyIdentifier
                ).value
            ),
            critical=False,
        )
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("banking.invalid.tali.network")]),
            critical=False,
        )
    ).sign(root_key, None)

    return (key, cert)
