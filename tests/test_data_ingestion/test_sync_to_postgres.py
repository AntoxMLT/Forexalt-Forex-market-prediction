from unittest.mock import MagicMock, patch

import forexalt.data_ingestion.sync_to_postgres as module


def test_sync_table_from_csv_truncates_and_copies(tmp_path):
    fake_csv = tmp_path / "data_for_model.csv"
    fake_csv.write_text("col1\n1\n", encoding="utf-8")
    module.csv_path = fake_csv

    fake_cursor = MagicMock()
    fake_conn = MagicMock()
    fake_conn.cursor.return_value.__enter__.return_value = fake_cursor

    with patch(
        "forexalt.data_ingestion.sync_to_postgres.psycopg2.connect",
        return_value=fake_conn,
    ):
        module.sync_table_from_csv()

    fake_cursor.execute.assert_called_with("TRUNCATE TABLE public.forex_data;")
    assert fake_cursor.copy_expert.called
