FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
COPY --chmod=755 opencode /usr/local/bin/opencode
COPY opencode_container.py /usr/local/lib/opencode_container.py
ENTRYPOINT ["python3", "/usr/local/lib/opencode_container.py"]
