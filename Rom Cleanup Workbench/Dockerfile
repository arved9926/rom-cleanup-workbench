# Rom Cleanup Workbench in a Docker container, for example on a Synology NAS (Merkliste 99, 189).
#
# The terminal version runs in the container and sees only the folders it is given (workbench-docker.sh
# mounts them under their own paths). The program lies in the image; its settings and
# redundanz_config.json are kept in /config, a folder of the NAS.
#
# Ready made:             ghcr.io/arved9926/rom-cleanup-workbench:<version>
# Build in this folder:   sh rebuild-container.sh    (without access to ScreenScraper)

FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS access
# The access to ScreenScraper comes as a secret file of the build and never as an argument, which would stay
# readable in the history of the image. Only the finished module leaves this stage.
ARG REQUIRE_ACCESS=0
COPY installer/developer_access.py /build/
RUN --mount=type=secret,id=screenscraper \
    set -eu; mkdir /out; cd /build; \
    if [ -s /run/secrets/screenscraper ]; then \
        ROM_CLEANUP_WORKBENCH_SCREENSCRAPER=/run/secrets/screenscraper \
            python -c "import developer_access; developer_access.module('/build')"; \
        mv /build/access/workbench_access.py /out/; \
    elif [ "$REQUIRE_ACCESS" = 1 ]; then \
        echo "The access to ScreenScraper is missing: no release without it" >&2; exit 1; \
    else \
        echo "Built without access to ScreenScraper"; \
    fi

FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0
# tmux keeps the program alive when the connection breaks (container/workbench).
RUN apt-get update && apt-get install -y --no-install-recommends tmux && rm -rf /var/lib/apt/lists/*
# Textual for the terminal version; Pillow turns JPG pictures into PNG for Anbernic Linux and Onion.
RUN pip install --no-cache-dir textual==8.2.8 pillow==13.0.0

# ROM_CLEANUP_WORKBENCH_CONTAINER: the program then refuses targets outside the folders it was given.
ENV PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LANG=C.UTF-8 \
    TERM=xterm-256color \
    ROM_CLEANUP_WORKBENCH_CONTAINER=1 \
    ROM_CLEANUP_WORKBENCH_CONFIG=/config \
    HOME=/config

# LICENSE and build.txt lie here only when the release is built (release.yml puts them there): hence the *.
COPY *.py icon.png LICENSE* build.txt* /app/
COPY fonts /app/fonts
COPY container /app/container
COPY --from=access /out/ /app/
# Files copied onto a Synology share often may be read by their owner only (ACLs). The container runs
# with the ID of the user who starts it, so everybody gets read access to the program.
# Writable for any user, in case the container starts without a folder of its own for /config.
RUN chmod -R a+rX /app && chmod 755 /app/container/entry /app/container/workbench \
    && ln -s /app/container/workbench /usr/local/bin/workbench \
    && mkdir -p /config && chmod 777 /config

LABEL org.opencontainers.image.title="Rom Cleanup Workbench" \
      org.opencontainers.image.source="https://github.com/arved9926/rom-cleanup-workbench" \
      org.opencontainers.image.licenses="GPL-3.0-or-later"

WORKDIR /app
ENTRYPOINT ["/app/container/entry"]
