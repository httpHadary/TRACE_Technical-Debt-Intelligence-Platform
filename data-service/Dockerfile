FROM eclipse-temurin:25-jre-jammy

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TRACE_DATA_ROOT=/data

RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-pip python3-venv git curl ca-certificates gnupg unzip maven \
    && install -d -m 0755 /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/setup_22.x -o /tmp/nodesource_setup.sh \
    && bash /tmp/nodesource_setup.sh \
    && curl -fsSL https://packages.adoptium.net/artifactory/api/gpg/key/public \
       | gpg --dearmor -o /etc/apt/keyrings/adoptium.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/adoptium.gpg] https://packages.adoptium.net/artifactory/deb jammy main" \
       > /etc/apt/sources.list.d/adoptium.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends nodejs temurin-8-jdk temurin-17-jdk \
    && npm install --global codecharta-analysis@2.4.0 \
    && curl -fsSL https://binaries.sonarsource.com/Distribution/sonar-scanner-cli/sonar-scanner-cli-8.1.0.6389-linux-x64.zip \
       -o /tmp/sonar-scanner.zip \
    && unzip -q /tmp/sonar-scanner.zip -d /opt \
    && ln -s /opt/sonar-scanner-8.1.0.6389-linux-x64 /opt/sonar-scanner \
    && sed -i 's/^use_embedded_jre=true$/use_embedded_jre=false/' /opt/sonar-scanner/bin/sonar-scanner \
    && mkdir -p /opt/maven-3.6.3/bin \
    && ln -s /usr/bin/mvn /opt/maven-3.6.3/bin/mvn \
    && rm -f /tmp/nodesource_setup.sh /tmp/sonar-scanner.zip \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/data-service
COPY app.py ./app.py
COPY td_pipeline/requirements.txt /tmp/td-requirements.txt
RUN sed -i '/^pytest$/d; /^huggingface_hub$/d; /^pyarrow$/d; /^polars$/d' /tmp/td-requirements.txt \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install -r /tmp/td-requirements.txt fastapi uvicorn

ENV PATH="/opt/venv/bin:${PATH}"
COPY td_pipeline/ ./td_pipeline/
COPY trace_codecharta_project/ ./trace_codecharta_project/
ENV PYTHONPATH=/srv/data-service:/srv/data-service/td_pipeline:/srv/data-service/trace_codecharta_project
ENV JAVA8_HOME=/usr/lib/jvm/temurin-8-jdk-amd64 \
    JAVA17_BIN=/usr/lib/jvm/temurin-17-jdk-amd64/bin/java \
    MAVEN_BIN=/opt/maven-3.6.3/bin/mvn \
    SONAR_SCANNER=/opt/sonar-scanner/bin/sonar-scanner \
    HOME=/tmp

RUN useradd --create-home --uid 10002 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /srv/data-service /data
USER 10002:10002
EXPOSE 8001
CMD ["python3", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8001"]
