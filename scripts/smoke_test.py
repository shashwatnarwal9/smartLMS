"""Import every module and boot both applications.

    python scripts/smoke_test.py

Run in CI after the tests: it catches the failures unit tests miss — a module
that only breaks on import, a template that no longer renders, a Tk window
that cannot be built. Exits non-zero on the first failure.
"""

from __future__ import annotations

import importlib
import pkgutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import smartlms
from smartlms import SmartLMS
from smartlms.config import Settings
from smartlms.domain.clock import FixedClock
from smartlms.logging_setup import configure_logging
from smartlms.seed import seed

SKIP_IMPORT = {"smartlms.interfaces.desktop"}  # needs a display; covered separately


def check(label: str, condition: bool, detail: str = "") -> None:
    mark = "ok  " if condition else "FAIL"
    print(f"[{mark}] {label}{f' - {detail}' if detail else ''}")
    if not condition:
        sys.exit(1)


def import_every_module() -> None:
    failures: list[str] = []
    for module in pkgutil.walk_packages(smartlms.__path__, prefix="smartlms."):
        if any(module.name.startswith(skip) for skip in SKIP_IMPORT):
            continue
        try:
            importlib.import_module(module.name)
        except Exception as error:  # noqa: BLE001 - report every failure, then exit
            failures.append(f"{module.name}: {error}")
    check("import every module", not failures, "; ".join(failures))


def boot_the_web_app() -> None:
    from smartlms.interfaces.web import create_app

    with tempfile.TemporaryDirectory() as directory:
        settings = Settings(db_path=str(Path(directory) / "smoke.db"), secret_key="smoke-test-key")
        core = SmartLMS.from_settings(settings)
        try:
            seed(core)
            app = create_app(core, settings, TESTING=True)
            client = app.test_client()
            check("GET / redirects to login", client.get("/").status_code == 302)
            check("GET /login renders", client.get("/login").status_code == 200)
            check("GET /register renders", client.get("/register").status_code == 200)
            check("protected page redirects", client.get("/member/dashboard").status_code == 302)
            check("unknown page is a 404", client.get("/nope").status_code == 404)
        finally:
            core.close()


def boot_the_desktop_app() -> None:
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("[skip] desktop app - tkinter is not available")
        return
    try:
        from smartlms.interfaces.desktop import MainWindow
    except Exception as error:  # noqa: BLE001 - import failure is the thing we test
        check("import the desktop package", False, str(error))
        return

    core = SmartLMS.in_memory(Settings(), clock=FixedClock(datetime(2026, 1, 1)))
    passwords = seed(core)
    try:
        window = MainWindow(core)
        user = core.auth.authenticate("member1", passwords["member1"])
        core.auth.change_password("member1", passwords["member1"], "smoke-test-pass")
        window.show_home(core.auth.get_user(user.id))
        window.root.update()
        window.root.destroy()
        check("desktop window builds", True)
    except Exception as error:  # noqa: BLE001 - any failure here fails the smoke test
        check("desktop window builds", False, str(error))
    finally:
        core.close()


def main() -> int:
    configure_logging("WARNING")
    print("SmartLMS smoke test")
    print("-" * 40)
    import_every_module()
    boot_the_web_app()
    boot_the_desktop_app()
    print("-" * 40)
    print("smoke test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
