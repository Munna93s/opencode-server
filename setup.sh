#!/usr/bin/env bash
# =============================================================================
# setup.sh — reproduce the toolchain captured from the OpenCode cloud server
# Generated : 2026-11-19 22:25:48
# Source    : /home/runner/work/opencode-server/opencode-server
# Contents  : apt packages, pip packages, npm globals, pipx tools, OpenCode skills, OpenCut editors, Ollama (built from source)
# Usage     : bash setup.sh            (run as root, or via sudo)
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

# `bash setup.sh --with-dubbing` is the shorthand for WITH_DUBBING=1.
for _arg in "$@"; do
  [ "$_arg" = "--with-dubbing" ] && export WITH_DUBBING=1
done
unset _arg

# --- Essential bootstrap (always runs) ---
# Full heavy restore below is intentionally skipped on CI/server boot to avoid
# long apt/pip installs. But config, skills, watchers, and permissions MUST be
# present or OpenCode runs become unstable ("run stopped with an error",
# service.json EACCES, missing image recovery, etc.).
mkdir -p "$HOME/.config/opencode" "$HOME/.local/bin" "$HOME/image-inbox" /tmp/opencode/inbox /tmp/opencode
if [ "$(id -u)" -eq 0 ]; then
  true
elif command -v sudo >/dev/null 2>&1; then
  sudo -n chown -R "$(id -u):$(id -g)" "$HOME/.config/opencode" 2>/dev/null || true
fi
chown -R "$(id -u):$(id -g)" "$HOME/.config/opencode" 2>/dev/null || true
chmod -R u+rwX "$HOME/.config/opencode" 2>/dev/null || true

if [ -f "$SCRIPT_DIR/config/opencode.json" ]; then
  cp "$SCRIPT_DIR/config/opencode.json" "$HOME/.config/opencode/opencode.json"
fi
if [ -f "$SCRIPT_DIR/config/rate-limit-fallback.json" ]; then
  cp "$SCRIPT_DIR/config/rate-limit-fallback.json" "$HOME/.config/opencode/rate-limit-fallback.json"
fi

mkdir -p "$HOME/.config/opencode/skill" "$HOME/.config/opencode/tools" "$HOME/.config/opencode/scripts"
if [ -d "$SCRIPT_DIR/skills" ]; then cp -a "$SCRIPT_DIR/skills/." "$HOME/.config/opencode/skill/"; fi
if [ -d "$SCRIPT_DIR/tools" ]; then cp -a "$SCRIPT_DIR/tools/." "$HOME/.config/opencode/tools/"; fi
if [ -d "$SCRIPT_DIR/scripts" ]; then cp -a "$SCRIPT_DIR/scripts/." "$HOME/.config/opencode/scripts/"; fi

# Essential aliases/watchers for image recovery and stability.
[ -f "$SCRIPT_DIR/skills/image-vision/see.sh" ] && chmod +x "$SCRIPT_DIR/skills/image-vision/see.sh" && ln -sf "$SCRIPT_DIR/skills/image-vision/see.sh" "$HOME/.local/bin/see"
[ -f "$SCRIPT_DIR/skills/image-vision/vision.sh" ] && chmod +x "$SCRIPT_DIR/skills/image-vision/vision.sh"
[ -f "$SCRIPT_DIR/skills/image-vision/auto-vision-watch.sh" ] && chmod +x "$SCRIPT_DIR/skills/image-vision/auto-vision-watch.sh"
[ -f "$SCRIPT_DIR/skills/image-vision/upload_server.py" ] && chmod +x "$SCRIPT_DIR/skills/image-vision/upload_server.py" && ln -sf "$SCRIPT_DIR/skills/image-vision/upload_server.py" "$HOME/.local/bin/image-upload"
[ -f "$SCRIPT_DIR/scripts/extract-session-images.py" ] && chmod +x "$SCRIPT_DIR/scripts/extract-session-images.py" && ln -sf "$SCRIPT_DIR/scripts/extract-session-images.py" "$HOME/.local/bin/image-attach"
[ -f "$SCRIPT_DIR/scripts/image-attachment-watch.sh" ] && chmod +x "$SCRIPT_DIR/scripts/image-attachment-watch.sh"
[ -f "$SCRIPT_DIR/scripts/image-recover.sh" ] && chmod +x "$SCRIPT_DIR/scripts/image-recover.sh" && ln -sf "$SCRIPT_DIR/scripts/image-recover.sh" "$HOME/.local/bin/image-recover" && ln -sf "$SCRIPT_DIR/scripts/image-recover.sh" "$HOME/.local/bin/cannot-read-image-fix"
[ -f "$SCRIPT_DIR/scripts/opencode-watchdog.sh" ] && chmod +x "$SCRIPT_DIR/scripts/opencode-watchdog.sh"
[ -f "$SCRIPT_DIR/scripts/start-opencode-with-tunnel.sh" ] && chmod +x "$SCRIPT_DIR/scripts/start-opencode-with-tunnel.sh"

# Start/restart lightweight watchers (idempotent).
pgrep -f "image-attachment-watch.sh" >/dev/null 2>&1 || { [ -x "$SCRIPT_DIR/scripts/image-attachment-watch.sh" ] && nohup "$SCRIPT_DIR/scripts/image-attachment-watch.sh" >> /tmp/opencode/image-attachment-watch.log 2>&1 & }
pgrep -f "auto-vision-watch.sh" >/dev/null 2>&1 || { [ -x "$SCRIPT_DIR/skills/image-vision/auto-vision-watch.sh" ] && nohup "$SCRIPT_DIR/skills/image-vision/auto-vision-watch.sh" >> /tmp/opencode/image-vision-watch.log 2>&1 & }
pgrep -f "image-vision/upload_server.py|skills/image-vision/upload_server.py" >/dev/null 2>&1 || { [ -f "$SCRIPT_DIR/skills/image-vision/upload_server.py" ] && VISION_UPLOAD_DIR=/tmp/opencode/inbox nohup python3 "$SCRIPT_DIR/skills/image-vision/upload_server.py" >> /tmp/opencode/image-upload.log 2>&1 & }

# Start watchdog loop if opencode server is expected on this host.
if [ -x "$SCRIPT_DIR/scripts/opencode-watchdog.sh" ] && ! pgrep -f "scripts/opencode-watchdog.sh" >/dev/null 2>&1; then
  nohup "$SCRIPT_DIR/scripts/opencode-watchdog.sh" >> /tmp/opencode/watchdog.log 2>&1 &
fi
"$SCRIPT_DIR/scripts/opencode-watchdog.sh" protect 2>/dev/null || true

# --- Hindi dubbing app (app/ + skills/hindi-dubber) ---
# The command alias is always installed. The ~5 GB models + isolated venv are
# only downloaded when explicitly requested:
#   WITH_DUBBING=1 bash setup.sh
# Then: hindi-dub start --tunnel
chmod +x "$SCRIPT_DIR/scripts/hindi_dub.sh" "$SCRIPT_DIR/scripts/install_dubbing.sh" 2>/dev/null || true
ln -sf "$SCRIPT_DIR/scripts/hindi_dub.sh" "$HOME/.local/bin/hindi-dub" 2>/dev/null || true
if [ "${WITH_DUBBING:-0}" = "1" ]; then
  _dub_args="--with-models"
  [ "${WITH_CHATTERBOX:-0}" = "1" ] && _dub_args="$_dub_args --with-chatterbox"
  bash "$SCRIPT_DIR/scripts/install_dubbing.sh" $_dub_args \
    || echo "WARNING: hindi dubbing install failed" >&2
fi

