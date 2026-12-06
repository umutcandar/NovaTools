# Experimental worker-only image. Build after dependency/version and commercial licensing review.
FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-core libreoffice-writer libreoffice-calc libreoffice-impress fonts-dejavu-core fonts-noto-core fonts-liberation fonts-crosextra-carlito fonts-crosextra-caladea tesseract-ocr tesseract-ocr-eng tesseract-ocr-tur tesseract-ocr-deu tesseract-ocr-fra tesseract-ocr-spa tesseract-ocr-por tesseract-ocr-ita tesseract-ocr-ara tesseract-ocr-rus tesseract-ocr-hin && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY studio_worker.py document_studio.py document_pro.py document_finish.py document_edit.py document_next.py document_grid.py document_visual.py document_formula.py document_word.py pdf_local.py extra_engine.py office_guard.py /app/
ENV PYTHONDONTWRITEBYTECODE=1 OMP_THREAD_LIMIT=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
USER 65532:65532
ENTRYPOINT ["python","/app/studio_worker.py"]
