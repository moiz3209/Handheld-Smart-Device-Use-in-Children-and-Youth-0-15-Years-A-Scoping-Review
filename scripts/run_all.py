"""run_all.py - Lock-safe orchestrator & two-PC GitHub synchronization."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_utils import REPO_ROOT, run_git  # noqa: E402

LOCK_FILE = REPO_ROOT / "scripts" / ".run_all.lock"
LOG_FILE = REPO_ROOT / "scripts" / "watcher.log"

PIPELINE_SCRIPTS = [
    "00_auto_route.py",
    "01_screen_audit.py",
    "02_validate_integrity.py",
    "03_build_outputs.py",
]


def _setup_logging() -> logging.Logger:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("run_all")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s [run_all] %(levelname)s: %(message)s")
        fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
        fh.setFormatter(fmt)
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        logger.addHandler(fh)
        logger.addHandler(sh)
    return logger


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _acquire_lock(logger: logging.Logger) -> bool:
    if LOCK_FILE.exists():
        try:
            content = LOCK_FILE.read_text(encoding="utf-8").strip()
            old_pid = int(content.split()[0])
            age = time.time() - LOCK_FILE.stat().st_mtime
            if _pid_is_alive(old_pid) and age < 600:
                logger.info("Another run_all instance (PID %s) is active; skipping.", old_pid)
                return False
            LOCK_FILE.unlink(missing_ok=True)
        except Exception:
            LOCK_FILE.unlink(missing_ok=True)
    LOCK_FILE.write_text(f"{os.getpid()}\n", encoding="utf-8")
    return True


def _release_lock() -> None:
    LOCK_FILE.unlink(missing_ok=True)


def main() -> int:
    logger = _setup_logging()
    if not _acquire_lock(logger):
        return 0

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        logger.info("Starting sync & pipeline cycle.")
        pull_res = run_git(["pull", "--rebase", "--autostash"])
        if pull_res.returncode != 0:
            logger.warning("git pull offline/failed (continuing locally): %s", pull_res.stderr.strip())
        else:
            logger.info("git pull succeeded: %s", pull_res.stdout.strip() or "up-to-date")

        for script_name in PIPELINE_SCRIPTS:
            script_path = REPO_ROOT / "scripts" / script_name
            res = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                creationflags=creationflags,
            )
            if res.stdout.strip():
                for line in res.stdout.strip().splitlines():
                    logger.info(line)
            if res.stderr.strip():
                for line in res.stderr.strip().splitlines():
                    logger.warning(line)
            if res.returncode != 0:
                logger.error("Pipeline halted: %s exited with code %s", script_name, res.returncode)
                return res.returncode

        status_res = run_git(["status", "--porcelain"])
        changed_lines = [ln for ln in status_res.stdout.splitlines() if ln.strip()]
        if changed_lines:
            add_res = run_git(["add", "."])
            if add_res.returncode != 0:
                logger.error("git add failed: %s", add_res.stderr.strip())
                return 1
            msg = f"Auto-sync: pipeline update ({len(changed_lines)} file(s))"
            commit_res = run_git(["commit", "-m", msg])
            if commit_res.returncode != 0:
                logger.warning("git commit notice: %s", commit_res.stderr.strip() or commit_res.stdout.strip())
            else:
                logger.info("Committed: %s", msg)
        else:
            logger.info("Working tree clean; no commit needed.")

        push_res = run_git(["push"])
        if push_res.returncode != 0:
            logger.warning("git push offline/deferred (will retry next cycle): %s", push_res.stderr.strip())
        else:
            logger.info("git push succeeded.")

        return 0
    finally:
        _release_lock()


if __name__ == "__main__":
    raise SystemExit(main())
