ALIASES = {
    "SUPABASE_URL": "NEXT_PUBLIC_SUPABASE_URL",
    "SUPABASE_PUBLISHABLE_KEY": "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY",
}
REQUIRED = (
    "DATABASE_URL", "LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL",
    "SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY",
)


def read_settings(read):
    result = {}
    for name in (*REQUIRED, "TEST_ACCOUNT_EMAIL"):
        value = read(name)
        if not isinstance(value, str) or not value.strip():
            value = read(ALIASES[name]) if name in ALIASES else ""
        result[name] = value.strip() if isinstance(value, str) else ""
    return result


def missing_settings(settings):
    return [name for name in REQUIRED if not settings.get(name)]