# Once installed, the dubber comes back on its own after every server restart.
# A healthy instance is left alone so a running job is never interrupted.
if [ -x "$SCRIPT_DIR/venvs/dubbing/bin/python" ]; then
  if ! curl -fsS --max-time 5 "http://127.0.0.1:${DUB_APP_PORT:-8410}/api/health" >/dev/null 2>&1; then
    mkdir -p /tmp/opencode
    echo "==> starting Hindi dubber (hindi-dub start --tunnel)"
    setsid nohup env -u RUNNER_TRACKING_ID \
      bash "$SCRIPT_DIR/scripts/hindi_dub.sh" start --tunnel \
      >> /tmp/opencode/hindi_dub-boot.log 2>&1 &
  fi
fi

# --- Cinematic Skill (Moh4696/cinematic-skill, MIT; vendored into ./skills/cinematic-film) ---
# Code-drawn narrated films: Skia renders every frame, so it runs on a CPU-only box.
# Needs skia-python + numpy/pillow/scipy (user site, so plain `python3 scripts/...` works),
# the EGL/GL libs Skia links against, and espeak-ng for the free scratch voice.
# Source/attribution: templates/cinematic-skill.md
if [ ! -f "$HOME/.config/opencode/skill/cinematic-film/scripts/engine.py" ]; then
  echo "WARNING: cinematic-film skill not found under skills/" >&2
else
  _cine_py=0
  python3 -c 'import skia, numpy, PIL, scipy' >/dev/null 2>&1 || _cine_py=1
  if [ "$_cine_py" = "1" ]; then
    echo "==> cinematic-film: installing skia-python + numpy/pillow/scipy"
    python3 -m pip install --user --quiet --disable-pip-version-check \
      "skia-python>=87.6" "numpy>=1.24" "pillow>=10" "scipy>=1.10" \
      || echo "WARNING: cinematic-film python deps failed; run its scripts/check_setup.py" >&2
  fi
  _cine_libs=0
  for _lib in /usr/lib/x86_64-linux-gnu/libEGL.so.1 /usr/lib/x86_64-linux-gnu/libGL.so.1; do
    [ -e "$_lib" ] || _cine_libs=1
  done
  command -v espeak-ng >/dev/null 2>&1 || _cine_libs=1
  if [ "$_cine_libs" = "1" ]; then
    echo "==> cinematic-film: installing libegl1/libgl1/espeak-ng"
    sudo apt-get update -qq >/dev/null 2>&1 || true
    sudo apt-get install -y -qq libegl1 libgl1 libglvnd0 espeak-ng >/dev/null 2>&1 \
      || echo "WARNING: cinematic-film system libs failed (skia import may break)" >&2
  fi
  python3 -c 'import skia, numpy, PIL, scipy; print("    cinematic-film ready: skia", skia.__version__)' \
    || echo "WARNING: cinematic-film self-check failed; run scripts/check_setup.py" >&2
fi

# --- LTX-2 (Lightricks/LTX-2, open weights; code only) ---
# 22B audio+video DiT. The repo is cloned for its CLI/docs/prompts, but inference
# needs an NVIDIA GPU (24 GB+ VRAM) and ~66 GiB of gated Hugging Face weights —
# impossible on this CPU-only runner. Skill: skills/ltx-2. Attribution: templates/ltx-2.md
if [ "${WITH_LTX2:-1}" = "1" ] && [ ! -d "$HOME/LTX-2" ]; then
  echo "==> LTX-2: cloning repo to ~/LTX-2 (code only, no weights)"
  git clone --depth 1 --quiet https://github.com/Lightricks/LTX-2.git "$HOME/LTX-2" \
    || echo "WARNING: LTX-2 clone failed; skills/ltx-2 still documents the commands" >&2
fi

echo "==> Essential OpenCode bootstrap complete (config/skills/watchers/permissions)."
# Skip heavy full restore in ephemeral CI/server boot; essentials above are enough.
exit 0

SUDO=""
SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi

echo "==> [1/8] apt: updating package index"
$SUDO apt-get update -y

echo "==> [2/8] apt: installing 245 manually-installed packages"
if ! $SUDO apt-get install -y --no-install-recommends \
  7zip \
  7zip-rar \
  acl \
  ant \
  ant-optional \
  apache2 \
  apt \
  apt-transport-https \
  aria2 \
  autoconf \
  automake \
  azure-cli \
  azure-vm-utils \
  bash \
  bind9-dnsutils \
  binutils \
  bison \
  brotli \
  buildah \
  bzip2 \
  ca-certificates \
  cifs-utils \
  clang-20 \
  clang-21 \
  clang-22 \
  clang-format-20 \
  clang-format-21 \
  clang-format-22 \
  clang-tidy-20 \
  clang-tidy-21 \
  clang-tidy-22 \
  cloud-guest-utils \
  cloud-init \
  cloud-init-base \
  containerd.io \
  coreutils \
  curl \
  dash \
  dbus \
  diffutils \
  docker-ce \
  docker-ce-cli \
  dpkg \
  dpkg-dev \
  eatmydata \
  efibootmgr \
  fakeroot \
  fdisk \
  ffmpeg \
  file \
  findutils \
  firefox \
  flex \
  fonts-noto-color-emoji \
  ftp \
  g++ \
  g++-13 \
  g++-14 \
  g++-15 \
  gcc \
  gdisk \
  gfortran \
  gfortran-13 \
  gfortran-14 \
  gfortran-15 \
  gh \
  git-ftp \
  git-lfs \
  gnupg \
  gnupg2 \
  google-chrome-stable \
  google-cloud-cli \
  grep \
  grub-pc \
  gzip \
  hostname \
  init \
  iproute2 \
  iputils-ping \
  jq \
  keyutils \
  kubectl \
  libc6 \
  libcrypt-dev \
  libeatmydata1 \
  libgcc-s1 \
  libgmp-dev \
  libgssapi-krb5-2 \
  libicu-dev \
  libicu78 \
  libjitterentropy3-dev \
  libjs-sphinxdoc \
  liblttng-ust1t64 \
  liblz4-dev \
  libmysqlclient-dev \
  libnss3-tools \
  libpq-dev \
  libsqlite3-dev \
  libssl-dev \
  libssl3t64 \
  libstdc++6 \
  libtool \
  libtss2-esys-3.0.2-0t64 \
  libtss2-mu-4.0.1-0t64 \
  libtss2-rc0t64 \
  libwrap0 \
  libxtst6 \
  libyaml-dev \
  linux-azure \
  linux-base \
  lld-20 \
  lld-21 \
  lld-22 \
  lldb-21 \
  locales \
  lsb-release \
  lsscsi \
  lz4 \
  m4 \
  make \
  microsoft-edge-stable \
  mysql-client \
  mysql-server \
  ncurses-base \
  ncurses-bin \
  ncurses-term \
  net-tools \
  nftables \
  nginx \
  nvme-cli \
  openssh-client \
  openssh-server \
  openssh-sftp-server \
  openssl \
  packages-microsoft-prod \
  parallel \
  patchelf \
  php-pear \
  php8.5 \
  php8.5-amqp \
  php8.5-apcu \
  php8.5-bcmath \
  php8.5-bz2 \
  php8.5-cgi \
  php8.5-cli \
  php8.5-common \
  php8.5-curl \
  php8.5-dba \
  php8.5-dev \
  php8.5-enchant \
  php8.5-fpm \
  php8.5-gd \
  php8.5-gmp \
  php8.5-igbinary \
  php8.5-imagick \
  php8.5-interbase \
  php8.5-intl \
  php8.5-ldap \
  php8.5-mbstring \
  php8.5-memcache \
  php8.5-memcached \
  php8.5-mongodb \
  php8.5-mysql \
  php8.5-odbc \
  php8.5-pcov \
  php8.5-pgsql \
  php8.5-phpdbg \
  php8.5-pspell \
  php8.5-readline \
  php8.5-redis \
  php8.5-snmp \
  php8.5-soap \
  php8.5-sqlite3 \
  php8.5-sybase \
  php8.5-tidy \
  php8.5-xdebug \
  php8.5-xml \
  php8.5-xsl \
  php8.5-yaml \
  php8.5-zip \
  php8.5-zmq \
  pigz \
  pkg-config \
  podman \
  pollinate \
  postgresql-18 \
  python-babel-localedata \
  python-is-python3 \
  python3 \
  python3-babel \
  python3-dev \
  python3-jinja2 \
  python3-json-pointer \
  python3-jsonpatch \
  python3-jsonschema \
  python3-jsonschema-specifications \
  python3-markupsafe \
  python3-passlib \
  python3-pip \
  python3-referencing \
  python3-rpds-py \
  python3-serial \
  python3-venv \
  rpm \
  rsync \
  ruby-full \
  session-manager-plugin \
  shellcheck \
  shim-signed \
  skopeo \
  snmp \
  software-properties-common \
  sqlite3 \
  ssh \
  ssh-import-id \
  sshpass \
  sudo \
  swig \
  sysstat \
  systemd-coredump \
  tar \
  telnet \
  temurin-11-jdk \
  temurin-17-jdk \
  temurin-21-jdk \
  temurin-25-jdk \
  tesseract-ocr \
  tesseract-ocr-eng \
  tesseract-ocr-hin \
  texinfo \
  time \
  tk \
  tree \
  tzdata \
  ubuntu-minimal \
  ubuntu-server \
  ubuntu-standard \
  unzip \
  upx-ucl \
  util-linux \
  walinuxagent \
  wget \
  xvfb \
  xz-utils \
  zip \
  zlib1g \
  zlib1g-dev \
  zsync
