FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/srv
WORKDIR /srv
COPY services/portal/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY services/portal/portal_app /srv/portal_app
RUN useradd --create-home app && chown -R app /srv
USER app
