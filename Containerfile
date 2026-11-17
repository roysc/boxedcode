FROM node:24-bookworm-slim
ARG OPENCODE_VERSION=2.2.5
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates curl git openssh-client python3 ripgrep tini \
    && rm -rf /var/lib/apt/lists/*
RUN npm install --global "@opencode/cli@${OPENCODE_VERSION}" \
    && opencode --version
RUN mkdir -p /etc/opencode && printf '%s\n' \
    '{"instructions":["~/.config/agents/AGENTS.md","/workspace/AGENTS.md"]}' \
    > /etc/opencode/opencode.json
USER node
WORKDIR /workspace
ENTRYPOINT ["/usr/bin/tini", "--", "opencode"]
CMD ["serve", "--hostname", "0.0.0.0", "--port", "4096"]
