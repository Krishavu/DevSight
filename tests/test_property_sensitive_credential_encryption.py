"""Property test for sensitive credential encryption.

This test validates Requirement 12.9:
"THE DevSight_System SHALL store sensitive credentials encrypted in MongoDB"

Property 29: Sensitive Credential Encryption
For any sensitive credential, encrypted storage must not expose the plaintext
and decrypting the stored value must recover the original credential.
"""

from unittest.mock import MagicMock

from cryptography.fernet import Fernet
from hypothesis import given, settings, strategies as st

from ai_engine.config import SecureConfig


credential_text = st.text(
    alphabet=st.characters(
        blacklist_categories=("Cs",),
        blacklist_characters="\x00",
    ),
    min_size=1,
    max_size=200,
)


class TestSensitiveCredentialEncryption:
    """Property-based tests for encrypted credential handling."""

    @given(credential_text)
    @settings(max_examples=100, deadline=None)
    def test_property_encrypt_decrypt_round_trip(self, credential: str):
        """Property 29: Encrypted credentials decrypt back to the original value."""
        secure_config = SecureConfig(Fernet.generate_key().decode())

        encrypted = secure_config.encrypt_credential(credential)
        decrypted = secure_config.decrypt_credential(encrypted)

        assert encrypted != credential
        assert decrypted == credential

    @given(
        credential_name=st.text(
            alphabet=st.characters(
                whitelist_categories=("Lu", "Ll", "Nd"),
                whitelist_characters="_-",
            ),
            min_size=1,
            max_size=50,
        ),
        credential=credential_text,
    )
    @settings(max_examples=50, deadline=None)
    def test_property_store_credential_encrypts_before_mongodb_write(
        self,
        credential_name: str,
        credential: str,
    ):
        """Property 29: Stored MongoDB payload contains ciphertext, not plaintext."""
        secure_config = SecureConfig(Fernet.generate_key().decode())
        collection = MagicMock()
        collection.update_one.return_value.acknowledged = True

        stored = secure_config.store_credential(
            credential_name,
            credential,
            collection,
        )

        assert stored is True

        update_filter, update_document = collection.update_one.call_args.args
        update_options = collection.update_one.call_args.kwargs
        encrypted_value = update_document["$set"]["encrypted_value"]

        assert update_filter == {"credential_name": credential_name}
        assert update_document["$set"]["credential_name"] == credential_name
        assert update_options["upsert"] is True
        assert encrypted_value != credential
        assert secure_config.decrypt_credential(encrypted_value) == credential
