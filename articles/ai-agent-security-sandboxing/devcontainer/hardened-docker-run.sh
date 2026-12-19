#!/bin/sh
# Config C from our test: what the agent's shell runs in.
docker network create --internal agent-net          # no route to the internet
docker run -d --name mirror --network agent-net ...  # package mirror / proxy, the only reachable host
docker run --rm -it \
  --network agent-net \
  --user 1000:1000 -e HOME=/tmp/h \
  --read-only --tmpfs /tmp \
  --cap-drop ALL --security-opt no-new-privileges \
  --pids-limit 256 --memory 1g \
  -v "$PWD:/work" \
  -v "$PWD/.github:/work/.github:ro" \
  agent-image  bash
# Not mounted: $HOME, ~/.ssh, ~/.aws, the docker socket, git credentials.
# Not passed: API keys. The agent gets a scoped token per task, if any.
