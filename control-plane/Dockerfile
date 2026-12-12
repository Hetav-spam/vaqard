# Harkeswanen control plane (web + worker). Build from control-plane/: docker build -t vaqard-control .
FROM mirror.gcr.io/library/python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --uid 10001 --create-home control
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY control/ control/
# Buyer country from IP for price bands (geo.py): sapics/ip-location-db user-country, PDDL, refreshed daily upstream.
ADD https://github.com/sapics/ip-location-db/releases/download/latest/user-country.mmdb /srv/geo/user-country.mmdb
RUN chmod 644 /srv/geo/user-country.mmdb
USER control
EXPOSE 8100
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8100/healthz').status==200 else 1)"
CMD ["python", "-m", "uvicorn", "control.asgi:app", "--host", "0.0.0.0", "--port", "8100", "--proxy-headers", "--forwarded-allow-ips", "*"]
