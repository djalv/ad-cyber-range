#!/usr/bin/env bash
# Starts the assistant's server for an AI client, which talks to it over stdin and stdout.
#   adlab-assistant.sh              the operator's, with the environment of any other command
#   adlab-assistant.sh --student    the student's, without any secret of the operator
# A client starts a server with a nearly empty environment, so this loads what the server needs.
# The client's configuration has the path of this script, and never a token.
set -euo pipefail
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.."
# shellcheck source=/dev/null
. .venv/bin/activate
# shellcheck source=/dev/null
if [[ -f .env ]]; then set -a; . ./.env; set +a; fi
if [[ ${1:-} != --student ]] && command -v adlab-secrets >/dev/null; then
  secrets=$(adlab-secrets env)
  eval "$secrets"
  unset secrets
fi
exec adlab assistant serve "$@"