then
  echo "WARNING: full apt set failed (external repos may be missing); installing essential subset." >&2
  $SUDO apt-get install -y --no-install-recommends \
    python3-pip python3-venv ffmpeg git git-lfs gh curl wget jq unzip zip \
    aria2 rsync parallel shellcheck tree tesseract-ocr tesseract-ocr-eng \
    tesseract-ocr-hin || echo "WARN: essential apt install failed" >&2
fi

echo "==> [3/8] pip: installing 98 Python packages"
if ! python3 -m pip install --break-system-packages -r "$SCRIPT_DIR/requirements.txt"; then
  echo "WARNING: some pip packages failed to build (OS-provided ones are covered by apt)." >&2
fi

echo "==> [4/8] npm/pipx: installing global JS tools and Python CLI tools"
if ! npm install -g \
  @bazel/bazelisk@v1.28.1 \
  @opencode/cli@2.3.2 \
  bun@1.4.5 \
  cloudflared@0.7.3 \
  corepack@0.36.0 \
  n@11.0.0 \
  npm@11.19.1 \
  yarn@1.22.22
then
  echo "WARNING: npm global install failed; workflow fallback will retry essentials." >&2
fi

# Hypit video CLI (@hypit/hypit, installed 2026-12-07): the executable companion
# to skills/hypit. It is NOT needed to read the skill, only to render a project.
# Two deps ship native install scripts (koffi, esbuild), so allow exactly those
# two instead of enabling all install scripts. Idempotent; skip if already there.
if setup_hypit_installed=$(command -v hypit 2>/dev/null) && [ -n "$setup_hypit_installed" ]; then
  echo "    hypit CLI already installed: $(hypit version 2>/dev/null | head -1)"
elif ! npm install -g --allow-scripts=koffi,esbuild @hypit/hypit; then
  echo "WARNING: hypit CLI install failed; skills/hypit still works and can retry on first use." >&2
fi

# OpenCode V2 auto-fallback plugin: default free model -> other free models on
# 429 / rate-limit errors, then back to the default after the 3600s cooldown.
# `plugin add` is idempotent; OpenCode also auto-installs configured plugins.
if command -v opencode >/dev/null 2>&1; then
  opencode plugin add '@azumag/opencode-rate-limit-fallback@2.1.1' >/dev/null 2>&1 \
    || echo "WARNING: fallback plugin install failed; OpenCode will retry on startup." >&2
fi
# Sanitized config backups (keys are env references only; real keys come from
# GitHub Secrets / ~/.config/opencode/.env.local, never from this repository).
if [ -d "$SCRIPT_DIR/config" ]; then
  mkdir -p "$HOME/.config/opencode"
  cp "$SCRIPT_DIR/config/opencode.json" "$HOME/.config/opencode/opencode.json"
  cp "$SCRIPT_DIR/config/rate-limit-fallback.json" "$HOME/.config/opencode/rate-limit-fallback.json"
  # Kilo Code free gateway models (kilo/*) are declared in config/opencode.json.
  # Opt-in only via /model — the default stays opencode/big-pickle. No API key
  # is needed; free gateways may log prompts, so avoid confidential data.
fi

if ! command -v pipx >/dev/null 2>&1; then
  python3 -m pip install --break-system-packages pipx
  pipx ensurepath || true
fi
pipx install --force ansible-core==2.22.0 2>/dev/null || echo "WARN: pipx install ansible-core failed" >&2
pipx install --force yamllint==1.38.0 2>/dev/null || echo "WARN: pipx install yamllint failed" >&2

# Free creator/SEO research CLI tools (YouTube transcripts, Instagram/public media research)
if [ -x "$SCRIPT_DIR/scripts/install-creator-tools.sh" ]; then
  bash "$SCRIPT_DIR/scripts/install-creator-tools.sh" || echo "WARN: creator tools install failed" >&2
else
  python3 -m pip install --break-system-packages --upgrade youtube-transcript-api instaloader gallery-dl edge-tts >/dev/null 2>&1     || echo "WARN: creator tools pip install failed" >&2
fi

echo "==> Remotion: React video framework (npm project)"
# Remotion starter project lives in ./remotion-starter (committed sans node_modules).
# npm install recreates node_modules so `npm start` / `npm build` work out of the box.
REMOTION_DIR="$SCRIPT_DIR/remotion-starter"
if [ -d "$REMOTION_DIR" ] && [ -f "$REMOTION_DIR/package.json" ]; then
  (
    cd "$REMOTION_DIR"
    npm install --no-audit --no-fund 2>/dev/null \
      || echo "WARNING: Remotion npm install failed" >&2
  )
  echo "    remotion-starter ready: cd remotion-starter && npm start"
else
  echo "WARNING: remotion-starter directory not found" >&2
fi

echo "==> dramabox-dl: Dramabox episode downloader (tools/dramabox)"
# Node wrapper around @zhadev/dramabox. node_modules is reinstalled here (gitignored).
DRAMABOX_DIR="$SCRIPT_DIR/tools/dramabox"
if [ -f "$DRAMABOX_DIR/package.json" ]; then
  ( cd "$DRAMABOX_DIR" && npm install --no-audit --no-fund >/dev/null 2>&1 ) \
    || echo "WARNING: dramabox-dl npm install failed" >&2
  echo "    dramabox-dl ready: scripts/dramabox <link|bookId|title>  (self-test: scripts/dramabox --selftest)"
else
  echo "WARNING: tools/dramabox/package.json not found" >&2
fi

echo "==> bgutil POT provider: YouTube PO tokens for yt-dlp (tools/bgutil-pot)"
# yt-dlp plugin is a pip package (requirements.txt); the provider is a Node HTTP
# server on 127.0.0.1:4416 that mints PO tokens. First run does npm ci + tsc.
# A PO token does NOT bypass an IP-level bot check — cookies are still needed on
# datacenter IPs. See templates/youtube-download-stack.md.
if [ -x "$SCRIPT_DIR/scripts/bgutil-pot.sh" ]; then
  "$SCRIPT_DIR/scripts/bgutil-pot.sh" start 2>&1 | sed 's/^/    /' \
    || echo "WARNING: bgutil-pot failed to start; rerun scripts/bgutil-pot.sh start" >&2
else
  echo "WARNING: scripts/bgutil-pot.sh missing" >&2
fi

