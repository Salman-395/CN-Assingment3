#!/usr/bin/env sh
set -eu
python3 -m unittest -v test_protocol.py
python3 -m py_compile protocol.py store.py server_threaded.py server_async.py student_client.py loadgen.py test_protocol.py
python3 server_threaded.py --host 127.0.0.1 --port 9000 --db exam.db
