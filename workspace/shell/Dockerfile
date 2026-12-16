# Agent shell: runs with network_mode: none, so it reaches nothing.
# Source is mounted at /src (read-write). Tools are for
# reading, editing and offline checks (linters, unit tests); none can reach the app.
# No app image is used here: those carry DB credentials in their environment.
FROM debian:bookworm-slim@sha256:7c7b2c966bc9ee8cedfeef67e0e279108992c77681fa595db4a9d65c06ccc587

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      bash coreutils findutils diffutils patch file less procps \
      grep sed gawk ripgrep git nano vim-tiny \
      python3 php-cli nodejs \
 && rm -rf /var/lib/apt/lists/*

# uid 1000 matches the owner of the episode source tree, so gui_rw can write it.
RUN useradd --create-home --uid 1000 agent
USER agent
WORKDIR /src
ENTRYPOINT ["sleep", "infinity"]
