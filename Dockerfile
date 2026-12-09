FROM ghcr.io/infn-epics/epik8s-softioc-mng:2.8.1
WORKDIR /opt/rfs
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install --no-cache-dir .
COPY opi /opt/opi/rfs
CMD ["pyioc-run"]
