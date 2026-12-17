#!/bin/sh
set -eu
case "${ROLE:-client}" in
  server)
    case "${SERVER_MODEL:-async}" in
      async) exec python server_async.py --host 0.0.0.0 --port 9000 --backlog "${SERVER_BACKLOG:-256}" --socket-buffer "${SERVER_SOCKET_BUFFER:-0}" --db /data/exam.db --metrics /data/server_metrics.csv ;;
      threaded) exec python server_threaded.py --host 0.0.0.0 --port 9000 --db /data/exam.db --metrics /data/server_metrics.csv ;;
      *) echo "SERVER_MODEL must be async or threaded" >&2; exit 2 ;;
    esac ;;
  client) exec sleep infinity ;;
  *) echo "ROLE must be server or client" >&2; exit 2 ;;
esac