echo "==> ArtCraft headless CLIs: FilmCraft, EffectCraft, PhotoCraft (video/graphics/photo)"
# Pure-Rust editors whose full engine runs without a display: hundreds of
# commands each, an MCP server, and real H.264/H.265 export. Only the *-cli
# binaries are installed (~330 MB total, outside the repo) — the GUI apps are
# skipped. Set ARTCRAFT_INSTALL=0 to skip at boot; `scripts/artcraft.sh install`
# does it on demand. Pinned versions; no API key, no display needed.
if [ "${ARTCRAFT_INSTALL:-1}" = "0" ]; then
  echo "    skipped (ARTCRAFT_INSTALL=0)"
elif [ -x "$SCRIPT_DIR/scripts/artcraft.sh" ]; then
  "$SCRIPT_DIR/scripts/artcraft.sh" install 2>&1 | sed 's/^/    /' \
    || echo "WARNING: ArtCraft CLI install failed; rerun scripts/artcraft.sh install" >&2
else
  echo "WARNING: scripts/artcraft.sh missing" >&2
fi

echo "==> [5/8] OpenCode skills: restoring from backup"
mkdir -p "$HOME/.config/opencode/skill"
if [ -d "$SCRIPT_DIR/skills" ]; then
  cp -a "$SCRIPT_DIR/skills/." "$HOME/.config/opencode/skill/"
  echo "    restored: $(find "$SCRIPT_DIR/skills" -name SKILL.md | wc -l) skill(s)"
fi
# Saved car-reel style (28 Nov 2026): V32 clean-showcase template + analysis skill.
# Prompt-only skill — no new pip/npm/apt packages; restored by the generic cp above.
# Source analysis: playbooks/car-reel-editing-playbook.md (VIDEO 32).
echo "    car-reel-style ready: skills/car-reel-style + templates/car-reel-clean-showcase.md (no new packages)"
# Automotive skills (skilldb.dev automotive-skills pack; installed 2026-11-28):
# 10 prompt-only SKILL.md folders vendored into ./skills. No new pip/npm/apt
# packages; restored to ~/.config/opencode/skill by the generic cp above.
# Source/attribution: templates/skilldb-automotive-skills.md.
echo "    automotive skills ready: 10 skills (no new packages)"
# AI car prompts (added 2026-11-28): credited 18-prompt automotive catalog from
# zsky.ai/blog/ai-car-prompts, with a reusable prompt formula and local generator
# routing (ComfyUI / Open-Sora / ZSky AI). Prompt-only SKILL.md + attribution in
# templates/ai-car-prompts.md; restored to ~/.config/opencode/skill by the cp above.
echo "    ai-car-prompts ready: 18 prompts + ComfyUI/ZSky routing (no new packages)"
# Marketing skills for AI agents (coreyhaines31/marketingskills, MIT; installed
# 2026-11-28): 53 SKILL.md folders vendored into ./skills. Their instructions
# cross-reference repo-level `tools/` and `scripts/` docs, so restore those
# alongside the installed skills at ~/.config/opencode/{tools,scripts}.
# No new pip/npm packages — see templates/marketing-skills.md for attribution.
mkdir -p "$HOME/.config/opencode/tools" "$HOME/.config/opencode/scripts"
cp -a "$SCRIPT_DIR/tools/." "$HOME/.config/opencode/tools/"
cp -a "$SCRIPT_DIR/scripts/." "$HOME/.config/opencode/scripts/"
echo "    marketing skills ready: 53 skills + tools/scripts support (no new packages)"
# YouTube agent skills (11 yt-* skills vendored from
# Jakeschincariol/youtube-agent-skill, MIT; see templates/youtube/README.md).
# Six stdlib-only Python tools need no pip install. All skills share one voice
# profile; seed it once from the template and never overwrite a user's edits.
mkdir -p "$HOME/.config/opencode/youtube"
if [ ! -f "$HOME/.config/opencode/youtube/voice.md" ] && [ -f "$SCRIPT_DIR/templates/youtube/voice.md" ]; then
  cp "$SCRIPT_DIR/templates/youtube/voice.md" "$HOME/.config/opencode/youtube/voice.md"
