FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 NOEL_HOST=0.0.0.0 NOEL_DATA_DIR=/app/dados
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg espeak-ng fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY index.html servidor.py oferta.json exemplo.mp4 ./
RUN python servidor.py --preparar-trechos && useradd --system noel && install -d -m 700 -o noel /app/dados
USER noel
EXPOSE 8000
CMD ["python", "servidor.py"]
