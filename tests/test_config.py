from l_filer.core.config import Config


def test_roundtrip(tmp_path):
    path = tmp_path / "sub" / "config.json"
    Config(path).set("a", {"b": 1})
    assert Config(path).get("a") == {"b": 1}


def test_corrupted_file_falls_back(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{oops", encoding="utf-8")
    assert Config(path).get("a", "default") == "default"