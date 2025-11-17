import subprocess
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import forexalt.preprocessing.update_database as upd


# ---------------------------------------------------------
# run_step()
# ---------------------------------------------------------
def test_run_step_calls_subprocess_correctly():
    """run_step() should call subprocess.run() with correct args."""
    with patch("subprocess.run") as mock_run:
        upd.run_step(["python", "-V"])
        mock_run.assert_called_once()
        args, kwargs = mock_run.call_args
        assert args[0] == ["python", "-V"]
        assert kwargs["check"] is True


def test_run_step_raises_on_failure():
    """run_step() must raise if subprocess step fails."""
    with patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "cmd")):
        try:
            upd.run_step(["bad", "cmd"])
        except subprocess.CalledProcessError:
            assert True
        else:
            raise AssertionError("run_step() should raise CalledProcessError")


# ---------------------------------------------------------
# update_database()
# ---------------------------------------------------------
def test_update_database_success(tmp_path: Path):
    """
    Verify:
    - Pipeline steps run
    - Final merged file exists
    - build_data() is called
    - Returned DataFrame is passed through
    """
    with patch("subprocess.run") as mock_run:
        # Create mock euro_fred_final.csv
        merged_file = tmp_path / "euro_fred_final.csv"
        merged_file.write_text("date,value\n2020-01-01,1.0")

        # Mock build_data return value
        mock_df = pd.DataFrame({"A": [1, 2]})

        with (
            patch(
                "forexalt.preprocessing.update_database.DATA_PROCESSED",
                tmp_path,
            ),
            patch(
                "forexalt.preprocessing.update_database.DATA_RAW",
                tmp_path,
            ),
            patch(
                "forexalt.preprocessing.update_database.build_data",
                return_value=mock_df,
            ) as mock_build,
        ):
            result = upd.update_database()

            assert isinstance(result, pd.DataFrame)
            assert len(result) == 2
            mock_build.assert_called_once()
            assert mock_run.call_count == len(upd.PIPELINE_STEPS)


def test_update_database_missing_final_file(tmp_path: Path):
    """
    update_database() should return an empty DataFrame
    if euro_fred_final.csv does not exist.
    """
    with patch("subprocess.run"):
        with (
            patch(
                "forexalt.preprocessing.update_database.DATA_PROCESSED",
                tmp_path,
            ),
            patch(
                "forexalt.preprocessing.update_database.DATA_RAW",
                tmp_path,
            ),
        ):
            result = upd.update_database()
            assert isinstance(result, pd.DataFrame)
            assert result.empty


def test_update_database_pipeline_failure(tmp_path: Path):
    """If one pipeline step fails, update_database() must raise."""
    with patch(
        "subprocess.run",
        side_effect=subprocess.CalledProcessError(1, "cmd"),
    ):
        try:
            upd.update_database()
        except subprocess.CalledProcessError:
            assert True
        else:
            raise AssertionError("update_database() should raise if a pipeline step fails.")


# ---------------------------------------------------------
# CLI wrapper
# ---------------------------------------------------------
def test_cli_calls_update_database():
    """CLI should invoke update_database()."""
    with patch("forexalt.preprocessing.update_database.update_database") as mock_update:
        upd.cli()
        mock_update.assert_called_once()
