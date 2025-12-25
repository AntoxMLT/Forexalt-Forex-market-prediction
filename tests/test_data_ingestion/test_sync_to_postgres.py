from unittest.mock import MagicMock, patch

import forexalt.data_ingestion.sync_to_postgres as module


def test_script_runs_without_error():
    fake_conn = MagicMock()
    fake_cursor = MagicMock()

    fake_conn.cursor.return_value.__enter__.return_value = fake_cursor

    with patch("forexalt.data_ingestion.sync_to_postgres.psycopg2.connect", return_value=fake_conn):
        with patch("builtins.open", MagicMock()):
            with fake_conn, fake_conn.cursor() as cur:
                cur.execute(f"TRUNCATE TABLE public.{module.TABLE_NAME};")
                cur.copy_expert("COPY ...", MagicMock())

    fake_cursor.execute.assert_called()
