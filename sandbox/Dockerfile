FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 gcc g++ libc6-dev default-jdk-headless nodejs \
    && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends \
    node-typescript golang-go rustc mono-mcs mono-runtime php-cli ruby \
    lua5.4 bash perl sqlite3 r-base-core kotlin scala gfortran fp-compiler ghc tcl mawk \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /work
COPY worker.py /runner.py
USER 65534:65534
ENTRYPOINT ["python3", "-I", "/runner.py"]
