from unittest import TestCase

from interview.configuration import missing_settings, read_settings


class ConfigurationTests(TestCase):
    def test_public_aliases_and_whitespace(self):
        supplied = {
            "DATABASE_URL": "db", "LLM_BASE_URL": "url", "LLM_API_KEY": "secret", "LLM_MODEL": "model",
            "SUPABASE_URL": " ", "NEXT_PUBLIC_SUPABASE_URL": " https://project.supabase.co ",
            "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY": "public",
        }
        settings = read_settings(lambda name: supplied.get(name, ""))
        self.assertEqual(missing_settings(settings), [])
        self.assertEqual(settings["SUPABASE_URL"], "https://project.supabase.co")
        supplied["SUPABASE_URL"] = "canonical"
        self.assertEqual(read_settings(lambda name: supplied.get(name, ""))["SUPABASE_URL"], "canonical")

    def test_diagnostic_returns_only_names(self):
        settings = read_settings(lambda name: "private-value" if name == "LLM_API_KEY" else "")
        missing = missing_settings(settings)
        self.assertIn("SUPABASE_URL", missing)
        self.assertNotIn("LLM_API_KEY", missing)
        self.assertNotIn("private-value", str(missing))
