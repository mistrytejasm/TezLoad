# Ubuntu for building and testing TezLoad. The oldest supported version, so the result also runs on
# newer ones. See "Ubuntu" in the README.
FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers \
    UV_PYTHON_INSTALL_DIR=/opt/python UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl xz-utils unzip binutils file openssl procps rsync lintian desktop-file-utils \
      xvfb xauth openbox dbus dbus-x11 gnome-keyring libsecret-tools xdg-utils \
      libgl1 libegl1 libfontconfig1 libdbus-1-3 libglib2.0-0 libxkbcommon0 libxkbcommon-x11-0 \
      libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
      libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libx11-xcb1 fonts-noto-core fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY pyproject.toml /tmp/deps/pyproject.toml
RUN uv venv -q --python 3.12 /opt/venv
RUN cd /tmp/deps && uv pip install -q --no-cache --python /opt/venv/bin/python -r pyproject.toml --group dev
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 dpkg-dev x11-utils libglib2.0-bin \
    && /opt/venv/bin/python -m playwright install --with-deps chromium && rm -rf /var/lib/apt/lists/*
ENV PATH=/opt/venv/bin:$PATH
RUN useradd -m tester
WORKDIR /work
