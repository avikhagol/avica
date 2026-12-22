from avica.util import read_inputfile, update_config, create_config

def read(path):
    return read_inputfile(path.parent)[0]

def write(path, changes):
    update_config(changes, path, verbose=False, backup=False)

import pytest

VALUE = "PV ; ; PB ;; ON ;"

@pytest.mark.parametrize("key", ["k", "flagfile_extensions", "zz_custom_key"])
@pytest.mark.parametrize("pieces", ["PV ; ; PB ;; ON ;", "PV ; ; \\\n  PB ;; \\\n  ON ;", "PV ; ; \\  \r\n  PB ;; \\ \r\n  ON ;"])
def test_verbatim_read(tmp_path, key, pieces):
    path = tmp_path / "case.inp"
    path.write_bytes(f"{key} = {pieces}\n".encode())
    assert read(path)[key] == VALUE

@pytest.mark.parametrize("key", ["flagfile_extensions", "zz_custom_key"])
def test_verbatim_rewrite(tmp_path, key):
    path = tmp_path / "case.inp"
    original = f"n = 1\r\n{key} = PV ; ; \\  \r\n  PB ;; \\\r\n  ON ;".encode()
    path.write_bytes(original)
    write(path, {})
    assert path.read_bytes() == original
    write(path, {"n": 2})
    assert path.read_bytes() == original.replace(b"n = 1", b"n = 2")
    write(path, {key: VALUE})
    assert read(path)[key] == VALUE
    assert path.read_bytes().count(b"PB") == 1
