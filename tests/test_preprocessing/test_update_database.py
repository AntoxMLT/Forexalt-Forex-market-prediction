import subprocess
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

import forexalt.preprocessing.update_database as upd


class TestRunStep:
    def test_run_step_calls_subprocess_correctly(self):
        """run_step() should call subprocess.run() with correct args."""
        with patch("subprocess.run") as mock_run:
            upd.run_step(["python", "-V"])
            mock_run.assert_called_once()
            args, kwargs = mock_run.call_args
            assert args[0] == ["python", "-V"]
            assert kwargs["check"] is True

    def test_run_step_raises_on_failure(self):
        """run_step() must raise if subprocess step fails."""
        with patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "cmd")):
            with pytest.raises(subprocess.CalledProcessError):
                upd.run_step(["bad", "cmd"])


class TestUpdateDatabase:
    def test_update_database_missing_final_file(self, tmp_path: Path):
        """
        update_database() should return an empty DataFrame
        if euro_fred_final.csv does not exist.
        """
        # Patch run_step so the pipeline loop doesn't actually do anything
        with patch.object(upd, "run_step") as mock_step:
            with (
                patch("forexalt.preprocessing.update_database.DATA_PROCESSED", tmp_path),
                patch("forexalt.preprocessing.update_database.DATA_RAW", tmp_path),
                patch("forexalt.preprocessing.update_database.data_processing") as mock_proc,
            ):
                result = upd.update_database()

        assert isinstance(result, pd.DataFrame)
        assert result.empty
        # data_processing should not be called if the merged file is missing
        mock_proc.assert_not_called()
        # All pipeline steps should still have been attempted
        assert mock_step.call_count == len(upd.PIPELINE_STEPS)

    def test_update_database_pipeline_failure(self, tmp_path: Path):
        """If one pipeline step fails, update_database() must raise."""
        # Force run_step to fail on the first call
        with patch.object(
            upd,
            "run_step",
            side_effect=subprocess.CalledProcessError(1, "cmd"),
        ):
            with pytest.raises(subprocess.CalledProcessError):
                upd.update_database()

    def test_update_database_success(self, tmp_path: Path):
        """
        On success:
        - all pipeline steps are executed,
        - final merged file exists and is detected,
        - data_processing() is called with expected arguments,
        - its DataFrame is returned.
        """
        # 1) Fake pipeline steps: all succeed (run_step is just a no-op)
        with patch.object(upd, "run_step") as mock_step:
            # 2) Création du fichier final attendu
            merged_file = tmp_path / "euro_fred_final.csv"
            merged_file.write_text("date,value\n2020-01-01,1.0\n", encoding="utf-8")

            # 3) DataFrame que data_processing est censé renvoyer
            mock_df = pd.DataFrame({"A": [1, 2]})

            with (
                patch("forexalt.preprocessing.update_database.DATA_PROCESSED", tmp_path),
                patch("forexalt.preprocessing.update_database.DATA_RAW", tmp_path),
                patch(
                    "forexalt.preprocessing.update_database.data_processing",
                    return_value=mock_df,
                ) as mock_proc,
            ):
                result = upd.update_database()

        # Assertions sur le résultat
        assert isinstance(result, pd.DataFrame)
        pd.testing.assert_frame_equal(result, mock_df)

        # Toutes les étapes doivent avoir été appelées
        assert mock_step.call_count == len(upd.PIPELINE_STEPS)

        # data_processing doit être appelé avec les bons arguments de base
        mock_proc.assert_called_once()
        call_args = mock_proc.call_args.kwargs
        assert call_args["data_dir"] == tmp_path
        assert call_args["processed_dir"] == tmp_path
        assert call_args["verbose"] is True


class TestCliWrapper:
    def test_cli_calls_update_database(self):
        """CLI should invoke update_database()."""
        with patch("forexalt.preprocessing.update_database.update_database") as mock_update:
            upd.cli()
            mock_update.assert_called_once()
