#!/usr/bin/env bash
# Checks who the API image lets in (anemoi.api.deps), against the image
# itself rather than TestClient: three credential setups, each a fresh
# container in real mode, with ANEMOI_API_DEBUG on so /debug exists.
#
#   1  nothing set      everything but /v1/health refused (403, fail closed)
#   2  internal token   /v1 needs it; /internal and /debug take only it (404 otherwise)
#   3  token + API key  the key opens /v1, never /internal or /debug
#
# Usage: check-api-auth.sh <image>. Used by .github/workflows/deploy.yml after
# smoke-test-image.sh. Port 18181 must be free.
set -uo pipefail
img=${1:?usage: check-api-auth.sh <image>}; port=18181; fail=0
code() { curl -s -o /dev/null -w '%{http_code}' -X "$1" "${@:3}" "http://127.0.0.1:$port$2"; }
expect() { local want=$1 got=$2 what=$3
  if [[ " $want " == *" $got "* ]]; then echo "  ok   $got  $what"; else echo "  FAIL $got (want $want)  $what"; fail=1; fi; }
start() { docker rm -f auth-check >/dev/null 2>&1
  docker run -d --name auth-check -p $port:8080 -e ANEMOI_API_DEBUG=1 "$@" "$img" >/dev/null
  for _ in $(seq 1 90); do curl -fs "http://127.0.0.1:$port/v1/health" >/dev/null && return; sleep 2; done
  echo "container never answered"; docker logs auth-check | tail; exit 1; }
T=(-H "X-Anemoi-Internal-Token: tok"); BAD=(-H "X-Anemoi-Internal-Token: nope"); K=(-H "X-Anemoi-Api-Key: key")
AUDIT=/v1/internal/calibration-audit; DBG=/debug/last-deterministic-error

echo "1) nothing configured (real state)"
start
expect "403" "$(code GET /v1/storms)" "storms refused (fail closed)"
expect "403" "$(code POST /v1/storms/AL012026/cycles -H "X-Anemoi-Run-Source: scheduled")" "cycle run refused (fail closed)"
expect "200" "$(code GET /v1/health)" "health open"
expect "403" "$(code GET /v1/sources)" "sources refused (fail closed)"
expect "403" "$(code POST $AUDIT)" "internal refused (fail closed)"
expect "403" "$(code GET $DBG)" "debug refused (fail closed)"

echo "2) ANEMOI_INTERNAL_TOKEN=tok"
start -e ANEMOI_INTERNAL_TOKEN=tok
expect "401" "$(code GET /v1/storms)" "storms without a credential"
expect "401" "$(code GET /v1/storms "${BAD[@]}")" "storms with a wrong token"
expect "200" "$(code GET /v1/storms "${T[@]}")" "storms with the token"
for p in /v1/models /v1/sources "/v1/schedule?date=2026-09-01"; do
  expect "401" "$(code GET "$p")" "$p without a credential"
  expect "200" "$(code GET "$p" "${T[@]}")" "$p with the token"
done
expect "404" "$(code POST $AUDIT)" "internal without token"
expect "404" "$(code POST $AUDIT "${BAD[@]}")" "internal with a wrong token"
got=$(code POST $AUDIT "${T[@]}"); [[ $got != 401 && $got != 403 && $got != 404 ]] && echo "  ok   $got  internal with the token gets past auth" || { echo "  FAIL $got internal with the token"; fail=1; }
expect "404" "$(code GET $DBG)" "debug without token"
expect "200 404" "$(code GET $DBG "${T[@]}")" "debug with the token (404 = no error recorded yet)"
[[ $(curl -s "${T[@]}" http://127.0.0.1:$port$DBG) == *Not\ Found* ]] && echo "       (debug answered: nothing recorded yet)"

echo "3) token + ANEMOI_API_KEY=key"
start -e ANEMOI_INTERNAL_TOKEN=tok -e ANEMOI_API_KEY=key
expect "200" "$(code GET /v1/storms "${K[@]}")" "storms with the API key"
expect "200" "$(code GET /v1/monitoring/drift "${K[@]}")" "monitoring with the API key"
expect "401" "$(code POST /v1/storms/AL012026/cycles "${K[@]}" -H "X-Anemoi-Run-Source: scheduled" -H "Content-Type: application/json" --data '{"cycle":"20260901_06Z"}')" "API key claiming the schedule: treated as an anonymous manual run"
expect "404" "$(code POST $AUDIT "${K[@]}")" "internal with only the API key"
expect "404" "$(code GET $DBG "${K[@]}")" "debug with only the API key"

docker rm -f auth-check >/dev/null
[[ $fail == 0 ]] && echo "ALL OK" || { echo "FAILURES"; exit 1; }
