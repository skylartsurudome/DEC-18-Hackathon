import os
import subprocess
import sys


def test_engines_import_from_any_directory(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    code = "import jump_shared, jump_synapse, jump_ordinal, jump_atlas, jump_nostalgia; print('ok')"
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "ok"
