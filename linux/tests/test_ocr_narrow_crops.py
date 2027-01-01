import pytest

np = pytest.importorskip("numpy")

from terp import ocr


@pytest.mark.parametrize("shape", [(1, 480), (640, 2)])
def test_thin_crop_has_no_large_text_pass(monkeypatch, shape):
    monkeypatch.setattr(ocr, "library", lambda: None)
    reader = ocr.Reader(lang="eng")
    try:
        assert reader.read(np.zeros(shape, dtype=np.uint8)) == []
        assert not reader.partial
    finally:
        reader.pool.shutdown()
