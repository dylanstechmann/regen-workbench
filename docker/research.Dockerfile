FROM nvidia/cuda:12.8.1-cudnn-runtime-ubuntu22.04
ENV DEBIAN_FRONTEND=noninteractive MAMBA_ROOT_PREFIX=/opt/conda
ENV PATH=/opt/conda/bin:${PATH}
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl bzip2 libxrender1 libxext6 libexpat1 autodock-vina \
    && rm -rf /var/lib/apt/lists/*
ARG MICROMAMBA_VERSION=2.10.0-1
ARG MICROMAMBA_SHA256=73ffc9f5294c552c6abf3c647a014e3076a19e6dccd01286302e923a1cba9d1d
RUN curl -fSL "https://github.com/mamba-org/micromamba-releases/releases/download/${MICROMAMBA_VERSION}/micromamba-linux-64" \
      -o /usr/local/bin/micromamba \
    && echo "${MICROMAMBA_SHA256}  /usr/local/bin/micromamba" | sha256sum -c - \
    && chmod +x /usr/local/bin/micromamba \
    && micromamba create -y -p /opt/conda -c conda-forge python=3.11 pip numpy openpyxl \
    && micromamba clean -a -y
RUN pip install --no-cache-dir rdkit==2026.3.6 'jsonschema>=4,<5'
WORKDIR /lab
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 REGEN_ROOT=/lab REGEN_DATA=/lab/data
RUN python -c "import rdkit; print('RDKit', rdkit.__version__)" && vina --version
CMD ["python", "/lab/workbench/tools/regen_desk.py", "serve", "--host", "0.0.0.0"]
