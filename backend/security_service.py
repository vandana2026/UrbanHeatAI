"""Basic security utilities for UrbanHeatAI."""

import hashlib
import secrets
from typing import Any


class SecurityService:
    """Provide basic security checks and secure token utilities."""

    def generate_token(self, length: int = 32) -> str:
        """Generate a cryptographically secure random token."""

        if not isinstance(length, int) or isinstance(length, bool):
            raise ValueError("Token length must be an integer.")

        if not 16 <= length <= 128:
            raise ValueError("Token length must be between 16 and 128.")

        return secrets.token_urlsafe(length)

    def hash_value(self, value: str) -> str:
        """Return a SHA-256 hash of a string."""

        if not isinstance(value, str):
            raise ValueError("Value to hash must be a string.")

        if not value:
            raise ValueError("Value to hash cannot be empty.")

        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def verify_hash(self, value: str, expected_hash: str) -> bool:
        """Verify a string against its SHA-256 hash."""

        if not isinstance(expected_hash, str) or not expected_hash:
            raise ValueError("Expected hash must be a non-empty string.")

        actual_hash = self.hash_value(value)

        return secrets.compare_digest(actual_hash, expected_hash)

    def sanitize_text(self, value: str, max_length: int = 500) -> str:
        """Normalize basic text input and enforce a length limit."""

        if not isinstance(value, str):
            raise ValueError("Input must be a string.")

        if not isinstance(max_length, int) or isinstance(max_length, bool):
            raise ValueError("Maximum length must be an integer.")

        if not 1 <= max_length <= 5000:
            raise ValueError("Maximum length must be between 1 and 5000.")

        cleaned = " ".join(value.split())

        if not cleaned:
            raise ValueError("Input cannot be empty.")

        if len(cleaned) > max_length:
            raise ValueError(
                f"Input cannot exceed {max_length} characters."
            )

        return cleaned

    def security_status(self) -> dict[str, Any]:
        """Describe the security utilities currently available."""

        return {
            "token_generation": True,
            "sha256_hashing": True,
            "constant_time_hash_comparison": True,
            "basic_text_validation": True,
            "authentication_configured": False,
            "note": (
                "These utilities do not provide complete API security "
                "or user authentication."
            ),
        }
