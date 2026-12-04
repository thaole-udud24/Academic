FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/srv SCHEMA_DIR=/srv/schemas
WORKDIR /srv
COPY services/notification/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY services/common /srv/common
COPY schemas /srv/schemas
COPY services/notification/notification_app /srv/notification_app
RUN useradd --create-home app && chown -R app /srv
USER app
