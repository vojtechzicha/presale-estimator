"""Codex exec orchestration and fallback mode."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable, Optional, Tuple

from .schemas import RunOutput


DIAGNOSTICS_FILE_NAME = "codex_diagnostics.json"

# Effort config: CLI reasoning flag + default timeout budget + user-facing duration label.
EFFORT_PROFILES = {
    "low": {
        "cli_flag": "low",
        "timeout_seconds": 420,
        "typical_duration_label": "~4-6 min",
    },
    "medium": {
        "cli_flag": "medium",
        "timeout_seconds": 720,
        "typical_duration_label": "~6-10 min",
    },
    "high": {
        "cli_flag": "high",
        "timeout_seconds": 1200,
        "typical_duration_label": "~10-18 min",
    },
    "xhigh": {
        "cli_flag": "xhigh",
        "timeout_seconds": 1800,
        "typical_duration_label": "~18-30 min",
    },
}

DEFAULT_EFFORT = "high"


class _StreamDrainer:
    """Continuously drain a subprocess pipe to avoid blocking on full buffers."""

    def __init__(self, stream, *, max_lines: int = 20):
        self._stream = stream
        self._lines: deque[str] = deque(maxlen=max_lines)
        self._partial = ""
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.total_bytes = 0

    def start(self) -> None:
        if self._stream is None:
            return
        self._thread = threading.Thread(target=self._drain, daemon=True)
        self._thread.start()

    def join(self, timeout: Optional[float] = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def last_line(self) -> str:
        with self._lock:
            return self._lines[-1] if self._lines else ""

    def tail(self, count: int = 5) -> list[str]:
        with self._lock:
            return list(self._lines)[-count:]

    def _drain(self) -> None:
        while True:
            chunk = self._stream.read(4096)
            if not chunk:
                break

            text = chunk.decode("utf-8", errors="replace")
            with self._lock:
                self.total_bytes += len(chunk)
                self._consume_text(text)

        with self._lock:
            if self._partial.strip():
                self._lines.append(self._partial.strip())
            self._partial = ""

        self._stream.close()

    def _consume_text(self, text: str) -> None:
        combined = self._partial + text
        lines = combined.split("\n")
        self._partial = lines.pop()

        for line in lines:
            stripped = line.rstrip("\r").strip()
            if stripped:
                self._lines.append(stripped)


def get_effort_profile(effort: str) -> dict:
    """Return the effort profile with any timeout override applied."""
    effort_name = effort if effort in EFFORT_PROFILES else DEFAULT_EFFORT
    profile = dict(EFFORT_PROFILES[effort_name])
    override_env = f"PRESALE_CODEX_TIMEOUT_{effort_name.upper()}_SECS"
    override_value = os.getenv(override_env)

    if override_value:
        try:
            timeout_override = int(override_value)
        except ValueError:
            timeout_override = None
        if timeout_override and timeout_override > 0:
            profile["timeout_seconds"] = timeout_override

    profile["name"] = effort_name
    return profile


def check_codex_available() -> Tuple[bool, str]:
    """Check if the Codex CLI is installed and callable."""
    if not shutil.which("codex"):
        return False, "Codex CLI not found in PATH"

    try:
        result = subprocess.run(
            ["codex", "--version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            return False, f"Codex version check failed: {result.stderr.strip()}"
    except subprocess.TimeoutExpired:
        return False, "Codex version check timed out"
    except Exception as e:
        return False, f"Error checking Codex: {e}"

    return True, f"Codex CLI detected ({result.stdout.strip()})"


def diagnostics_path_for(workspace: Path) -> Path:
    return workspace / DIAGNOSTICS_FILE_NAME


def find_manual_result_file(run_dir: Path) -> Optional[Path]:
    """Find a non-empty result.json placed manually by the user."""
    for relative_path in (Path("output") / "result.json", Path("fallback") / "result.json"):
        candidate = run_dir / relative_path
        if candidate.exists() and candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def _cleanup_invalid_result_artifact(result_file: Path) -> Optional[str]:
    """Delete empty or invalid JSON artifacts left behind by failed runs."""
    if not result_file.exists():
        return None

    try:
        result_text = result_file.read_text(encoding="utf-8")
    except Exception as exc:
        result_file.unlink(missing_ok=True)
        return f"Removed unreadable result.json artifact: {exc}"

    if not result_text.strip():
        result_file.unlink(missing_ok=True)
        return "Removed empty result.json artifact."

    try:
        json.loads(result_text)
    except json.JSONDecodeError as exc:
        result_file.unlink(missing_ok=True)
        return f"Removed invalid result.json artifact: {exc}"

    return None


def _write_diagnostics(
    workspace: Path,
    *,
    effort: str,
    cli_flag: str,
    timeout_seconds: int,
    exit_code: Optional[int],
    elapsed_seconds: float,
    prompt_file: Path,
    schema_file: Path,
    result_file: Path,
    success: bool,
    timed_out: bool,
    stderr_tail: list[str],
    stdout_tail: list[str],
) -> Path:
    diagnostics = {
        "effort": effort,
        "cli_flag": cli_flag,
        "timeout_seconds": timeout_seconds,
        "elapsed_seconds": round(elapsed_seconds, 2),
        "exit_code": exit_code,
        "success": success,
        "timed_out": timed_out,
        "prompt_bytes": prompt_file.stat().st_size if prompt_file.exists() else 0,
        "schema_bytes": schema_file.stat().st_size if schema_file.exists() else 0,
        "result_bytes": result_file.stat().st_size if result_file.exists() else 0,
        "stderr_tail": stderr_tail,
        "stdout_tail": stdout_tail,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

    diagnostics_path = diagnostics_path_for(workspace)
    diagnostics_path.write_text(
        json.dumps(diagnostics, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return diagnostics_path


def _failure_message(
    headline: str,
    *,
    stderr_tail: list[str],
    cleanup_note: Optional[str],
    diagnostics_path: Path,
) -> str:
    parts = [headline]

    if stderr_tail:
        parts.append("Last Codex output:")
        parts.extend(stderr_tail[-3:])

    if cleanup_note:
        parts.append(cleanup_note)

    parts.append(f"See `{diagnostics_path.name}` in the workspace bundle for details.")
    return "\n".join(parts)


def run_codex(
    workspace: Path,
    effort: str = DEFAULT_EFFORT,
    on_progress: Optional[Callable[[float, str], None]] = None,
) -> Tuple[bool, Optional[RunOutput], str]:
    """Run codex exec on the workspace with progress reporting.

    Args:
        workspace: Path to the workspace directory.
        effort: Effort level ("low", "medium", "high", "xhigh").
        on_progress: Callback(elapsed_seconds, status_line) called every second.

    Returns:
        (success, result, message)
    """
    prompt_file = workspace / "prompt.md"
    schema_file = workspace / "output_schema.json"
    result_file = workspace / "result.json"

    if not prompt_file.exists():
        return False, None, "prompt.md not found in workspace"
    if not schema_file.exists():
        return False, None, "output_schema.json not found in workspace"

    profile = get_effort_profile(effort)
    cli_flag = profile["cli_flag"]
    timeout_secs = profile["timeout_seconds"]
    effort_name = profile["name"]

    cmd = [
        "codex",
        "exec",
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
        "-c",
        f"model_reasoning_effort={cli_flag}",
        "-C",
        str(workspace),
        "--output-schema",
        str(schema_file),
        "-o",
        str(result_file),
        "-",
    ]

    proc: Optional[subprocess.Popen] = None
    stdout_drainer = _StreamDrainer(None)
    stderr_drainer = _StreamDrainer(None)
    start_time = time.monotonic()

    try:
        prompt_bytes = prompt_file.read_bytes()
        result_file.unlink(missing_ok=True)

        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=False,
        )

        if proc.stdin is None:
            return False, None, "Codex exec did not provide a stdin pipe"

        stdout_drainer = _StreamDrainer(proc.stdout)
        stderr_drainer = _StreamDrainer(proc.stderr)
        stdout_drainer.start()
        stderr_drainer.start()

        proc.stdin.write(prompt_bytes)
        proc.stdin.close()

        timed_out = False

        while True:
            elapsed = time.monotonic() - start_time
            retcode = proc.poll()

            if on_progress:
                on_progress(elapsed, stderr_drainer.last_line())

            if retcode is not None:
                break

            if elapsed > timeout_secs:
                timed_out = True
                proc.kill()
                proc.wait(timeout=5)
                retcode = proc.returncode
                break

            time.sleep(1)

        stdout_drainer.join(timeout=2)
        stderr_drainer.join(timeout=2)

        elapsed_final = time.monotonic() - start_time
        stderr_tail = stderr_drainer.tail()
        stdout_tail = stdout_drainer.tail()

        if timed_out:
            cleanup_note = _cleanup_invalid_result_artifact(result_file)
            diagnostics_path = _write_diagnostics(
                workspace,
                effort=effort_name,
                cli_flag=cli_flag,
                timeout_seconds=timeout_secs,
                exit_code=proc.returncode,
                elapsed_seconds=elapsed_final,
                prompt_file=prompt_file,
                schema_file=schema_file,
                result_file=result_file,
                success=False,
                timed_out=True,
                stderr_tail=stderr_tail,
                stdout_tail=stdout_tail,
            )
            return False, None, _failure_message(
                f"Codex exec timed out after {timeout_secs // 60} minutes.",
                stderr_tail=stderr_tail,
                cleanup_note=cleanup_note,
                diagnostics_path=diagnostics_path,
            )

        if proc.returncode != 0:
            cleanup_note = _cleanup_invalid_result_artifact(result_file)
            diagnostics_path = _write_diagnostics(
                workspace,
                effort=effort_name,
                cli_flag=cli_flag,
                timeout_seconds=timeout_secs,
                exit_code=proc.returncode,
                elapsed_seconds=elapsed_final,
                prompt_file=prompt_file,
                schema_file=schema_file,
                result_file=result_file,
                success=False,
                timed_out=False,
                stderr_tail=stderr_tail,
                stdout_tail=stdout_tail,
            )
            return False, None, _failure_message(
                f"Codex exec failed (exit {proc.returncode}).",
                stderr_tail=stderr_tail,
                cleanup_note=cleanup_note,
                diagnostics_path=diagnostics_path,
            )

        if not result_file.exists():
            diagnostics_path = _write_diagnostics(
                workspace,
                effort=effort_name,
                cli_flag=cli_flag,
                timeout_seconds=timeout_secs,
                exit_code=proc.returncode,
                elapsed_seconds=elapsed_final,
                prompt_file=prompt_file,
                schema_file=schema_file,
                result_file=result_file,
                success=False,
                timed_out=False,
                stderr_tail=stderr_tail,
                stdout_tail=stdout_tail,
            )
            return False, None, (
                "Codex exec completed but result.json was not created.\n"
                f"See `{diagnostics_path.name}` in the workspace bundle for details."
            )

        result_text = result_file.read_text(encoding="utf-8")
        if not result_text.strip():
            cleanup_note = _cleanup_invalid_result_artifact(result_file)
            diagnostics_path = _write_diagnostics(
                workspace,
                effort=effort_name,
                cli_flag=cli_flag,
                timeout_seconds=timeout_secs,
                exit_code=proc.returncode,
                elapsed_seconds=elapsed_final,
                prompt_file=prompt_file,
                schema_file=schema_file,
                result_file=result_file,
                success=False,
                timed_out=False,
                stderr_tail=stderr_tail,
                stdout_tail=stdout_tail,
            )
            return False, None, _failure_message(
                "Codex exec completed but wrote an empty result.json.",
                stderr_tail=stderr_tail,
                cleanup_note=cleanup_note,
                diagnostics_path=diagnostics_path,
            )

        try:
            result_data = json.loads(result_text)
        except json.JSONDecodeError as exc:
            cleanup_note = _cleanup_invalid_result_artifact(result_file)
            diagnostics_path = _write_diagnostics(
                workspace,
                effort=effort_name,
                cli_flag=cli_flag,
                timeout_seconds=timeout_secs,
                exit_code=proc.returncode,
                elapsed_seconds=elapsed_final,
                prompt_file=prompt_file,
                schema_file=schema_file,
                result_file=result_file,
                success=False,
                timed_out=False,
                stderr_tail=stderr_tail,
                stdout_tail=stdout_tail,
            )
            return False, None, _failure_message(
                f"Failed to parse result.json: {exc}",
                stderr_tail=stderr_tail,
                cleanup_note=cleanup_note,
                diagnostics_path=diagnostics_path,
            )

        try:
            run_output = RunOutput(**result_data)
        except Exception as exc:
            diagnostics_path = _write_diagnostics(
                workspace,
                effort=effort_name,
                cli_flag=cli_flag,
                timeout_seconds=timeout_secs,
                exit_code=proc.returncode,
                elapsed_seconds=elapsed_final,
                prompt_file=prompt_file,
                schema_file=schema_file,
                result_file=result_file,
                success=False,
                timed_out=False,
                stderr_tail=stderr_tail,
                stdout_tail=stdout_tail,
            )
            return False, None, (
                f"Codex exec produced an invalid structured result: {exc}\n"
                f"See `{diagnostics_path.name}` in the workspace bundle for details."
            )

        _write_diagnostics(
            workspace,
            effort=effort_name,
            cli_flag=cli_flag,
            timeout_seconds=timeout_secs,
            exit_code=proc.returncode,
            elapsed_seconds=elapsed_final,
            prompt_file=prompt_file,
            schema_file=schema_file,
            result_file=result_file,
            success=True,
            timed_out=False,
            stderr_tail=stderr_tail,
            stdout_tail=stdout_tail,
        )
        return True, run_output, f"Codex exec completed in {elapsed_final:.0f}s"

    except Exception as e:
        elapsed_final = time.monotonic() - start_time
        stderr_tail = stderr_drainer.tail()
        stdout_tail = stdout_drainer.tail()
        diagnostics_path = _write_diagnostics(
            workspace,
            effort=profile["name"],
            cli_flag=profile["cli_flag"],
            timeout_seconds=profile["timeout_seconds"],
            exit_code=proc.returncode if proc else None,
            elapsed_seconds=elapsed_final,
            prompt_file=prompt_file,
            schema_file=schema_file,
            result_file=result_file,
            success=False,
            timed_out=False,
            stderr_tail=stderr_tail,
            stdout_tail=stdout_tail,
        )
        return False, None, (
            f"Codex exec error: {e}\n"
            f"See `{diagnostics_path.name}` in the workspace bundle for details."
        )


def generate_fallback_bundle(run_dir: Path, effort: str = DEFAULT_EFFORT) -> Path:
    """Generate a fallback bundle for manual execution."""
    fallback_dir = run_dir / "fallback"
    fallback_dir.mkdir(exist_ok=True)

    workspace = run_dir / "workspace"

    # Copy relevant files
    for filename in [
        "prompt.md", "output_schema.json", "input_rfq.md",
        "retrieved_cases.json", "retrieved_snippets.json",
        "scorecard_prefill.json", "context_hints.json", "run_options.json",
        DIAGNOSTICS_FILE_NAME,
    ]:
        src = workspace / filename
        if src.exists():
            shutil.copy2(src, fallback_dir / filename)

    # Generate HOW_TO_RUN.md
    how_to_run = f"""# How to Run This Bundle Manually

## Option 1: Codex CLI

```bash
codex exec \\
  --skip-git-repo-check \\
  --sandbox workspace-write \\
  -c model_reasoning_effort={effort} \\
  -C {fallback_dir} \\
  --output-schema output_schema.json \\
  -o result.json \\
  - < prompt.md
```

## Option 2: Codex App

1. Open the Codex app
2. Create a new task
3. Copy the contents of `prompt.md` as the task prompt
4. Attach the following files as context:
   - `retrieved_cases.json`
   - `retrieved_snippets.json`
   - `scorecard_prefill.json`
   - `context_hints.json`
   - `run_options.json`
5. Ask Codex to produce output matching `output_schema.json`
6. Save the result as `result.json` in this directory

## Option 3: Claude Code CLI

```bash
claude -p "$(cat prompt.md)" \\
  --output-format json > result.json
```

## After Running

Place the `result.json` file back into:
```
{run_dir / "output" / "result.json"}
```

Then reload the application to see the results in the Review screen.
"""

    (fallback_dir / "HOW_TO_RUN.md").write_text(how_to_run, encoding="utf-8")

    return fallback_dir
