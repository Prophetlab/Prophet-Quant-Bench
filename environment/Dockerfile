FROM prophetquant/python:3.12.14 AS packages
COPY requirements.lock /tmp/requirements.lock
COPY wheels/ /wheels/
RUN python -m pip install --no-cache-dir --no-index --find-links=/wheels --require-hashes --no-deps -r /tmp/requirements.lock

FROM prophetquant/python:3.12.14
COPY --from=packages /usr/local/ /usr/local/
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN set -eu; mkdir -p /opt/replay-sandbox /app/data /app/tools /app/submission /app/work /opt/task /opt/private /out; \
    cp -al /usr /opt/replay-sandbox/usr; \
    cd /opt/replay-sandbox; ln -s usr/bin bin; ln -s usr/sbin sbin; ln -s usr/lib lib; \
    if test -e /usr/lib64; then ln -s usr/lib64 lib64; fi; \
    mkdir -p etc app input output tmp dev; cp /etc/passwd /etc/group /etc/ld.so.cache etc/; \
    touch dev/null; chmod 666 dev/null; chmod 1777 tmp
WORKDIR /app
