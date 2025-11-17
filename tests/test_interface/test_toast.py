import sys
import pytest
import base64
from types import SimpleNamespace

# ---------------------------------------------------------------------------
# Fake Streamlit
# ---------------------------------------------------------------------------
fake_st = SimpleNamespace(
    session_state={},
    empty=lambda: None,
    markdown=lambda *args, **kwargs: None,
)

sys.modules["streamlit"] = fake_st

from forexalt.interface.toast import _file_to_b64

class TestFileToB64:
    """
    Unit tests for the _file_to_b64 helper function.

    Covered cases:
        - Non-existing file → empty strings.
        - MP4 file → correct MIME type + correct base64 encoding.
        - GIF file → correct MIME type.
        - Unknown extension → application/octet-stream.
    """

    def test_nonexistent_file(self, tmp_path):
        """Non-existing file should return ('', '')."""
        fp = tmp_path / "missing.mp4"

        b64, mime = _file_to_b64(str(fp))

        assert b64 == ""
        assert mime == ""

    def test_mp4_file(self, tmp_path):
        """MP4 file should return base64-encoded bytes and correct MIME type."""
        fp = tmp_path / "video.mp4"
        fp.write_bytes(b"abcdef")

        b64, mime = _file_to_b64(str(fp))

        assert mime == "video/mp4"
        assert b64 == base64.b64encode(b"abcdef").decode()

    def test_gif_file(self, tmp_path):
        """GIF file should be detected as image/gif."""
        fp = tmp_path / "image.gif"
        fp.write_bytes(b"123456")

        b64, mime = _file_to_b64(str(fp))

        assert mime == "image/gif"

    def test_unknown_extension(self, tmp_path):
        """Unknown extensions should return application/octet-stream."""
        fp = tmp_path / "file.bin"
        fp.write_bytes(b"xyz")

        b64, mime = _file_to_b64(str(fp))

        assert mime == "application/octet-stream"
        assert b64 == base64.b64encode(b"xyz").decode()
