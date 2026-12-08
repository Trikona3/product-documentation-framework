FROM node:22.19.0-bookworm-slim@sha256:4a4884e8a44826194dff92ba316264f392056cbe243dcc9fd3551e71cea02b90
RUN apt-get update && apt-get install -y --no-install-recommends python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY opencode-plugin-package.json /opt/opencode-plugin/package.json
COPY opencode-plugin-package-lock.json /opt/opencode-plugin/package-lock.json
RUN npm ci --prefix /opt/opencode-plugin --omit=dev --ignore-scripts --no-audit --no-fund \
    && test "$(node -p "require('/opt/opencode-plugin/node_modules/oc-codex-multi-auth/package.json').version")" = "6.34.1"
COPY --chmod=755 opencode /usr/local/bin/opencode
COPY opencode_container.py /usr/local/lib/opencode_container.py
ENTRYPOINT ["python3", "/usr/local/lib/opencode_container.py"]
