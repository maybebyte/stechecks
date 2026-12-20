"""Harness for running the installed Vale CLI against isolated temporary style trees.

Every run uses ``--no-global``, an explicit absolute ``--config`` and ``--output=JSON``, and
passes arguments as a list. A run that Vale rejects (exit code 2 or output that is not the
expected JSON shape) raises :class:`ValeToolError`; assertions on alerts never treat exit
code 0 alone as success.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypeAlias, TypeGuard, cast

Via: TypeAlias = Literal["stdin", "file"]
Expected: TypeAlias = tuple[str, int, int, int, str]
"""An expected alert: ``(check, line, start column, end column, severity)``."""

REPO_ROOT = Path(__file__).resolve().parent.parent
VALE_VERSION = "3.30.0"
MODE_CONFIGS: Mapping[str, str] = {"descriptive": ".vale.ini", "procedural": "procedure.ini"}
FORMATS = (".md", ".txt")
VIAS: tuple[Via, ...] = ("stdin", "file")
TIMEOUT_SECONDS = 30
_ALERT_KEYS = {"Check", "Line", "Span", "Severity", "Message", "Match"}
SEVERITIES = ("suggestion", "warning", "error")


class ValeToolError(RuntimeError):
    pass


@dataclass(frozen=True)
class Alert:
    check: str
    line: int
    start: int
    end: int
    severity: str
    message: str
    match: str


@dataclass(frozen=True)
class ValeRun:
    args: tuple[str, ...]
    exit_code: int
    stdout: str
    stderr: str
    alerts: tuple[Alert, ...]

    def checks(self) -> list[str]:
        return sorted(alert.check for alert in self.alerts)


def vale_executable() -> str:
    found = shutil.which("vale")
    if found is None:
        raise ValeToolError("vale is not on PATH")
    return str(Path(found).resolve())


def vale_version(executable: str) -> str:
    completed = subprocess.run(
        [executable, "--version"],
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=True,
    )
    return completed.stdout.strip().removeprefix("vale version ")


def read_vale_ini(path: Path) -> dict[str, dict[str, str]]:
    """Parse a Vale config into sections; top-level keys live under the empty section ``""``."""
    sections: dict[str, dict[str, str]] = {"": {}}
    current = sections[""]
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith((";", "#")):
            continue
        if line.startswith("[") and line.endswith("]") and "=" not in line:
            current = sections.setdefault(line[1:-1], {})
            continue
        key, separator, value = line.partition("=")
        if not separator:
            raise ValueError(f"{path}: not a key/value line: {raw!r}")
        current[key.strip()] = value.strip()
    return sections


def based_on_styles(path: Path, section: str) -> list[str]:
    value = read_vale_ini(path)[section]["BasedOnStyles"]
    return [style.strip() for style in value.split(",")]


@dataclass(frozen=True)
class StyleTree:
    root: Path

    @property
    def styles(self) -> Path:
        return self.root / "styles"

    def config(self, mode: str) -> Path:
        return self.root / MODE_CONFIGS[mode]

    def write_config(self, name: str, content: str) -> Path:
        path = self.root / name
        _ = path.write_text(content, encoding="utf-8")
        return path

    def write_rule(self, rule_id: str, body: str) -> Path:
        style, _, name = rule_id.partition(".")
        path = self.styles / style / f"{name}.yml"
        path.parent.mkdir(parents=True, exist_ok=True)
        _ = path.write_text(body, encoding="utf-8")
        return path


def make_tree(root: Path, *, rules: Iterable[str] = ()) -> StyleTree:
    """Copy both shipped mode configs and an allowlist of shipped style files into ``root``.

    ``rules`` are paths relative to ``styles/`` (rule files and any scripts they reference),
    so a module copies only the rules it owns and unfinished siblings cannot affect it. Every
    style a copied config names gets a directory, which may stay empty.
    """
    tree = StyleTree(root)
    tree.styles.mkdir(parents=True)
    for name in MODE_CONFIGS.values():
        config = REPO_ROOT / name
        _ = shutil.copyfile(config, root / name)
        for section, values in read_vale_ini(config).items():
            if "BasedOnStyles" in values:
                for style in based_on_styles(config, section):
                    (tree.styles / style).mkdir(exist_ok=True)
    for relative in rules:
        target = tree.styles / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = shutil.copyfile(REPO_ROOT / "styles" / relative, target)
    return tree


def run_vale(
    config: Path,
    text: str,
    ext: str,
    *,
    via: Via,
    cwd: Path,
    executable: str | None = None,
) -> ValeRun:
    """Lint ``text`` as an ``ext`` document through stdin or a file and parse the JSON alerts."""
    exe = executable or vale_executable()
    args = [exe, "--no-global", f"--config={config.resolve()}", "--output=JSON"]
    expected_key = f"stdin{ext}"
    stdin: str | None = None
    if via == "stdin":
        args.append(f"--ext={ext}")
        stdin = text
    else:
        document = cwd / f"input{ext}"
        _ = document.write_text(text, encoding="utf-8")
        args.append(str(document))
        expected_key = str(document)
    completed = subprocess.run(
        args,
        input=stdin,
        capture_output=True,
        text=True,
        cwd=cwd,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    run_args = tuple(args)
    if completed.returncode not in (0, 1):
        raise ValeToolError(
            f"vale exited {completed.returncode}: {completed.stderr or completed.stdout}"
        )
    alerts = parse_alerts(completed.stdout, expected_key)
    check_positions(alerts, text)
    if completed.returncode == 1 and not any(alert.severity == "error" for alert in alerts):
        raise ValeToolError(f"vale exited 1 without an error-level alert: {completed.stderr}")
    return ValeRun(run_args, completed.returncode, completed.stdout, completed.stderr, alerts)


def parse_alerts(stdout: str, expected_key: str) -> tuple[Alert, ...]:
    try:
        document = cast(object, json.loads(stdout))
    except json.JSONDecodeError as error:
        raise ValeToolError(f"vale output is not JSON: {stdout!r}") from error
    if not isinstance(document, dict):
        raise ValeToolError(f"vale output is not a JSON object: {stdout!r}")
    files = cast(dict[str, object], document)
    if not files:
        return ()
    if list(files) != [expected_key]:
        raise ValeToolError(f"vale reported {list(files)}, expected only {expected_key!r}")
    entries = files[expected_key]
    if not isinstance(entries, list):
        raise ValeToolError(f"alerts for {expected_key} are not a list")
    return tuple(_parse_alert(entry) for entry in cast(list[object], entries))


def _parse_alert(entry: object) -> Alert:
    if not isinstance(entry, dict):
        raise ValeToolError(f"malformed alert: {entry!r}")
    fields = cast(dict[str, object], entry)
    if not _ALERT_KEYS.issubset(fields):
        raise ValeToolError(f"malformed alert: {entry!r}")
    check, line, span = fields["Check"], fields["Line"], fields["Span"]
    severity, message, match = fields["Severity"], fields["Message"], fields["Match"]
    if not isinstance(check, str) or not check:
        raise ValeToolError(f"malformed check: {entry!r}")
    if not _is_position(line):
        raise ValeToolError(f"malformed line: {entry!r}")
    if not isinstance(span, list) or len(cast(list[object], span)) != 2:
        raise ValeToolError(f"malformed span: {entry!r}")
    start, end = cast(list[object], span)
    if not _is_position(start) or not _is_position(end) or start > end:
        raise ValeToolError(f"malformed span: {entry!r}")
    if severity not in SEVERITIES:
        raise ValeToolError(f"malformed severity: {entry!r}")
    if not isinstance(message, str) or not isinstance(match, str):
        raise ValeToolError(f"malformed message or match: {entry!r}")
    return Alert(
        check=check,
        line=line,
        start=start,
        end=end,
        severity=cast(str, severity),
        message=message,
        match=match,
    )


def _is_position(value: object) -> TypeGuard[int]:
    """Vale lines and columns are one-based integers; JSON ``true`` is not a position."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def check_positions(alerts: Iterable[Alert], text: str) -> None:
    """Reject alerts that lie outside ``text``.

    Columns count characters. A match that spans lines may end past its first line, so only
    single-line matches must end within their line.
    """
    lines = text.split("\n")
    for alert in alerts:
        if alert.line > len(lines) or (
            "\n" not in alert.match and alert.end > len(lines[alert.line - 1])
        ):
            raise ValeToolError(f"alert outside the input: {alert!r}")


def assert_alerts(run: ValeRun, expected: Iterable[Expected]) -> None:
    """Require exactly the given alerts, in any order, with no unexpected ones."""
    observed = sorted(
        (alert.check, alert.line, alert.start, alert.end, alert.severity) for alert in run.alerts
    )
    wanted = sorted(expected)
    assert observed == wanted, (
        f"alerts {observed} != expected {wanted}\nstdout: {run.stdout}\nstderr: {run.stderr}"
    )
