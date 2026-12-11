import unittest

from backend.security_service import SecurityService


class TestSecurityService(unittest.TestCase):

    def setUp(self):
        self.service = SecurityService()

    # 1. Token generation
    def test_generate_token(self):
        token = self.service.generate_token()

        self.assertIsInstance(token, str)
        self.assertTrue(token)

    def test_generate_token_is_random(self):
        token1 = self.service.generate_token()
        token2 = self.service.generate_token()

        self.assertNotEqual(token1, token2)

    def test_generate_token_rejects_invalid_length(self):
        for length in [15, 129, 0, -1, 1.5, "32", True]:
            with self.subTest(length=length):
                with self.assertRaises(ValueError):
                    self.service.generate_token(length)

    # 2. SHA-256 hashing
    def test_hash_value(self):
        result = self.service.hash_value("UrbanHeatAI")

        self.assertEqual(len(result), 64)
        self.assertTrue(
            all(character in "0123456789abcdef" for character in result)
        )

    def test_hash_value_is_consistent(self):
        hash1 = self.service.hash_value("UrbanHeatAI")
        hash2 = self.service.hash_value("UrbanHeatAI")

        self.assertEqual(hash1, hash2)

    def test_hash_value_rejects_invalid_input(self):
        for value in ["", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.service.hash_value(value)

    # 3. Hash verification
    def test_verify_hash_success(self):
        value = "UrbanHeatAI"
        hashed_value = self.service.hash_value(value)

        self.assertTrue(
            self.service.verify_hash(value, hashed_value)
        )

    def test_verify_hash_failure(self):
        expected_hash = self.service.hash_value("correct-value")

        self.assertFalse(
            self.service.verify_hash("wrong-value", expected_hash)
        )

    def test_verify_hash_rejects_invalid_expected_hash(self):
        for expected_hash in ["", None, 123]:
            with self.subTest(expected_hash=expected_hash):
                with self.assertRaises(ValueError):
                    self.service.verify_hash("UrbanHeatAI", expected_hash)

    # 4. Text sanitization
    def test_sanitize_text_removes_extra_whitespace(self):
        result = self.service.sanitize_text(
            "  UrbanHeatAI   predicts \n heat zones  "
        )

        self.assertEqual(result, "UrbanHeatAI predicts heat zones")

    def test_sanitize_text_accepts_valid_max_length(self):
        result = self.service.sanitize_text("Hello", max_length=5)

        self.assertEqual(result, "Hello")

    def test_sanitize_text_rejects_empty_input(self):
        for value in ["", "   ", "\n\t"]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.service.sanitize_text(value)

    def test_sanitize_text_rejects_long_input(self):
        with self.assertRaises(ValueError):
            self.service.sanitize_text("A" * 6, max_length=5)

    def test_sanitize_text_rejects_invalid_max_length(self):
        for max_length in [0, 5001, -1, 1.5, "100", True]:
            with self.subTest(max_length=max_length):
                with self.assertRaises(ValueError):
                    self.service.sanitize_text("Hello", max_length)

    def test_sanitize_text_rejects_non_string_input(self):
        for value in [None, 123, ["Hello"]]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.service.sanitize_text(value)

    # 5. Security status
    def test_security_status(self):
        status = self.service.security_status()

        self.assertTrue(status["token_generation"])
        self.assertTrue(status["sha256_hashing"])
        self.assertTrue(status["constant_time_hash_comparison"])
        self.assertTrue(status["basic_text_validation"])
        self.assertFalse(status["authentication_configured"])
        self.assertIn("note", status)


if __name__ == "__main__":
    unittest.main()