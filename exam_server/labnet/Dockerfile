FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 procps iputils-ping tcpdump && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY protocol.py store.py limits.py metrics.py server_async.py server_threaded.py student_client.py loadgen.py ./
COPY labnet/entrypoint.sh /entrypoint.sh
COPY labnet/slow_client_probe.py /slow_client_probe.py
COPY labnet/syn_probe.py /syn_probe.py
RUN chmod 0755 /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
