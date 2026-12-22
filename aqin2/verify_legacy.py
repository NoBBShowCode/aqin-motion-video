"""Run unmodified v1 tests in a disposable LF checkout, retaining local source edits."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def mirror(dest):
    paths = subprocess.check_output(["git", "ls-files", "-z", "--eol"], cwd=ROOT,
                                    encoding="utf-8").split("\0")
    for record in filter(None, paths):
        info, name = record.split("\t", 1)
        # The portable skill's explicit --repo check needs the tracked aqin2
        # engine in this mirror. Discovery below stays scoped to tests/.
        source, target = ROOT / name, dest / name
        if not source.is_file():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_bytes()
        if "i/lf" in info and "w/crlf" in info:
            data = data.replace(b"\r\n", b"\n")
        target.write_bytes(data)


def run():
    # Only the synthetic JPEG fixtures can exhaust NTFS's per-file link limit.
    link = os.link
    copies = 0

    def link_fixture(src, dst, **kwargs):
        nonlocal copies
        try:
            return link(src, dst, **kwargs)
        except OSError as exc:
            if getattr(exc, "winerror", None) != 1142 or Path(dst).suffix != ".jpg":
                raise
            with open(src, "rb") as original, open(dst, "xb") as target:
                shutil.copyfileobj(original, target)
            copies += 1

    with tempfile.TemporaryDirectory(dir=ROOT / "aqin2") as folder:
        dest = Path(folder)
        mirror(dest)
        os.environ.update(ADU_PYTHON=Path(sys.executable).as_posix(), PYTHONUTF8="1",
                          PYTHONIOENCODING="utf-8")
        if os.name == "nt":
            git = Path(shutil.which("git")).parents[1] / "bin"
            os.environ["PATH"] = str(git) + os.pathsep + os.environ["PATH"]
            os.link = link_fixture
        previous = Path.cwd()
        try:
            os.chdir(dest)
            suite = unittest.defaultTestLoader.discover(str(dest / "tests"))
            if os.name == "nt":
                # Windows searches System32 before PATH for bash.exe. Run the three
                # shell-entry test modules from Git Bash's own binary directory.
                win = unittest.TestSuite()
                shell = unittest.TestSuite()
                for module in suite:
                    case = next(iter(next(iter(module))))
                    name = case.__class__.__module__
                    if name == "test_adaptation_intake":
                        # This module explicitly asserts /episode/... POSIX paths.
                        subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "python3",
                                        "-X", "utf8", "-m", "unittest", "discover", "-s", "tests",
                                        "-p", name + ".py", "-v"], check=True, encoding="utf-8")
                    elif name in {"test_mix_recipe", "test_portrait_layout", "test_rematch_cli"}:
                        shell.addTests(module)
                    else:
                        win.addTests(module)
                os.chdir(git)
                result = unittest.TextTestRunner(verbosity=2).run(shell)
                os.chdir(dest)
                suite = win
                shell_ok = result.wasSuccessful()
            else:
                shell_ok = True
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            print(f"NTFS JPEG fixture copy fallbacks: {copies}")
            return int(not (shell_ok and result.wasSuccessful()))
        finally:
            os.link = link
            os.chdir(previous)


if __name__ == "__main__":
    sys.exit(run())
