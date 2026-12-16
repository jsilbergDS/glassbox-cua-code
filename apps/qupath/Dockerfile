# QuPath desktop app in an X display (Xvfb), driven like the browser image: screenshots + xdotool.
# QuPath's Linux release bundles its own Java
# runtime, JavaFX and OpenSlide, so the image only needs X, GTK and fonts.
FROM ubuntu:24.04
ARG QUPATH_VERSION=0.7.0
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      ca-certificates curl xz-utils xvfb xdotool x11-apps x11-utils imagemagick openbox \
      libgtk-3-0 libgl1 libglx-mesa0 libxtst6 libxxf86vm1 libasound2t64 fonts-dejavu-core \
      procps unzip wmctrl \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/qp.tar.xz \
      "https://github.com/qupath/qupath/releases/download/v${QUPATH_VERSION}/QuPath-v${QUPATH_VERSION}-Linux.tar.xz" \
    && mkdir -p /opt && tar -xJf /tmp/qp.tar.xz -C /opt && rm /tmp/qp.tar.xz \
    && b="$(ls -d /opt/QuPath*/QuPath/bin/QuPath /opt/QuPath/bin/QuPath 2>/dev/null | head -1)" \
    && ln -s "$(dirname "$(dirname "$b")")" /opt/qupath && ls /opt/qupath/bin
# (0.5.1 unpacks to /opt/QuPath-v0.5.1/QuPath, 0.7.0 to /opt/QuPath; /opt/qupath points at the one holding bin/QuPath)
# Base is Ubuntu, not Debian: OpenSlide's bundled libopenslide.so carries libjpeg-turbo with
# the libjpeg 8 ABI and exports its jpeg_* symbols. GTK's gdk-pixbuf loads the system libjpeg
# first; on Debian that is libjpeg62, so OpenSlide's calls bind to it and every slide fails with
# "Wrong JPEG library version: library is 62, caller expects 80". Ubuntu ships libjpeg8.
RUN (userdel -r ubuntu 2>/dev/null || true) && useradd -m -u 1000 agent \
    && chown -R agent:agent "$(readlink -f /opt/qupath)"
# (start-qupath.sh keeps a copy of the release jars in lib/app.orig and overlays rebuilt ones; the 0.7.0 archive
#  unpacks root-owned, unlike 0.5.1's, so the app user must own the QuPath tree)
COPY start-qupath.sh /usr/local/bin/start-qupath.sh
ENV WIDTH=1280 HEIGHT=800 DISPLAY=:0
USER agent
ENTRYPOINT ["/usr/local/bin/start-qupath.sh"]
