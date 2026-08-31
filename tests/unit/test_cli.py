from relink.cli import REQUIRED_TABLES


def test_database_check_requires_schedules_table():
    assert "schedules" in REQUIRED_TABLES
