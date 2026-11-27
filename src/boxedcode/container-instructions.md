# Container environment

You are running inside a rootless Podman container, not on the host.

- The workspace is `/workspace/<project>`; sibling workspaces are under `/workspace`.
- Project directories are writable. The image filesystem is read-only; `/tmp` is a writable tmpfs.
- `$HOME` is the host home path, but only the OpenCode config dirs and this project's home volume exist there. Host dotfiles, macOS tools, and absolute host paths are unavailable.
- Use relative paths. Do not assume host credentials, SSH agents, or container sockets.
- Config mounts are read-only; install dependencies into the image or the writable home.
- Sessions and provider credentials persist in host-mounted per-project storage, not in the project.
- Outbound network is available; only localhost is published from the container.
- Git worktrees whose `.git` points outside the mount may not work.
