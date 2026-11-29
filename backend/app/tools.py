import os
import shlex
import subprocess
import zipfile
from pathlib import Path

EXCLUDED = {"node_modules", "__pycache__", ".git", ".pytest_cache", ".venv", "venv", "dist"}


def safe_resolve_path(workspace_dir: str, relative_path: str) -> Path:
    root = Path(workspace_dir).resolve()
    raw = Path(relative_path)
    if raw.is_absolute() or ".." in raw.parts:
        raise ValueError("Path must be relative and stay inside the workspace")
    target = (root / raw).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Path escapes workspace")
    return target


def write_workspace_file(workspace_dir: str, relative_path: str, content: str) -> str:
    path = safe_resolve_path(workspace_dir, relative_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return str(path)


def read_workspace_file(workspace_dir: str, relative_path: str) -> str:
    return safe_resolve_path(workspace_dir, relative_path).read_text(encoding="utf-8")


def run_verification_command(workspace_dir: str, command: str, timeout: int = 60) -> tuple[bool, str]:
    allowed = {"python", "pytest", "npm", "npx", "node"}
    try:
        args = shlex.split(command, posix=os.name != "nt")
        if not args or Path(args[0]).name.lower() not in allowed:
            args = ["python", "-m", "compileall", "."]
        result = subprocess.run(args, cwd=workspace_dir, capture_output=True, text=True, timeout=timeout, shell=False)
        logs = (result.stdout or "") + (result.stderr or "")
        return result.returncode == 0, logs[-3000:]
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        return False, (str(output) + f"\nVerification timed out after {timeout}s")[-3000:]
    except Exception as exc:
        return False, f"Verification could not run: {exc}"[-3000:]


def create_project_zip(workspace_dir: str, output_zip_path: str) -> str:
    root = Path(workspace_dir).resolve()
    output = Path(output_zip_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(root.rglob("*"), key=lambda p: p.as_posix()):
            if not path.is_file() or any(part in EXCLUDED for part in path.relative_to(root).parts):
                continue
            if path.name == ".env":
                continue
            arcname = path.relative_to(root).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return str(output)
