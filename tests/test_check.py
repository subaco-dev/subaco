"""`subaco check` のテスト。本物の hive（隣の subaco-hive か HIVE_BIN）を通して確かめる。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HIVE_SRC = Path(os.environ.get("SUBACO_HIVE_SRC", ROOT.parent / "subaco-hive"))


@pytest.fixture
def env(tmp_path):
    env = {**os.environ, "HIVE_HOME": str(tmp_path / "home"), "PYTHONUTF8": "1"}
    if "HIVE_BIN" not in env:
        if not (HIVE_SRC / "subaco_hive" / "runner.py").is_file():
            pytest.skip("hive run に対応した subaco-hive がありません")
        launcher = tmp_path / "hive"
        launcher.write_text(
            f'#!/bin/sh\nPYTHONPATH="{HIVE_SRC}" exec "{sys.executable}" -m subaco_hive.cli "$@"\n'
        )
        launcher.chmod(0o755)
        env["HIVE_BIN"] = str(launcher)
    return env


@pytest.fixture
def proj(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    (root / "a.txt").write_text("x\n")
    return root


def subaco(cwd, env, *args):
    return subprocess.run(
        [sys.executable, str(ROOT / "bin" / "subaco"), *args],
        cwd=cwd, env=env, capture_output=True, text=True,
    )  # fmt: skip


def config(proj, text):
    (proj / "subaco.toml").write_text(text, encoding="utf-8")


def test_all_pass_from_subdirectory(proj, env):
    config(proj, '[checks.one]\nrun = "test -f a.txt"\n[checks.two]\nrun = ["true"]\n')
    (proj / "sub").mkdir()
    p = subaco(proj / "sub", env, "check")
    assert p.returncode == 0, p.stderr
    assert "2 件すべて合格" in p.stdout


def test_failure_shows_place_and_reason_and_runs_the_rest(proj, env):
    config(
        proj,
        "[checks.bad]\nrun = \"echo 'a.txt:1: 壊れています'; exit 3\"\n"
        '[checks.good]\nrun = "true"\n',
    )
    p = subaco(proj, env, "check")
    assert p.returncode == 1
    assert "失敗 bad（終了コード 3" in p.stdout
    assert "a.txt:1 壊れています" in p.stdout
    assert "合格 good" in p.stdout
    why = subprocess.run(
        [env["HIVE_BIN"], "why", "a.txt"], cwd=proj, env=env, capture_output=True, text=True
    )
    assert "未解消" in why.stdout


def test_json(proj, env):
    config(proj, "[checks.bad]\nrun = \"echo 'a.txt:1: x'; exit 1\"\n")
    p = subaco(proj, env, "check", "--json")
    body = json.loads(p.stdout)
    assert p.returncode == 1
    assert body["ok"] is False
    assert body["checks"][0]["failures"] == [{"path": "a.txt", "line": 1, "message": "x"}]
    assert body["checks"][0]["stored"] == "shared"


def test_failure_without_place_shows_output(proj, env):
    config(proj, '[checks.bad]\nrun = "echo 理由だけ; exit 1"\n')
    assert "| 理由だけ" in subaco(proj, env, "check").stdout


def test_select_and_list(proj, env):
    config(proj, '[checks.a]\nrun = "false"\n[checks.b]\nrun = "true"\n')
    assert subaco(proj, env, "check", "b").returncode == 0
    assert subaco(proj, env, "check", "--list").stdout == "a: false\nb: true\n"
    assert subaco(proj, env, "check", "zzz").returncode == 2


def test_timeout_missing_command_and_stdin(proj, env):
    config(
        proj,
        '[checks.slow]\nrun = "sleep 20"\ntimeout = 0.5\n'
        '[checks.none]\nrun = ["no-such-command-xyz"]\n'
        '[checks.stdin]\nrun = "cat"\n',
    )
    body = json.loads(subaco(proj, env, "check", "--json").stdout)
    assert [c["exit_code"] for c in body["checks"]] == [124, 127, 0]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "[checks]\n",
        "checks = 1\n",
        "[checks.a]\n",
        '[checks.a]\nrun = ""\n',
        "[checks.a]\nrun = [1]\n",
        '[checks.a]\nrun = "x"\ntimeout = -1\n',
        '[checks.a]\nrun = "x"\ntypo = 1\n',
        '[check.a]\nrun = "x"\n',
        "壊れた toml",
    ],
)
def test_bad_config_is_not_a_failed_check(proj, env, text):
    config(proj, text)
    p = subaco(proj, env, "check")
    assert (p.returncode, p.stdout) == (2, "")
    assert p.stderr.startswith("エラー: ")


def test_missing_config_and_missing_or_old_hive(proj, env, tmp_path):
    assert subaco(proj, env, "check").returncode == 2
    config(proj, '[checks.a]\nrun = "true"\n')
    p = subaco(proj, {**env, "HIVE_BIN": "no-such-hive"}, "check")
    assert (p.returncode, "hive が見つかりません" in p.stderr) == (2, True)
    p = subaco(proj, {**env, "HIVE_BIN": shutil.which("true")}, "check")
    assert (p.returncode, "受け取れません" in p.stderr) == (2, True)


@pytest.mark.parametrize("value", ["inf", "nan", "-inf"])
def test_non_finite_timeout_is_a_setup_error(proj, env, value):
    config(proj, f'[checks.a]\nrun = "true"\ntimeout = {value}\n')
    p = subaco(proj, env, "check")
    assert p.returncode == 2 and "timeout" in p.stderr


def test_check_name_may_start_with_a_hyphen(proj, env):
    config(proj, '[checks.--json]\nrun = "true"\n[checks.-x]\nrun = "true"\n')
    p = subaco(proj, env, "check", "--json")
    assert p.returncode == 0, p.stderr
    assert [c["name"] for c in json.loads(p.stdout)["checks"]] == ["--json", "-x"]


def test_relative_hive_bin_works_from_a_subdirectory(proj, env):
    """検査は subaco.toml の場所で動くが、HIVE_BIN は呼び出した場所から数える。"""
    config(proj, '[checks.a]\nrun = "true"\n')
    sub = proj / "sub"
    sub.mkdir()
    target = shutil.which(env["HIVE_BIN"])
    (sub / "hive").symlink_to(target)
    p = subaco(sub, {**env, "HIVE_BIN": "./hive"}, "check")
    assert p.returncode == 0, p.stderr


@pytest.mark.parametrize(
    "data", [b'[checks.a]\nrun = "\xff"\n', b'[checks.a]\nrun = "a\\u0000b"\n']
)
def test_unusable_config_text_is_a_setup_error(proj, env, data):
    (proj / "subaco.toml").write_bytes(data)
    p = subaco(proj, env, "check")
    assert p.returncode == 2 and "エラー" in p.stderr and "Traceback" not in p.stderr


def test_list_shows_any_valid_command(proj, env):
    config(
        proj,
        '[checks.a]\nrun = ["sh", "-c"]\n[checks.b]\nrun = ["echo", "x y"]\n[checks.c]\nrun = "a | b"\n',
    )
    p = subaco(proj, env, "check", "--list")
    assert p.returncode == 0, p.stderr
    assert p.stdout.splitlines() == ["a: sh -c", "b: echo 'x y'", "c: a | b"]
