import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def launch(tmp_path):
    home = tmp_path / "home"
    project = tmp_path / "project"
    binary = tmp_path / "bin"
    for directory in (
        home / ".config/opencode", home / ".config/agents", project, binary,
    ):
        directory.mkdir(parents=True)
    log = tmp_path / "calls"
    executable = binary / "podman"
    executable.write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, sys\n"
        "args = sys.argv[1:]\n"
        "with open(os.environ['CALLS'], 'a') as log:\n"
        "    log.write(json.dumps(args) + '\\n')\n"
        "if args[0] == 'info': print('true')\n"
        "if args[:2] == ['container', 'exists']:\n"
        "    sys.exit(int(os.environ['CONTAINER']))\n"
        "if args[:2] == ['volume', 'exists']:\n"
        "    sys.exit(int(os.environ['VOLUME']))\n"
        "if args[0] == 'run' and '/legacy' in ' '.join(args):\n"
        "    for value in args:\n"
        "        if value.endswith(':/data:rw'):\n"
        "            target = pathlib.Path(value[:-9])\n"
        "            (target / 'opencode.db').write_text('legacy')\n"
        "    sys.exit(int(os.environ['MIGRATION']))\n"
        "if args[0] == 'port': print('127.0.0.1:4096')\n"
    )
    executable.chmod(0o700)
    key = hashlib.sha256(str(project).encode()).hexdigest()[:16]
    state = home / ".local/state/opencode-podman" / key

    def run(container=0, volume=0, migration=0):
        environment = {
            **os.environ,
            "HOME": str(home),
            "PATH": f"{binary}:{os.environ['PATH']}",
            "OPENCODE_HOST_CONFIG": str(home / ".config/opencode"),
            "OPENCODE_HOST_STATE": str(state.parent),
            "CALLS": str(log),
            "CONTAINER": str(container),
            "VOLUME": str(volume),
            "MIGRATION": str(migration),
        }
        result = subprocess.run(
            [sys.executable, "-m", "boxedcode", "up", str(project)],
            env=environment, capture_output=True, text=True,
        )
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        return result, calls

    return run, state


@pytest.mark.parametrize("container,volume", [(0, 0), (1, 0), (1, 1)])
def test_host_storage(launch, container, volume):
    run, state = launch
    result, calls = run(container=container, volume=volume)
    assert result.returncode == 0, result.stderr
    data = state / "data"
    assert data.is_dir()
    assert (data / "opencode.db").exists() == (volume == 0)
    server = next(call for call in calls if "--detach" in call)
    assert f"{data}:/data/opencode:rw" in server
    assert "XDG_DATA_HOME=/data" in server
    assert not any(
        "/.local/share/opencode:" in value for value in server
    )
    instructions = next(
        value.removesuffix(":/workspace/AGENTS.md:ro")
        for value in server if value.endswith(":/workspace/AGENTS.md:ro")
    )
    assert Path(instructions).is_file()
    for call in calls:
        if call[0] == "run":
            assert "--user=1000:1000" in call
            assert "--cap-drop=all" in call
            assert not any(value.startswith("--cap-add") for value in call)
    if container == 0:
        stop = next(i for i, call in enumerate(calls) if call[0] == "stop")
        copy = next(i for i, call in enumerate(calls) if "--rm" in call)
        remove = next(i for i, call in enumerate(calls) if call[0] == "rm")
        assert stop < copy < remove


@pytest.mark.parametrize("shared", [False, True])
def test_shared_environment(launch, shared):
    run, state = launch
    shared_env = state.parent / "shared.env"
    if shared:
        shared_env.parent.mkdir(parents=True, exist_ok=True)
        shared_env.write_text("ANTHROPIC_API_KEY=test\n")
    result, calls = run()
    assert result.returncode == 0, result.stderr
    server = next(call for call in calls if "--detach" in call)
    env_files = [
        value for index, value in enumerate(server)
        if index and server[index - 1] == "--env-file"
    ]
    expected = [str(state / "server.env")]
    if shared:
        expected.insert(0, str(shared_env))
    assert env_files == expected


def test_existing_storage(launch):
    run, state = launch
    data = state / "data"
    data.mkdir(parents=True)
    database = data / "opencode.db"
    database.write_text("existing")
    result, calls = run()
    assert result.returncode == 0, result.stderr
    assert database.read_text() == "existing"
    assert not any("/legacy" in " ".join(call) for call in calls)
    assert not any(call[0] == "stop" for call in calls)


def test_failed_migration(launch):
    run, state = launch
    result, calls = run(migration=1)
    assert result.returncode != 0
    assert not (state / "data").exists()
    assert not list(state.glob(".data-*"))
    assert not any(call[0] == "rm" for call in calls)
    assert not any("--detach" in call for call in calls)


@pytest.mark.parametrize(
    "command",
    [
        ["boxedcode"],
        [sys.executable, "-m", "boxedcode"],
        [sys.executable, str(Path(__file__).resolve().parents[1] / "oc.py")],
    ],
)
def test_help(command):
    result = subprocess.run(
        [*command, "--help"], capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "up" in result.stdout
    assert "connect" in result.stdout
