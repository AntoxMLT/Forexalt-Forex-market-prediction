import base64

from forexalt.interface.toast import _file_to_b64


class TestFileToB64:
    """
    Unit tests for the private helper function `_file_to_b64`.

    Scenarios covered:
        - Non-existing file → returns ('', '').
        - MP4 file → correct MIME type + correct Base64 encoding.
        - GIF file → correct MIME type.
        - Unknown extension → defaults to application/octet-stream.
    """

    def test_nonexistent_file(self, tmp_path, fake_streamlit):
        """Non-existent file should return empty strings."""
        fp = tmp_path / "missing.mp4"
        assert not fp.exists()

        b64_str, mime = _file_to_b64(str(fp))

        assert b64_str == ""
        assert mime == ""

    def test_mp4_file(self, tmp_path, fake_streamlit):
        """MP4 file should be encoded correctly and recognized as video/mp4."""
        content = b"abcdef"
        fp = tmp_path / "video.mp4"
        fp.write_bytes(content)

        b64_str, mime = _file_to_b64(str(fp))

        assert mime == "video/mp4"
        assert b64_str == base64.b64encode(content).decode()

    def test_gif_file(self, tmp_path, fake_streamlit):
        """GIF files should be detected as image/gif."""
        content = b"123456"
        fp = tmp_path / "image.gif"
        fp.write_bytes(content)

        b64_str, mime = _file_to_b64(str(fp))

        assert mime == "image/gif"
        assert b64_str == base64.b64encode(content).decode()

    def test_unknown_extension(self, tmp_path, fake_streamlit):
        """Unsupported extensions should default to application/octet-stream."""
        content = b"xyz"
        fp = tmp_path / "file.bin"
        fp.write_bytes(content)

        b64_str, mime = _file_to_b64(str(fp))

        assert mime == "application/octet-stream"
        assert b64_str == base64.b64encode(content).decode()