fi
for YT_TOOL in "$SCRIPT_DIR"/skills/yt-*/*.py; do
  [ -f "$YT_TOOL" ] && chmod +x "$YT_TOOL"
done
echo "    YouTube skills ready: yt-script/yt-package/yt-edit/yt-retention/yt-shorts/yt-viral/yt-seo/yt-chapters/yt-comment/yt-plan/yt-audit (voice: ~/.config/opencode/youtube/voice.md)"
# Ootto-AI skills (installed 2026-11-26): the full claude-content-skills pack
# (55 MIT prompt skills, including content-factory/virality/humanizer/hook-mining)
# plus ootto-watch as `watch-video`. All restored by the generic cp above; no new
# pip/npm packages. watch-video needs yt-dlp + ffmpeg (already installed) and,
# only for caption-less videos, faster-whisper from ~/.beyondgtaclips/venv.
# See templates/ootto-skills.md for source links and attribution.
if [ -f "$SCRIPT_DIR/skills/watch-video/scripts/watch.py" ]; then
  chmod +x "$SCRIPT_DIR/skills/watch-video/scripts/watch.py"
fi
echo "    Ootto skills ready: 55 content skills + watch-video (no new packages)"
# Hypit video skill (hypit-ai/hypit, installed 2026-12-07): agentic video
# production for coding agents — SVML/SVS authoring, viral-video cloning and
# UGC/podcast/interview templates, rendered with headless Chromium + ffmpeg.
# Installed with `npx skills add hypit-ai/hypit -g` into ~/.agents/skills, then
# vendored into ./skills/hypit and restored to ~/.config/opencode/skill by the
# generic cp above. Prompt/reference-only — no pip/apt packages. The
# `@hypit/hypit` npm CLI installs on first real use, not here. Needs Node
# >=22.15 (present) and a model/credential service for generated media
# (HypiHub or BYOK). See templates/hypit-skill.md for attribution and safety.
echo "    hypit video skill ready: skills/hypit (no new packages; CLI installs on first use)"
# Free-only Hypit project scaffold (no paid API): scripts/hypit-free.sh reuses the
# system Chrome, adds only local endpoints (html/media/opencv) and prepares the
# OpenCV uv venv on demand. Per-project by design, so it is NOT run at boot.
echo "    hypit free profile helper ready: scripts/hypit-free.sh <project-dir>"
# MCP: GitMCP remote documentation server (free, no API key). Registered in the
# global OpenCode config so any project repo can be searched for live docs/code.
# See skills/mcp-research/SKILL.md and templates/mcp-review.md.
if command -v opencode >/dev/null 2>&1 && [ -f "$HOME/.config/opencode/opencode.json" ]; then
  if ! grep -q '"gitmcp"' "$HOME/.config/opencode/opencode.json"; then
    opencode mcp add --global gitmcp --url https://gitmcp.io/docs \
      || echo "WARNING: GitMCP MCP registration failed" >&2
  fi
  echo "    MCP ready: gitmcp (https://gitmcp.io/docs)"
fi
# Beyond GTA Clips: private venv + Whisper/face models (~220 MB) under
# ~/.beyondgtaclips. Re-running is safe; downloads are cached. Keeps the
# skill's heavy deps out of the system Python.
BGC_SETUP="$SCRIPT_DIR/skills/beyondgtaclips/scripts/setup_env.py"
if [ -f "$BGC_SETUP" ]; then
  python3 "$BGC_SETUP" || echo "WARNING: beyondgtaclips setup failed" >&2
fi
# YouTube's PO-token bot check needs the bgutil provider server (datacenter IPs).
# Start it on loopback when Docker is available; harmless otherwise.
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  if ! docker ps --format '{{.Names}}' 2>/dev/null | grep -qx bgutil-provider; then
    docker rm -f bgutil-provider >/dev/null 2>&1 || true
    docker run --name bgutil-provider -d --init \
      -p 127.0.0.1:4416:4416 brainicism/bgutil-ytdlp-pot-provider >/dev/null 2>&1 \
      || echo "WARNING: bgutil PO-token provider failed to start" >&2
  fi
fi
# Ortha Clipper: keeps a rolling live-stream buffer and cuts chat/audio spike
# moments while a stream is still live. Its PEP 723 script deps (yt-dlp,
# faster-whisper, pillow, numpy, imageio-ffmpeg) are installed by uv into its
# own cache; prewarm them here so live clipping starts without a delay.
ORTHA_SCRIPT="$SCRIPT_DIR/skills/ortha-clipper/clipper.py"
if [ -f "$ORTHA_SCRIPT" ] && command -v uv >/dev/null 2>&1; then
  uv run --script "$ORTHA_SCRIPT" --help >/dev/null 2>&1 \
    || echo "WARNING: ortha-clipper dependency prewarm failed" >&2
fi
# Image vision: let any (even text-only) model actually see images by delegating
# to the free OpenCode VL model. No API key or extra package needed. Declare
# image input for that model so native --file / Read attachment works too.
VISION_SH="$SCRIPT_DIR/skills/image-vision/vision.sh"
if [ -f "$VISION_SH" ]; then
  chmod +x "$VISION_SH"
  python3 - <<'PY' || echo "WARNING: vision modalities config failed" >&2
import json, pathlib
p = pathlib.Path.home() / ".config/opencode/opencode.json"
try:
    cfg = json.loads(p.read_text()) if p.exists() else {}
except Exception:
    cfg = {}
cfg["$schema"] = "https://opencode.ai/config.json"
# Default is the free `big-pickle` model: it reliably uses tools, AGENTS.md and
# all 135 skills. Local Ollama models are opt-in (`unlimited` command, or /model
# in the TUI) — a 7B model loops on OpenCode's tool protocol with this many
# skills, so it must NOT be the default.
# Image input goes through skills/image-vision/vision.sh -> local qwen2.5vl:3b.
# Chat attachments are ALSO extracted straight from OpenCode session history by
# scripts/image-attachment-watch.sh, so a text-only model never loses them.
cfg["model"] = "opencode/big-pickle"
# V2 uses the plural `providers` key; drop the deprecated V1 `provider` shape
# so the fallback config from config/opencode.json stays authoritative.
cfg.pop("provider", None)
mods = cfg.setdefault("providers", {}).setdefault("opencode", {}).setdefault("models", {}).setdefault("nemotron-3.5-super-vl-free", {})
mods["name"] = "Nemotron 3.5 Super VL Free"
mods["capabilities"] = {"tools": True, "input": ["text", "image"], "output": ["text"]}
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(cfg, indent=2) + "\n")
PY
  # Auto image inbox: a dropped/attached image gets described by the free VL
  # model into ~/image-inbox/LAST_SEEN.md, plus a `see` shortcut for any shell.
  VISION_DIR="$SCRIPT_DIR/skills/image-vision"
  mkdir -p "$HOME/image-inbox" /tmp/opencode/inbox "$HOME/Downloads" "$HOME/Pictures" 2>/dev/null || true
  chmod +x "$VISION_DIR/see.sh" "$VISION_DIR/auto-vision-watch.sh" 2>/dev/null || true
  mkdir -p "$HOME/.local/bin"
  ln -sf "$VISION_DIR/see.sh" "$HOME/.local/bin/see"
  VISION_WATCH="$VISION_DIR/auto-vision-watch.sh"
  if [ -x "$VISION_WATCH" ] && ! pgrep -f "auto-vision-watch.sh" >/dev/null 2>&1; then
    nohup "$VISION_WATCH" >> /tmp/opencode/image-vision-watch.log 2>&1 &
  fi
  echo "    image vision ready: see | ~/image-inbox/LAST_SEEN.md"
fi
# Attachment bridge: a text-only model rejects chat images, but OpenCode still
# stores them inline in session history. Pull them into ~/image-inbox so the
# vision watcher above always describes them. No new dependency (stdlib only).
ATTACH_EXTRACT="$SCRIPT_DIR/scripts/extract-session-images.py"
ATTACH_WATCH="$SCRIPT_DIR/scripts/image-attachment-watch.sh"
if [ -f "$ATTACH_EXTRACT" ] && [ -f "$ATTACH_WATCH" ]; then
  chmod +x "$ATTACH_EXTRACT" "$ATTACH_WATCH"
  mkdir -p "$HOME/.local/bin"
  ln -sf "$ATTACH_EXTRACT" "$HOME/.local/bin/image-attach"
  if ! pgrep -f "image-attachment-watch.sh" >/dev/null 2>&1; then
    nohup "$ATTACH_WATCH" >> /tmp/opencode/image-attachment-watch.log 2>&1 &
  fi
  echo "    image attachment bridge ready: image-attach | ~/image-inbox/attachment_*"
fi
# Image upload page: for chats where the attached image never reaches disk.
# Stdlib-only server. Started with VISION_UPLOAD_DIR=/tmp/opencode/inbox so the
# auto-vision watcher describes every upload into ~/image-inbox/LAST_SEEN.md;
# the latest path is also written to /tmp/opencode/vision_latest.txt.
VISION_UPLOAD="$SCRIPT_DIR/skills/image-vision/upload_server.py"
if [ -f "$VISION_UPLOAD" ]; then
  chmod +x "$VISION_UPLOAD"
  mkdir -p "$HOME/.local/bin"
  ln -sf "$VISION_UPLOAD" "$HOME/.local/bin/image-upload"
  if ! pgrep -f "image-vision/upload_server.py|skills/image-vision/upload_server.py" >/dev/null 2>&1; then
    VISION_UPLOAD_DIR=/tmp/opencode/inbox nohup python3 "$VISION_UPLOAD" \
      >> /tmp/opencode/image-upload.log 2>&1 &
  fi
fi
# Permanent "Cannot read image" recovery command: extract session attachments and
# describe the newest image / show LAST_SEEN.md. Useful for any text-only model.
IMAGE_RECOVER="$SCRIPT_DIR/scripts/image-recover.sh"
if [ -f "$IMAGE_RECOVER" ]; then
  chmod +x "$IMAGE_RECOVER"
  mkdir -p "$HOME/.local/bin"
  ln -sf "$IMAGE_RECOVER" "$HOME/.local/bin/image-recover"
  ln -sf "$IMAGE_RECOVER" "$HOME/.local/bin/cannot-read-image-fix"
fi
# OCR: read text out of screenshots/images with local Tesseract (eng + hin).
# The apt packages above provide the engine and traineddata; pytesseract comes
# from requirements.txt. Install a short `ocr` CLI alias pointing at the skill.
OCR_PY="$SCRIPT_DIR/skills/ocr/ocr.py"
if [ -f "$OCR_PY" ]; then
  chmod +x "$OCR_PY"
  mkdir -p "$HOME/.local/bin"
  ln -sf "$OCR_PY" "$HOME/.local/bin/ocr"
fi

echo "==> [6/8] FaceFusion 3.9.2: isolated clone + venv"
# FaceFusion pins numpy/onnxruntime/pillow/gradio versions that clash with the
# global toolchain, so it lives in ./facefusion/venv and is never pip-installed
# system-wide. See skills/facefusion/SKILL.md.
FACEFUSION_DIR="$SCRIPT_DIR/facefusion"
if [ ! -d "$FACEFUSION_DIR/.git" ]; then
  git clone --depth 1 https://github.com/facefusion/facefusion.git "$FACEFUSION_DIR" \
    || echo "WARNING: FaceFusion clone failed" >&2
fi
if [ -d "$FACEFUSION_DIR" ]; then
  if [ ! -x "$FACEFUSION_DIR/venv/bin/python" ]; then
    python3 -m venv "$FACEFUSION_DIR/venv" \
      || echo "WARNING: FaceFusion venv creation failed" >&2
  fi
  if [ -x "$FACEFUSION_DIR/venv/bin/python" ]; then
    # The installer resolves `pip` from PATH, NOT from the interpreter that
    # runs it. Prepending the venv bin dir is required or deps land in ~/.local.
    (
      cd "$FACEFUSION_DIR"
      PATH="$PWD/venv/bin:$PATH" ./venv/bin/python install.py default --skip-conda
      # All models are ~39 GB / 242 files. Opt in with
      # FACEFUSION_DOWNLOAD_MODELS=1 so a normal setup.sh run stays fast;
      # otherwise models are fetched on first use, or via the documented command.
      if [ "${FACEFUSION_DOWNLOAD_MODELS:-0}" = "1" ]; then
        PATH="$PWD/venv/bin:$PATH" ./venv/bin/python facefusion.py force-download \
          || echo "WARNING: FaceFusion model download failed" >&2
      fi
    ) || echo "WARNING: FaceFusion dependency install failed" >&2
  fi
fi

echo "==> [7/8] ComfyUI: isolated clone + venv"
# ComfyUI pulls torch/torchvision and a conflicting numpy/Pillow stack, so it
# gets its own venv instead of touching the global toolchain. See
# skills/comfyui/SKILL.md for usage.
COMFYUI_DIR="$SCRIPT_DIR/ComfyUI"
if [ ! -d "$COMFYUI_DIR/.git" ]; then
  git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git "$COMFYUI_DIR" \
    || echo "WARNING: ComfyUI clone failed" >&2
fi
if [ -d "$COMFYUI_DIR" ]; then
  if [ ! -x "$COMFYUI_DIR/venv/bin/python" ]; then
    python3 -m venv "$COMFYUI_DIR/venv" \
      || echo "WARNING: ComfyUI venv creation failed" >&2
  fi
  if [ -x "$COMFYUI_DIR/venv/bin/python" ]; then
    "$COMFYUI_DIR/venv/bin/python" -m pip install --upgrade pip wheel setuptools \
      || echo "WARNING: ComfyUI pip upgrade failed" >&2
    "$COMFYUI_DIR/venv/bin/python" -m pip install -r "$SCRIPT_DIR/requirements-comfyui.txt" \
      || echo "WARNING: ComfyUI dependency install failed" >&2
  fi
  # SD 1.5 checkpoint for local image generation (added 2026-11-28, used by the
  # ai-car-prompts skill). ~4.3 GB, gitignored with the rest of ./ComfyUI/.
  # Opt in with COMFYUI_DOWNLOAD_MODELS=1 so a normal setup.sh run stays fast;
  # curl -C - resumes a partial download. CPU-only here: 512x512/20 steps ~3 min.
  if [ "${COMFYUI_DOWNLOAD_MODELS:-0}" = "1" ]; then
    CKPT="$COMFYUI_DIR/models/checkpoints/v1-5-pruned-emaonly.safetensors"
    mkdir -p "$(dirname "$CKPT")"
    if [ ! -f "$CKPT" ]; then
      curl -L --fail --retry 5 --retry-delay 3 -C - -o "$CKPT" \
        "https://huggingface.co/runwayml/stable-diffusion-v1-5/resolve/main/v1-5-pruned-emaonly.safetensors" \
        || echo "WARNING: SD 1.5 checkpoint download failed" >&2
    fi
    echo "    ComfyUI checkpoint ready: v1-5-pruned-emaonly.safetensors (opt-in)"
  fi
  # Face-consistency stack (InstantID + ControlNet + IP-Adapter), added
  # 2026-11-29. ~16 GB of models, all local under ./ComfyUI/ (gitignored).
  # Opt in with COMFYUI_DOWNLOAD_FACE_MODELS=1; curl -C - resumes downloads.
  if [ "${COMFYUI_DOWNLOAD_FACE_MODELS:-0}" = "1" ]; then
    bash "$SCRIPT_DIR/scripts/comfyui_face_setup.sh" \
      || echo "WARNING: ComfyUI face model setup failed" >&2
  fi
fi

echo "==> OpenCut editors: classic (working) + rewrite (in development)"
# proto installs the tool versions pinned in OpenCut/.prototools (moon, bun, rust).
# bun itself is installed as an npm global in step [4/8] above.
if ! command -v proto >/dev/null 2>&1; then
  bash <(curl -fsSL https://moonrepo.dev/install/proto.sh) \
    || echo "WARNING: proto install failed" >&2
fi
export PATH="$HOME/.proto/bin:$PATH"

OPENCUT_DIR="$SCRIPT_DIR/OpenCut"
CLASSIC_DIR="$SCRIPT_DIR/OpenCut-classic"
if [ ! -d "$OPENCUT_DIR/.git" ]; then
  git clone --depth 1 https://github.com/OpenCut-app/OpenCut.git "$OPENCUT_DIR" \
    || echo "WARNING: OpenCut rewrite clone failed" >&2
fi
if [ ! -d "$CLASSIC_DIR/.git" ]; then
  git clone --depth 1 https://github.com/OpenCut-app/opencut-classic.git "$CLASSIC_DIR" \
    || echo "WARNING: OpenCut classic clone failed" >&2
fi
# The rewrite has no root package.json; each app under apps/ installs its own deps.
if [ -d "$OPENCUT_DIR" ]; then
  (
    cd "$OPENCUT_DIR"
    export PATH="$HOME/.proto/bin:$PATH"
    proto use || echo "WARNING: proto use failed" >&2
    bun install --cwd apps/web || echo "WARNING: OpenCut web deps failed" >&2
    bun install --cwd apps/api || echo "WARNING: OpenCut api deps failed" >&2
  ) || true
fi
# Classic needs local Postgres + Redis and a Next.js dev server.
if [ -d "$CLASSIC_DIR" ]; then
  (
    cd "$CLASSIC_DIR"
    [ -f apps/web/.env.local ] || cp apps/web/.env.example apps/web/.env.local
    bun install || echo "WARNING: OpenCut classic deps failed" >&2
    docker compose up -d db redis serverless-redis-http \
      || echo "WARNING: OpenCut classic services failed" >&2
  ) || true
fi

echo "==> [8/8] NeonClipping: isolated clone + venv"
# NeonClipping pins its own faster-whisper/av/opencv stack; keep it out of the
# global toolchain. It is a local FastAPI app at http://127.0.0.1:8770.
# See skills/neonclipping/SKILL.md for usage.
NEON_DIR="$SCRIPT_DIR/neonclipping"
if [ ! -d "$NEON_DIR/.git" ]; then
  git clone --depth 1 https://github.com/iamajmeena/neonclipping.git "$NEON_DIR" \
    || echo "WARNING: NeonClipping clone failed" >&2
fi
if [ -d "$NEON_DIR" ]; then
  if [ ! -x "$NEON_DIR/.venv/bin/python" ]; then
    python3 -m venv "$NEON_DIR/.venv" \
      || echo "WARNING: NeonClipping venv creation failed" >&2
  fi
  if [ -x "$NEON_DIR/.venv/bin/python" ]; then
    "$NEON_DIR/.venv/bin/python" -m pip install --upgrade pip wheel setuptools \
      || echo "WARNING: NeonClipping pip upgrade failed" >&2
    "$NEON_DIR/.venv/bin/python" -m pip install -r "$SCRIPT_DIR/requirements-neonclipping.txt" \
      || echo "WARNING: NeonClipping dependency install failed" >&2
  fi
fi

echo "==> Open-Sora: isolated clone + venv (CPU-only, no GPU on this VM)"
# hpcaitech/Open-Sora is a text/video-to-video diffusion model. It needs PyTorch
# and colossalai; this VM has no NVIDIA GPU so everything is CPU-only and video
# generation will be very slow — suitable for setup/testing, not production
# rendering. Its `setup.py` pins torch==2.4.0 and av==13.1.0 which are not
# buildable on Python 3.14 / newer FFmpeg, so we bypass those pins (--no-deps,
# newer av/colossalai) and install CPU torch from PyTorch's CPU wheel index.
# Lives in ./Open-Sora/.venv (git-ignored, recreated by setup.sh).
# See skills/opensora/SKILL.md for usage.
OPENSORA_DIR="$SCRIPT_DIR/Open-Sora"
if [ ! -d "$OPENSORA_DIR/.git" ]; then
  git clone --depth 1 https://github.com/hpcaitech/Open-Sora.git "$OPENSORA_DIR" \
    || echo "WARNING: Open-Sora clone failed" >&2
fi
if [ -d "$OPENSORA_DIR" ]; then
  if [ ! -x "$OPENSORA_DIR/.venv/bin/python" ]; then
    python3 -m venv "$OPENSORA_DIR/.venv" \
      || echo "WARNING: Open-Sora venv creation failed" >&2
  fi
  if [ -x "$OPENSORA_DIR/.venv/bin/python" ]; then
    OPENSORA_PY="$OPENSORA_DIR/.venv/bin/python"
    "$OPENSORA_PY" -m pip install --upgrade pip wheel setuptools \
      || echo "WARNING: Open-Sora pip upgrade failed" >&2
    # CPU-only PyTorch (no GPU on this VM).
    "$OPENSORA_PY" -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu \
      || echo "WARNING: Open-Sora torch install failed" >&2
    # Remaining upstream requirements; av bumped to >=14 because av==13.1.0
    # fails to compile against the system FFmpeg 8, and colossalai is installed
    # --no-deps + psutil because its 0.5.0 pin conflicts with torch 2.15 on
    # Python 3.14 (import still works).
    "$OPENSORA_PY" -m pip install \
      "colossalai>=0.4.4" "mmengine>=0.10.3" "ftfy>=6.2.0" "accelerate>=0.29.2" \
      "av>=14" "liger-kernel==0.5.2" "pandas>=2.0.3" "pandarallel>=1.6.5" \
      "openai>=1.52.2" "wandb>=0.17.0" "tensorboard>=2.14.0" "pre-commit>=3.5.0" \
      "omegaconf>=2.3.0" "pyarrow" "psutil" \
      || echo "WARNING: Open-Sora dependency install (partial) failed" >&2
    "$OPENSORA_PY" -m pip install --no-deps colossalai psutil \
      || echo "WARNING: Open-Sora colossalai/psutil install failed" >&2
    # Register the package without the torch==2.4.0 pin in setup.py.
    "$OPENSORA_PY" -m pip install -e "$OPENSORA_DIR" --no-deps \
      || echo "WARNING: Open-Sora editable install failed" >&2
  fi
fi

echo "==> Ollama: official installer (includes llama-server for VL models)"
# IMPORTANT: the old source-built Go binary had NO llama-server, so vision
# models (qwen2.5vl etc.) failed with "llama-server binary not found".
# Always use the official install script — it ships the full runtime.
if ! command -v ollama >/dev/null 2>&1 || [ ! -f /usr/local/lib/ollama/llama-server ]; then
  curl -fsSL https://ollama.com/install.sh | sh \
    || echo "WARNING: official Ollama install failed" >&2
fi
if command -v ollama >/dev/null 2>&1; then
  echo "    ollama $(ollama --version 2>/dev/null | head -1) at $(command -v ollama)"
  # Local models: no cloud rate limit, no API key, work offline after install.
  # Opt-in via `unlimited`, UNLIMITED_MODEL=..., or /model in the TUI. They are
  # the last link in config/rate-limit-fallback.json (offline safety net), never
  # the default: 7B models loop on tools with the full 135-skill tool schema.
  #   qwen2.5vl:3b     ~3.2 GB  vision / OCR for skills/image-vision
  #   qwen2.5:7b       ~4.7 GB  general text, opt-in local model
  #   qwen2.5-coder:7b ~4.7 GB  code-focused variant
  #   llama3.1:8b      ~4.9 GB  alternative local model
  #   nemotron3-nano:4b ~2.8 GB official NVIDIA reasoning SLM, chat-only
  ( ollama serve >/tmp/opencode/ollama.log 2>&1 & ) || true
  sleep 3
  for M in qwen2.5vl:3b qwen2.5:7b qwen2.5-coder:7b llama3.1:8b; do
    if ! ollama list 2>/dev/null | awk -v m="$M" '$1==m {found=1} END{exit !found}'; then
      ollama pull "$M" \
        || echo "WARNING: $M pull failed (local fallback unavailable)" >&2
    fi
  done
  # NVIDIA Nemotron 3 Nano 4B is not in the Ollama library; import the official
  # Q4_K_M GGUF once. CPU-only friendly, no key, no cloud quota. Tools stay off
  # in opencode.json because a 4B model loops on the 135-skill tool schema.
  NEMOTRON_GGUF="$HOME/.cache/opencode-models/NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf"
  if ! ollama list 2>/dev/null | awk '$1=="nemotron3-nano:4b" {found=1} END{exit !found}'; then
    mkdir -p "$(dirname "$NEMOTRON_GGUF")" /tmp/opencode
    if [ ! -f "$NEMOTRON_GGUF" ]; then
      curl -L --fail --retry 3 \
        'https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-4B-GGUF/resolve/main/NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf' \
        -o "$NEMOTRON_GGUF" \
        || echo "WARNING: Nemotron 3 Nano GGUF download failed" >&2
    fi
    if [ -f "$NEMOTRON_GGUF" ]; then
      # 8K context keeps CPU prefill fast; the 4B model stalls on the huge
      # AGENTS.md + 135-skill prompt in this repo workspace. Use it from a
      # clean directory (or plain `ollama run`), not as a coding agent here.
      printf 'FROM %s\nPARAMETER num_ctx 8192\n' "$NEMOTRON_GGUF" \
        > /tmp/opencode/nemotron3-nano.Modelfile
      ollama create nemotron3-nano:4b -f /tmp/opencode/nemotron3-nano.Modelfile \
        || echo "WARNING: nemotron3-nano:4b import failed" >&2
    fi
  fi
  # Keep the daemon up so skills/image-vision/vision.sh can use it instantly.
  if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    ( ollama serve >/tmp/opencode/ollama.log 2>&1 & ) || true
  fi
fi

echo "==> Instagram Growth OS (igos): local Instagram audit/planning CLI"
# Ethos6/instagram-growth-os (MIT). Stdlib-only CLI for Insights CSV audit,
# hook/caption/profile linting, beat sheets/SRT, planning, humanize/detect.
# Cloned into tools/instagram-growth-os and installed editable so `igos` is on PATH.
IGOS_DIR="$SCRIPT_DIR/tools/instagram-growth-os"
if [ ! -d "$IGOS_DIR/.git" ] && [ ! -f "$IGOS_DIR/pyproject.toml" ]; then
  mkdir -p "$SCRIPT_DIR/tools"
  git clone --depth 1 https://github.com/Ethos6/instagram-growth-os.git "$IGOS_DIR" \
    || echo "WARNING: instagram-growth-os clone failed" >&2
  rm -rf "$IGOS_DIR/.git"
fi
if [ -f "$IGOS_DIR/pyproject.toml" ]; then
  python3 -m pip install -e "$IGOS_DIR" --break-system-packages \
    || python3 -m pip install -e "$IGOS_DIR" \
    || echo "WARNING: instagram-growth-os install failed" >&2
fi

# `kaam` command: har naye kaam se pehle installed skills / tools / AI check karega.
# Jal्दी से chalayein: `kaam '<aapka kam>'` (pehle check, phir related skill/tool/AI use karega).
chmod +x "$SCRIPT_DIR/scripts/kaam.sh" 2>/dev/null || true
mkdir -p "$HOME/.local/bin" 2>/dev/null || true
ln -sf "$SCRIPT_DIR/scripts/kaam.sh" "$HOME/.local/bin/kaam"
echo "    kaam command ready: ~/.local/bin/kaam"

# Unlimited local-model commands. `unlimited` opens OpenCode on the local
# qwen2.5:7b (no API key / no rate limit); `unlimited-vl` is the local vision
# variant. Both start ollama serve automatically if it is not up.
for U in unlimited unlimited-vl; do
  chmod +x "$SCRIPT_DIR/scripts/$U" 2>/dev/null || true
  ln -sf "$SCRIPT_DIR/scripts/$U" "$HOME/.local/bin/$U"
done
echo "    unlimited commands ready: unlimited, unlimited-vl"

# Local chat UI bundled from the USB-Uncensored-LLM kit (stdlib Python only).
# Do NOT run the upstream Linux/install.sh: it starts a second Ollama on port
# 11434 and pkill's by name. The UI runs on 127.0.0.1:3333, no auth — never
# expose it publicly. Model binaries stay local under /tmp/opencode/.
chmod +x "$SCRIPT_DIR/scripts/start-local-chat.sh" 2>/dev/null || true
ln -sf "$SCRIPT_DIR/scripts/start-local-chat.sh" "$HOME/.local/bin/local-chat"
echo "    local-chat ready: local-chat start|stop|status (http://127.0.0.1:3333)"

# ComfyUI: HARD RULE — only the safe wrapper may launch it (see AGENTS.md).
# Aliases `comfyui` / `comfyui-safe` keep the rule in muscle memory.
chmod +x "$SCRIPT_DIR/scripts/comfyui_safe.sh" 2>/dev/null || true
for C in comfyui comfyui-safe; do
  ln -sf "$SCRIPT_DIR/scripts/comfyui_safe.sh" "$HOME/.local/bin/$C"
done
echo "    comfyui ready: comfyui start|status|stop (never bare nohup/python main.py)"

# Push workflow files that the default GitHub App token cannot update.
# Token comes from WORKFLOW_PAT / GH_PAT / ~/.config/opencode/.env.local.
chmod +x "$SCRIPT_DIR/scripts/push-with-workflows.sh" 2>/dev/null || true
ln -sf "$SCRIPT_DIR/scripts/push-with-workflows.sh" "$HOME/.local/bin/push-with-workflows"
echo "    push-with-workflows ready: set WORKFLOW_PAT, then run push-with-workflows"

# Auto-archive completed OpenCode child sessions (keeps user top-level sessions active)
chmod +x "$SCRIPT_DIR/scripts/archive-child-sessions" 2>/dev/null || true
mkdir -p /tmp/opencode 2>/dev/null || true
if [ -x "$SCRIPT_DIR/scripts/archive-child-sessions" ] && ! pgrep -f "scripts/archive-child-sessions --watch" >/dev/null 2>&1; then
  nohup "$SCRIPT_DIR/scripts/archive-child-sessions" --watch 30 >> /tmp/opencode/archive-child-sessions.log 2>&1 &
fi

# Auto-recover OpenCode server + Cloudflare quick tunnel (reduces "couldn't connect")
chmod +x "$SCRIPT_DIR/scripts/opencode-watchdog.sh" "$SCRIPT_DIR/scripts/start-opencode-with-tunnel.sh" \
  "$SCRIPT_DIR/scripts/comfyui_safe.sh" 2>/dev/null || true
mkdir -p /tmp/opencode 2>/dev/null || true
if [ -x "$SCRIPT_DIR/scripts/opencode-watchdog.sh" ] && ! pgrep -f "scripts/opencode-watchdog.sh" >/dev/null 2>&1; then
  nohup "$SCRIPT_DIR/scripts/opencode-watchdog.sh" >> /tmp/opencode/watchdog.log 2>&1 &
fi
# Server/tunnel/runner get OOM protection immediately; heavy jobs (ComfyUI)
# are started via scripts/comfyui_safe.sh with a high oom_score_adj instead.
"$SCRIPT_DIR/scripts/opencode-watchdog.sh" protect 2>/dev/null || true

echo "==> Done. Verify with: ffmpeg -version | head -1; yt-dlp --version; scripts/bgutil-pot.sh status; scripts/artcraft.sh status; opencode --version; gh --version; tesseract --list-langs; ocr --help; ollama --version; ./facefusion/venv/bin/python ./facefusion/facefusion.py --version; ./ComfyUI/venv/bin/python ./ComfyUI/main.py --help; scripts/comfyui_safe.sh status; ./neonclipping/.venv/bin/python -c \"import fastapi, faster_whisper; print('neonclipping ok')\"; igos --version"
echo "==> OpenCut start commands: classic: cd OpenCut-classic && bun dev:web (http://localhost:3000); rewrite: cd OpenCut/apps/web && bun run dev (http://localhost:5173); rewrite API: cd OpenCut/apps/api && bun run dev (http://localhost:8787)"
echo "==> NeonClipping start: ./neonclipping/.venv/bin/python ./neonclipping/app.py (http://127.0.0.1:8770)"

# ------------------------------------------------------------------------------
# OpenMontage (free/local mode): agentic video production system
# Installs to $HOME/OpenMontage (Piper TTS + Remotion/FFmpeg). Paid provider keys optional in .env.
# ------------------------------------------------------------------------------
if [ "${SKIP_OPENMONTAGE:-0}" != "1" ]; then
  if [ ! -d "${HOME:-/home/runner}/OpenMontage/.git" ] || [ ! -x "${HOME:-/home/runner}/OpenMontage/.venv/bin/python" ]; then
    echo "Installing OpenMontage (free mode)..."
    bash scripts/install_openmontage.sh "${HOME:-/home/runner}/OpenMontage" || echo "WARNING: OpenMontage install failed (continuing)"
  else
    echo "OpenMontage already present."
  fi
else
  echo "SKIP_OPENMONTAGE=1 set, skipping OpenMontage install."
fi

# ElevenLabs key (from GitHub Secret env, never from this repository): mirror into
# OpenMontage's local .env when present so its TTS tools pick it up after restart.
if [ -n "${ELEVENLABS_API_KEY:-}" ] && [ -d "${HOME:-/home/runner}/OpenMontage" ]; then
  OM_ENV_FILE="${HOME:-/home/runner}/OpenMontage/.env"
  touch "$OM_ENV_FILE"
  if grep -q '^ELEVENLABS_API_KEY=' "$OM_ENV_FILE"; then
    sed -i "s|^ELEVENLABS_API_KEY=.*|ELEVENLABS_API_KEY=${ELEVENLABS_API_KEY}|" "$OM_ENV_FILE"
  else
    echo "ELEVENLABS_API_KEY=${ELEVENLABS_API_KEY}" >> "$OM_ENV_FILE"
  fi
  echo "ElevenLabs API key mirrored into OpenMontage .env from environment secret."
fi

# ------------------------------------------------------------------------------
# Lemo-Opuscar (free, code-rendered film styles): 99 styles, core deps (Playwright + Python venv)
# Installs to $HOME/lemo-opuscar. Optional voice/music tiers: run setup.sh deps voice music.
# ------------------------------------------------------------------------------
if [ "${SKIP_LEMO_OPUSCAR:-0}" != "1" ]; then
  if [ ! -d "${HOME:-/home/runner}/lemo-opuscar/.git" ] || [ ! -d "${HOME:-/home/runner}/lemo-opuscar/node_modules" ] || [ ! -x "${HOME:-/home/runner}/lemo-opuscar/.venv/bin/python" ]; then
    echo "Installing Lemo-Opuscar (core)..."
    bash scripts/install_lemo_opuscar.sh "${HOME:-/home/runner}/lemo-opuscar" || echo "WARNING: Lemo-Opuscar install failed (continuing)"
  else
    echo "Lemo-Opuscar already present."
  fi
else
  echo "SKIP_LEMO_OPUSCAR=1 set, skipping Lemo-Opuscar install."
fi
