# `boxedcode`

One container per project, connected to Desktop over localhost.  Requires Python 3.9+ and rootless Podman. The Debian image includes OpenCode, Node, Python, Git, curl, and ripgrep.

## Setup

Ensure Podman is running rootless. For an existing machine, stop it and run `podman machine set --rootful=false` before restarting.

```sh
uv tool install .
./build.sh
```

Behind a proxy, run `./proxy.sh` after starting the VM, before building.  Repeat after VM restarts or proxy changes. This restarts Podman's API service, interrupting active requests.

## Usage

```sh
boxedcode up projects/P -w clones/Q
boxedcode connect projects/P
boxedcode cli projects/P
boxedcode logs projects/P
boxedcode shell projects/P
boxedcode stop projects/P
boxedcode remove projects/P
```

Add the URL and credentials printed by `connect` to Desktop.  Open `/workspace/P`; sibling workspace Q is at `/workspace/Q`.  Repeat `-w` for more directories; names must be unique.

`cli` requires a local OpenCode CLI supporting `--server`. The wrapper supplies the project's server URL, password, and host directory. Pass interactive flags such as `--continue`, `--session`, or `--prompt` after `--`, as in `boxedcode cli projects/P -- --continue`.

`python -m boxedcode` and the legacy `oc.py` wrapper also work after installation.

`up` replaces the container. Supply all extra workspaces each time.  Ports are assigned automatically; use `--port 4096` for a fixed port.  To change versions, use matching build and image arguments:

```sh
./build.sh 2.2.5
boxedcode up projects/P --image localhost/opencode-dev:2.2.5
```

## Mounts and storage

- Projects and extra workspaces are writable under `/workspace/<name>`.
- Host `~/.config/opencode` and `~/.config/agents` mount read-only at matching absolute paths, preserving symlinks. The base `AGENTS.md` loads automatically.
- User git config mounts read-only at `~/.gitconfig` and `~/.config/git` when present, so Git's own precedence applies in the container.
- The packaged `src/boxedcode/container-instructions.md` mounts read-only at `/workspace/AGENTS.md` and loads through configured instructions, since discovery stops at the project root. Edit it and reinstall to change container guidance.
- Each project's conversations and provider credentials live on the host in `~/.local/state/opencode-podman/<project-key>/data`, mounted writable at `/data/opencode`, including `opencode.db`. `XDG_DATA_HOME=/data` keeps this mount outside the home volume. Removing containers, volumes, or the VM preserves this data.
- On the first `up` after upgrading, the wrapper stops the old container and copies existing OpenCode data from its home volume. The original volume remains intact. If migration fails, the old container stays stopped; fix the error and retry `up`.
- State, caches, and other home files remain in the project's persistent Podman home volume. Startup needs no root helper or added capabilities.
- Server passwords live on the host in `~/.local/state/opencode-podman`.
- Optional provider variables in `~/.local/state/opencode-podman/shared.env` apply to every project server; rerun `up` after changes.

Container identity follows the main project's absolute host path. Override config and state locations with `OPENCODE_HOST_CONFIG` and `OPENCODE_HOST_STATE`. State includes server passwords and OpenCode data; keep it outside mounted workspaces. Back up data with the server stopped. Read-only config may require preinstalled plugin dependencies.

On macOS, database access uses Podman's host file sharing. SQLite locking and performance depend on that filesystem.

Containers run without root or capabilities, with a read-only image filesystem and localhost-only published ports. Network access remains enabled; mounted project files, including secrets and `.git`, remain accessible.

## Development

```sh
uv sync
uv run boxedcode --help
uv run pytest
uv build
```

`uv sync` installs the package editable. Build and proxy scripts remain repository tools.
