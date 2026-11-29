"""Run one rootless OpenCode container per project."""

import argparse
import hashlib
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path


def podman(*args, capture=False, check=True):
    return subprocess.run(
        ["podman", *map(str, args)], check=check, text=True,
        stdout=subprocess.PIPE if capture else None,
    )


def run():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="cli [project] -- [OpenCode flags]",
    )
    commands = parser.add_subparsers(dest="action", required=True)
    up = commands.add_parser("up", help="Start or replace a project server")
    up.add_argument(
        "--workspace", "-w", action="append", default=[], metavar="DIR",
        help="Mount another directory beside the project",
    )
    up.add_argument("--image", default="localhost/opencode-dev:2.2.5")
    up.add_argument("--port", type=int, default=0)
    for command, help_text in (
        ("stop", "Stop the project server"),
        ("remove", "Remove the project container"),
        ("logs", "Follow server logs"),
        ("shell", "Open a shell in the container"),
        ("connect", "Show server connection details"),
        ("cli", "Connect the local OpenCode CLI"),
    ):
        commands.add_parser(command, help=help_text)
    for command in commands.choices.values():
        command.add_argument("project", nargs="?", default=".")
    argv = sys.argv[1:]
    extra = []
    if "--" in argv:
        separator = argv.index("--")
        extra, argv = argv[separator + 1:], argv[:separator]
    args = parser.parse_args(argv)
    project = Path(args.project).resolve(strict=True)
    if not project.is_dir() or project == Path.home():
        parser.error("Select a project directory, not your home")
    directories = [project]
    if args.action == "up":
        directories.extend(Path(path).resolve(strict=True) for path in args.workspace)
    names = set()
    mounts = []
    for directory in directories:
        if not directory.is_dir() or directory == Path.home().resolve():
            parser.error("Select workspace directories, not your home")
        if not directory.name or directory.name in names or directory.name == "AGENTS.md":
            parser.error("Workspace names must be unique and avoid AGENTS.md")
        if ":" in str(directory):
            parser.error("Workspace paths cannot contain colons")
        names.add(directory.name)
        mounts.extend([
            "--volume", f"{directory}:/workspace/{directory.name}:rw",
        ])
    if args.action == "up" and not 0 <= args.port <= 65535:
        parser.error("Invalid port")
    key = hashlib.sha256(str(project).encode()).hexdigest()[:16]
    name = f"opencode-{key}"
    home = str(Path.home())
    config = Path(os.environ.get(
        "OPENCODE_HOST_CONFIG", str(Path.home() / ".config/opencode"),
    )).resolve()
    agents = Path.home() / ".config/agents"
    gitconfig = Path.home() / ".gitconfig"
    gitconfig_dir = Path.home() / ".config/git"
    instructions = Path(__file__).resolve().parent / "container-instructions.md"
    state = Path(os.environ.get(
        "OPENCODE_HOST_STATE", str(Path.home() / ".local/state/opencode-podman"),
    )) / key
    shared = state.parent / "shared.env"
    credentials = state / "server.env"
    data = state / "data"
    if ":" in str(state.resolve()):
        parser.error("State paths cannot contain colons")
    if any(state.resolve().is_relative_to(path) for path in directories):
        parser.error("Credential storage must be outside mounted workspaces")

    if args.action == "up":
        rootless = podman("info", "--format", "{{.Host.Security.Rootless}}",
                          capture=True).stdout.strip()
        if rootless != "true":
            parser.error("Rootless Podman required")
        for directory in (config, agents):
            if not directory.is_dir():
                parser.error(f"Missing directory: {directory}")
        if not instructions.is_file():
            parser.error(f"Missing instruction file: {instructions}")
        git_mounts = []
        for source, target, is_dir in (
            (gitconfig_dir, f"{home}/.config/git", True),
            (gitconfig, f"{home}/.gitconfig", False),
        ):
            if not source.exists():
                continue
            if source.is_dir() != is_dir:
                parser.error(f"Unexpected git config type: {source}")
            if ":" in str(source) or ":" in str(source.resolve()):
                parser.error(f"Git config path cannot contain colons: {source}")
            git_mounts.extend(["--volume", f"{source}:{target}:ro"])
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        state.chmod(0o700)
        if not credentials.exists():
            descriptor = os.open(
                credentials, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600,
            )
            with os.fdopen(descriptor, "w") as stream:
                stream.write(f"OPENCODE_PASSWORD={secrets.token_urlsafe(32)}\n")
        exists = podman("container", "exists", name, check=False).returncode
        if exists not in (0, 1):
            raise RuntimeError("Container lookup failed")
        if data.exists() and not data.is_dir():
            parser.error("Data storage must be a directory")
        if not data.exists():
            volume = podman(
                "volume", "exists", f"{name}-home", check=False,
            ).returncode
            if volume not in (0, 1):
                raise RuntimeError("Volume lookup failed")
            if exists == 0:
                podman("stop", name)
            with tempfile.TemporaryDirectory(
                prefix=".data-", dir=state,
            ) as temporary:
                staging = Path(temporary) / "data"
                staging.mkdir(mode=0o700)
                if volume == 0:
                    podman(
                        "run", "--rm", "--network=none",
                        "--userns=keep-id:uid=1000,gid=1000",
                        "--user=1000:1000", "--cap-drop=all",
                        "--security-opt=no-new-privileges", "--read-only",
                        "--volume", f"{name}-home:/legacy:ro",
                        "--volume", f"{staging.resolve()}:/data:rw",
                        "--entrypoint", "sh", args.image, "-c",
                        "if [ -d /legacy/.local/share/opencode ]; then "
                        "cp -a /legacy/.local/share/opencode/. /data/; fi",
                    )
                staging.rename(data)
        if exists == 0:
            podman("rm", "--force", name)
        podman(
            "run", "--detach", "--name", name,
            "--label", f"local.opencode.project={project}",
            "--userns=keep-id:uid=1000,gid=1000", "--user=1000:1000",
            "--cap-drop=all", "--security-opt=no-new-privileges",
            "--read-only", "--tmpfs=/tmp:rw,nosuid,nodev,size=1g",
            "--pids-limit=512", "--memory=4g", "--cpus=4",
            "--env", f"HOME={home}",
            "--env", f"XDG_CONFIG_HOME={home}/.config",
            "--env", "XDG_DATA_HOME=/data",
            "--env", f"XDG_STATE_HOME={home}/.local/state",
            "--env", f"XDG_CACHE_HOME={home}/.cache",
            *(["--env-file", shared] if shared.is_file() else []),
            "--env-file", credentials,
            "--publish", f"127.0.0.1:{args.port or ''}:4096",
            "--volume", f"{name}-home:{home}:U",
            "--volume", f"{data.resolve()}:/data/opencode:rw",
            "--volume", f"{config}:{home}/.config/opencode:ro",
            "--volume", f"{agents}:{home}/.config/agents:ro",
            *git_mounts,
            "--volume", f"{instructions}:/workspace/AGENTS.md:ro",
            *mounts,
            "--workdir", f"/workspace/{project.name}", args.image,
        )
        print(name)
        print("Server starting; inspect logs before connecting")
        print(podman("port", name, "4096/tcp", capture=True).stdout.strip())
    elif args.action == "stop":
        podman("stop", name)
    elif args.action == "remove":
        podman("rm", "--force", name)
    elif args.action == "logs":
        podman("logs", "--follow", name)
    elif args.action == "shell":
        podman("exec", "--interactive", "--tty", name, "bash")
    elif args.action in ("connect", "cli"):
        address = podman("port", name, "4096/tcp", capture=True).stdout.strip()
        password = credentials.read_text().strip().split("=", 1)[1]
        if args.action == "cli":
            environment = os.environ.copy()
            environment["OPENCODE_PASSWORD"] = password
            os.execvpe("opencode", [
                "opencode", "--server", f"http://{address}",
                *extra, str(project),
            ], environment)
        print(f"Server: http://{address}")
        print("Username: opencode")
        print(f"Password: {password}")


def main():
    try:
        run()
    except (OSError, subprocess.CalledProcessError, RuntimeError) as error:
        sys.exit(str(error))
