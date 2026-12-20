FROM python:3.13.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY mshd/ mshd/
COPY libs/ libs/
COPY services/ services/
COPY gateways/ gateways/
COPY web/ web/
COPY data/reference/ data/reference/
COPY docs/baseline/B-unmapped-disaster-observations.csv docs/baseline/
RUN mkdir -p /var/lib/mshd /regions && chown 10001:10001 /var/lib/mshd
USER 10001:10001
EXPOSE 8066
CMD ["python", "-m", "mshd"]
