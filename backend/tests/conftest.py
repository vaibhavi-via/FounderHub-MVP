import os

os.environ.setdefault(
    "SECRET_KEY",
    "founderhub-test-only-signing-key-never-use-in-production",
)

test_database_url = os.environ.get("TEST_DATABASE_URL")
if test_database_url:
    os.environ["DATABASE_URL"] = test_database_url
else:
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+psycopg2://test:test@localhost/founderhub_test",
    )
