# OpenCode in rootless Podman

One container per project, connected to Desktop over localhost.  Requires Python 3.9+ and rootless Podman. The Debian image includes OpenCode, Node, Python, Git, curl, and ripgrep.

## Setup

Ensure Podman is running rootless.  xFor an existing machine, stop it and run `podman machine set --rootful=false` before restarting.

```sh
./build.sh
```

Behind a proxy, run `./proxy.sh` after starting the VM, before building.  Repeat after VM restarts or proxy changes. This restarts Podman's API service, interrupting active requests.

## Usage

```sh
./oc.py up projects/P -w clones/Q
./oc.py connect projects/P
./oc.py cli projects/P
./oc.py logs projects/P
./oc.py shell projects/P
./oc.py stop projects/P
./oc.py remove projects/P
```

Add the URL and credentials printed by `connect` to Desktop.  Open `/workspace/P`; sibling workspace Q is at `/workspace/Q`.  Repeat `-w` for more directories; names must be unique.

`cli` requires a local OpenCode CLI supporting `--server`. The wrapper supplies the project's server URL, password, and host directory. Pass interactive flags such as `--continue`, `--session`, or `--prompt` after `--`, as in `./oc.py cli projects/P -- --continue`.

`up` replaces the container. Supply all extra workspaces each time.  Ports are assigned automatically; use `--port 4096` for a fixed port.  To change versions, use matching build and image arguments:

```sh
./build.sh 2.2.5
./oc.py up projects/P --image localhost/opencode-dev:2.2.5
```

## Mounts and storage

- Projects and extra workspaces are writable under `/workspace/<name>`.
- Host `~/.config/opencode` and `~/.config/agents` mount read-only at matching absolute paths, preserving symlinks. The base `AGENTS.md` loads automatically.
- User git config mounts read-only at `~/.gitconfig` and `~/.config/git` when present, so Git's own precedence applies in the container.
- `container-instructions.md` mounts read-only at `/workspace/AGENTS.md` and loads through configured instructions, since discovery stops at the project root. Edit it to change container guidance.
- Each project's persistent home volume stores conversations and provider credentials in `~/.local/share/opencode`, including `opencode.db`.  Removing containers preserves it; deleting the volume or VM does not.
- Server passwords live on the host in `~/.local/state/opencode-podman`.

Container identity follows the main project's absolute host path.  Override config and password locations with `OPENCODE_HOST_CONFIG` and `OPENCODE_HOST_STATE`. Read-only config may require preinstalled plugin dependencies.

Containers run without root or capabilities, with a read-only image filesystem and localhost-only published ports. Network access remains enabled; mounted project files, including secrets and `.git`, remain accessible.
