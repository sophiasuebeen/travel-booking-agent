"""Exercise Alembic against a legacy database without Google, Redis or Docker."""
import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def test_auth_migration_preserves_legacy_plans_and_adk_tables(tmp_path, monkeypatch):
    backend = Path(__file__).resolve().parents[1]
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "alembic"))
    command.upgrade(config, "79b6077650aa")
    engine = create_engine(url)
    trip_id, plan_id = uuid.uuid4().hex, uuid.uuid4().hex
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE sessions (id TEXT PRIMARY KEY, user_id TEXT NOT NULL)"))
        conn.execute(text("INSERT INTO sessions VALUES ('legacy-session', 'web')"))
        conn.execute(text("""INSERT INTO trips
            (id, session_id, school, school_address, move_in_at, date_from, date_to, large_suitcases, created_at)
            VALUES (:id, 'legacy-session', 'NYU', 'New York', '2027-01-18', '2027-01-15', '2027-01-16', 2, '2026-12-01')
        """), {"id": trip_id})
        conn.execute(text("""INSERT INTO plans
            (id, trip_id, flight, ride, total_usd, status, created_at)
            VALUES (:id, :trip_id, '{}', '{}', 100, 'confirmed', '2026-12-01')
        """), {"id": plan_id, "trip_id": trip_id})
    command.upgrade(config, "head")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT user_id FROM plans WHERE id = :id"), {"id": plan_id}).one() == (None,)
        assert conn.execute(text("SELECT count(*) FROM users")).scalar_one() == 0
        assert conn.execute(text("SELECT count(*) FROM conversation_sessions")).scalar_one() == 0
        assert conn.execute(text("SELECT user_id FROM sessions")).scalar_one() == "web"
    assert inspect(engine).get_columns("plans")[-1]["name"] == "user_id"
    command.check(config)
    command.downgrade(config, "79b6077650aa")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM plans")).scalar_one() == 1
        assert conn.execute(text("SELECT user_id FROM sessions")).scalar_one() == "web"
    assert "users" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    command.check(config)
    engine.dispose()
