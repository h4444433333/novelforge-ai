import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.download_reference_novel import download_sample_novel


def test_download_sample_novel_writes_public_example(monkeypatch, tmp_path):
    target_dir = tmp_path / "reference_samples"
    monkeypatch.setenv("REFERENCE_SAMPLE_DIR", str(target_dir))

    download_sample_novel()

    sample_file = target_dir / "public_reference_sample.txt"
    assert sample_file.exists()
    content = sample_file.read_text(encoding="utf-8")
    assert "公开示例小说片段" in content
