# ARCOPY Studio: the web page and ARCOPY (OpenSeesPy) in one container.
#   docker compose up -d --build        on this computer: http://127.0.0.1:8765 (docker-compose.yml)
#   online use, users and HTTPS:        docs/deployment.md
# Python 3.12: OpenSeesPy 3.8 needs it, and its Linux package carries its own libraries (with Python 3.11 pip takes
# OpenSeesPy 3.7, which also needs libquadmath0 and libblas3 from apt-get). OpenSeesPy exists for x86-64 only.
ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    MPLBACKEND=Agg \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# the user that runs the server and ARCOPY: it can read the program, it writes only in /data
RUN useradd --create-home --uid 1000 --user-group arcopy \
 && mkdir -p /data/runs \
 && chown -R arcopy:arcopy /data

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

# the server listens on all addresses of the container: without access keys it refuses to start, unless
# ARCOPY_LOCAL_CONTAINER=1 says that the port is published only on 127.0.0.1 (docker-compose.yml)
ENV ARCOPY_HOST=0.0.0.0 \
    ARCOPY_PORT=8765 \
    ARCOPY_RUNS=/data/runs
USER arcopy
VOLUME ["/data"]
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('ARCOPY_PORT', '8765'), timeout=4)"]
ENTRYPOINT ["python", "main.py"]
CMD ["--server", "--no-browser"]
