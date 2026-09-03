FROM fcr.ford.com/astro/astro-runtime:3.2-5-ubi-python-3.13-gcloud

USER root
LABEL maintainer="Astronomer"
ARG BUILD_NUMBER=-1
LABEL io.astronomer.docker=true
LABEL io.astronomer.docker.build.number=$BUILD_NUMBER
LABEL io.astronomer.docker.airflow.onbuild=true

# [GCP Secrets Manager Configuration]
ENV AIRFLOW__SECRETS__BACKEND=airflow.providers.google.cloud.secrets.secret_manager.CloudSecretManagerBackend
ARG GCP_PROJECT_ID 
ENV GCP_PROJECT_ID="$GCP_PROJECT_ID"
ENV AIRFLOW__SECRETS__BACKEND_KWARGS="{\"connections_prefix\": \"airflow-connections\", \"variables_prefix\": \"airflow-variables\", \"sep\": \"-\", \"project_id\": \"${GCP_PROJECT_ID}\"}"

ARG TARGET_ENVIRONMENT=local
ENV ENVIRONMENT=$TARGET_ENVIRONMENT

ENV PIP_DEFAULT_TIMEOUT=100 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONUNBUFFERED=1 \
    ANNOY_COMPILER_ARGS="-D_CRT_SECURE_NO_WARNINGS"

ARG http_proxy="http://internet.ford.com:83"\
    https_proxy="http://internet.ford.com:83"\
    no_proxy="localhost,127.0.0.1,.ford.com,*.googleapis.com,*.run.app"

ARG HTTP_PROXY=$http_proxy\
    HTTPS_PROXY=$https_proxy\
    NO_PROXY=$no_proxy

WORKDIR /usr/local/airflow

RUN pip install --no-cache-dir --upgrade pip==24.2 \
    && mkdir -p ./dags \
    && mkdir -p ./include \
    && mkdir -p ./plugins

# [Non-recursive copy of image files]
COPY /dags/ ./dags/
COPY /include/ ./include/
COPY /plugins/ ./plugins/
COPY /requirements.txt ./
# JFROG Index package installation
ARG JFROG_URL_INDEX
ENV PIP_INDEX_URL=$JFROG_URL_INDEX

RUN chown -R astro /usr/local/airflow

USER astro
RUN pip install --no-cache-dir -r requirements.txt \
    && pip freeze

