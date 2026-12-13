# Rom Cleanup Workbench in a Docker container, for example on a Synology NAS (Merkliste 99).
#
# The terminal version runs in the container and sees only the folders it is given (workbench-docker.sh
# mounts them under their own paths). The program lies in the image; its settings and
# redundanz_config.json are kept in /config, a folder of the NAS.
#
# Build in this folder:   sudo docker build -t rom-cleanup-workbench .
# Start:                  sudo sh workbench-docker.sh /volume1/…/Collection

FROM python:3.12-slim

# Textual for the terminal version; Pillow turns JPG pictures into PNG for Anbernic Linux and Onion.
RUN pip install --no-cache-dir textual==8.2.8 pillow

ENV PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LANG=C.UTF-8 \
    TERM=xterm-256color \
    ROM_CLEANUP_WORKBENCH_CONFIG=/config \
    HOME=/config

COPY . /app
# Files copied onto a Synology share often may be read by their owner only (ACLs). The container runs
# with the ID of the user who starts it, so everybody gets read access to the program.
# Writable for any user, in case the container starts without a folder of its own for /config.
RUN chmod -R a+rX /app && mkdir -p /config && chmod 777 /config

WORKDIR /app
ENTRYPOINT ["python", "/app/rom_cleanup_workbench.py", "--tui"]
