#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import os
import pathlib
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE / "commons.service.in"
UNIT_DIR = (
    pathlib.Path(os.environ.get("XDG_CONFIG_HOME", pathlib.Path.home() / ".config"))
    / "systemd"
    / "user"
)
UNIT = UNIT_DIR / "commons.service"


def main() -> int:
    if importlib.util.find_spec("mistune") is None:
        print(
            "error: mistune is not installed. Run `pip install -r requirements.txt` "
            "(or `pacman -S python-mistune` on Arch) before installing the service.",
            flush=True,
        )
        return 1

    rendered = TEMPLATE.read_text().replace("@COMMONS_DIR@", str(HERE))
    UNIT_DIR.mkdir(parents=True, exist_ok=True)
    if UNIT.is_symlink() or UNIT.exists():
        UNIT.unlink()
    UNIT.write_text(rendered)
    print(f"wrote {UNIT}")

    for cmd in (
        ["systemctl", "--user", "daemon-reload"],
        ["systemctl", "--user", "enable", "--now", "commons.service"],
        ["systemctl", "--user", "--no-pager", "status", "commons.service"],
    ):
        print(f"$ {' '.join(cmd)}")
        subprocess.run(cmd, check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
