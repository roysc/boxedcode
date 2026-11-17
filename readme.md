# OpenCode in rootless Podman

A shared development image, one server container per project, and Desktop
connecting over localhost. Requires Python 3.9+ and rootless Podman.

## Build

On macOS, install Podman and initialize a rootless machine:

```sh
brew install podman
podman machine init --rootful=false
podman machine start
podman info --format '{{.Host.Security.Rootless}}'
```

For an existing machine, stop it before changing its rootful setting:

```sh
podman machine stop
podman machine set --rootful=false
podman machine start
```

Build the pinned release, preferably matching Desktop:

```sh
./build.sh 2.2.5
```

The image uses the official `@opencode/cli` npm package on Debian with Node,
Python, Git, SSH client, curl, and ripgrep. Add project toolchains to the
Containerfile. The build runs `opencode --version` to catch installation errors.
Version tags pin OpenCode; base tags and Debian packages remain mutable.
Use image digests and package snapshots if exact rebuilds matter.

## Proxy setup

On macOS, image pulls run in the VM's rootless Podman API service.
Your terminal's proxy variables alone do not configure that service.
After starting the machine with your proxy environment set, run:

```sh
./proxy.sh
./build.sh
```

The helper imports the VM shell's HTTP/HTTPS proxy variables into its user
service manager and restarts `podman.service`. This interrupts active API
requests, including builds. Run it before building, and repeat after a VM
restart or proxy change. It does not write persistent service configuration.

Podman translates host loopback proxy addresses into
`host.containers.internal` inside the VM. Check the VM's environment if the
proxy changes; importing stale settings will faithfully preserve the problem.
The proxy must be reachable from the VM. Build steps inherit the service's
proxy variables, so registry pulls and package installation use the same route.
Do not bake proxy addresses or credentials into the Containerfile.

## Daily use

```sh
./oc.py up /absolute/path/to/project
./oc.py logs /absolute/path/to/project
./oc.py connect /absolute/path/to/project
```

`connect` prints the URL, username, and password. Add that server in Desktop
and open `/workspace/<project-name>`. Different projects use separate automatically assigned
localhost ports. Use `--port 4096` for a stable port:

```sh
./oc.py up /absolute/path/to/project --port 4096
./oc.py shell /absolute/path/to/project
./oc.py stop /absolute/path/to/project
./oc.py remove /absolute/path/to/project
```

`up` replaces the project's previous container, interrupting active sessions.
The named home volume survives replacement and removal. `stop` preserves the
container too. Reusing the same project path reuses its home and credentials.
Moving a project creates a new identity. Volumes require separate manual deletion.

For another release, specify its image when starting:

```sh
./build.sh 2.2.4
./oc.py up /absolute/path/to/project --image localhost/opencode-dev:2.2.4
```

## Additional workspaces

```sh
./oc.py up projects/P -w clones/Q -w libraries/R
```

The main project mounts at `/workspace/P`, which is also the working directory.
Additional directories mount at `/workspace/Q` and `/workspace/R`. All are
writable. Repeat `--workspace` or `-w` for each sibling. Directory names must
be unique, including the main project name. Symlinks resolve before naming.

Pass the complete workspace list each time you run `up`; omitted mounts are
removed when the container is replaced. Container identity and its home volume
depend only on the main project's host path. Other lifecycle commands need
only that path. Existing containers retain their layout until recreated.

## Conversation storage

Conversations and provider credentials live in the project's named home volume,
under `~/.local/share/opencode`, including `opencode.db`. They are separate from
the read-only host configuration. The named volume lives in Podman's storage
inside its VM on macOS; it survives container replacement and removal.
Deleting the volume or VM deletes that data unless backed up.

Project paths are part of session context. Sessions previously created for
`/workspace` remain in the database, but changing the project path to
`/workspace/<project-name>` may change which sessions appear for that project.

## Mounts and settings

| Host source | Container destination | Access |
| --- | --- | --- |
| Selected project | `/workspace/<project-name>` | Read/write |
| Additional workspaces | `/workspace/<directory-name>` | Read/write |
| `~/.config/opencode` | Same absolute path | Read-only |
| `~/.config/agents` | Same absolute path | Read-only |
| Per-project named home volume | Host home path | Read/write |

The container uses your host home path as `HOME`, backed by a named volume.
Your actual host home is never mounted. Matching paths preserve absolute
symlinks between the two config directories. Links elsewhere need explicit
mounts; other host files are deliberately unavailable.

The image loads `~/.config/agents/AGENTS.md` through a system `instructions`
entry. Other `AGENTS*.md` files remain available for referenced instructions;
they are not all injected into every session.

Set `OPENCODE_HOST_CONFIG` to mount an alternative host config directory.
Settings containing other host paths or macOS commands need container-specific
values. The writable home keeps provider logins and session data per project;
existing host provider credentials are not imported. Configure providers through
the connected client. Read-only config prevents UI edits and may prevent plugins
that install dependencies beside their configuration. Bake those dependencies
into the image or use a dedicated container config directory.

Server passwords live outside the project under
`~/.local/state/opencode-podman`, with private permissions. Override that parent
with `OPENCODE_HOST_STATE`. `connect` deliberately prints the password. Container
environment inspection also exposes it to your host account.

## Isolation

The launcher requires rootless execution, maps your rootless account to UID
1000, drops capabilities, prevents privilege escalation, and makes the image
filesystem read-only. Project files, the container home, and temporary storage
remain writable. Defaults limit each container to four CPUs, 4 GiB RAM, and
512 processes. Podman's default seccomp policy remains enabled.

The server listens on all container interfaces; only localhost is published.
Outbound network access remains available for providers and dependencies.
Containers may still reach host services and other containers over networking.
Host credentials, SSH agents, and container sockets are not forwarded.

The project mount exposes its files, including `.git` and project secrets.
A separate clone provides stronger separation. Git worktrees whose `.git` points
outside the mount need a different layout. Linux SELinux hosts may require
appropriate bind-mount labels; these scripts do not relabel your shared configs.

## Sources

- [Official installation and images](https://opencode.ai/docs/)
- [Server and client connections](https://opencode.ai/docs/cli/web)
- [Configuration](https://opencode.ai/docs/config)
- [Instruction files](https://opencode.ai/docs/instructions/)
- [Podman runtime options](https://docs.podman.io/en/stable/markdown/podman-run.1.html)
