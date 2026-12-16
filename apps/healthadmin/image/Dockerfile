# Runtime for the HealthAdminBench portals (Next.js 16): Node 20 plus curl (health checks).
FROM node:20.18.1-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
ENV NEXT_TELEMETRY_DISABLED=1
