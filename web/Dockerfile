FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    NYAWANG_HOST=0.0.0.0 \
    NYAWANG_PYTHON=/usr/local/bin/python \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    PORT=8501

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 nyawang

COPY requirements.txt .
# Install CPU PyTorch first: requirements.txt accepts the matching +cpu build.
# Checkpoint is NEVER copied into the image or downloaded during inference.
RUN pip install --no-cache-dir torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

COPY --chown=nyawang:nyawang app.py model.py screening.py examples.py ui.py review.py dinov3_backbone_config.json run.sh README.md ./
COPY --chown=nyawang:nyawang .streamlit/config.toml .streamlit/config.toml
COPY --chown=nyawang:nyawang assets/research_evidence.json assets/research_evidence.json
COPY --chown=nyawang:nyawang assets/example_catalog.json assets/example_catalog.json
COPY --chown=nyawang:nyawang assets/fonts/ assets/fonts/
RUN mkdir -p checkpoints && chown nyawang:nyawang checkpoints && chmod 755 run.sh

USER nyawang
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=4)"
ENTRYPOINT ["./run.sh"]
