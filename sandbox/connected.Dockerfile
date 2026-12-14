# Candidate image for private staging. See LICENSE-REVIEW.md before hosting.
FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg poppler-utils libheif-examples libheif-plugin-libde265 libheif-plugin-dav1d \
    libreoffice-writer libreoffice-calc libreoffice-impress \
    fonts-dejavu-core fonts-noto-core fonts-liberation fonts-crosextra-carlito fonts-crosextra-caladea \
    tesseract-ocr tesseract-ocr-eng tesseract-ocr-tur tesseract-ocr-deu tesseract-ocr-fra tesseract-ocr-spa \
    tesseract-ocr-por tesseract-ocr-ita tesseract-ocr-ara tesseract-ocr-rus tesseract-ocr-hin \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py advanced_engine.py document_*.py extra_engine.py heif_engine.py media_engine.py office_engine.py office_guard.py pdf_local.py studio_worker.py worker_guard.py ./
COPY sandbox/connected_job.py .
ENV HOME=/tmp TMPDIR=/tmp XDG_CACHE_HOME=/tmp/cache XDG_CONFIG_HOME=/tmp/config \
    PYTHONDONTWRITEBYTECODE=1 OMP_THREAD_LIMIT=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
USER 65532:65532
ENTRYPOINT ["python", "/app/connected_job.py"]
