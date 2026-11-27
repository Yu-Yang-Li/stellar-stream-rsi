#!/bin/bash
# One-time setup on Linux (tested on Ubuntu 24.04 under WSL 2): PenguinHarness 0.2.18 on its
# own Node runtime under PENGUIN_PREFIX, and the unprivileged user pwagent the agent runs as.
# @prismshadow/mmsp is pinned to 0.5.7, the version behind every reported run: a plain
# install of 0.2.18 now resolves mmsp 0.5.12, whose tool-call arguments arrive empty on SCNet.
set -eu
P=${PENGUIN_PREFIX:-/opt/gd1-rsi-penguin}
NODE_VERSION=24.15.0
SUDO="sudo --preserve-env=HTTPS_PROXY,HTTP_PROXY,https_proxy,http_proxy"
$SUDO mkdir -p $P/bin $P/npm
if [ ! -x $P/node/bin/node ]; then
  T=$(mktemp -d)
  curl --http1.1 --retry 5 -fsSL -o $T/node.tar.xz https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-linux-x64.tar.xz
  $SUDO rm -rf $P/node
  $SUDO mkdir -p $P/node
  $SUDO tar -xJf $T/node.tar.xz -C $P/node --strip-components=1
  rm -rf $T
fi
printf '%s\n' '{"private": true,' \
  ' "dependencies": {"@prismshadow/penguin-cli": "0.2.18"},' \
  ' "overrides": {"@prismshadow/mmsp": "0.5.7"}}' | $SUDO tee $P/npm/package.json >/dev/null
$SUDO env PATH="$P/node/bin:$PATH" npm install --prefix $P/npm --ignore-scripts --no-audit --no-fund \
  --no-update-notifier --loglevel=error
printf '#!/bin/sh\nexec %s/node/bin/node %s/npm/node_modules/@prismshadow/penguin-cli/dist/penguin.js "$@"\n' $P $P \
  | $SUDO tee $P/bin/penguin >/dev/null
$SUDO chmod 755 $P/bin/penguin
$SUDO chmod -R a+rX $P
id pwagent >/dev/null 2>&1 || sudo useradd --create-home --shell /bin/bash pwagent
echo "penguin $($P/bin/penguin --version)"
find $P/npm/node_modules -path '*@prismshadow/mmsp/package.json' -exec grep -H '"version"' {} +
