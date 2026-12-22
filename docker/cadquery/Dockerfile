FROM python:3.12-slim

ARG USER_UID=1000
ARG GROUP_GID=1000
ARG UGNAME=app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglu1-mesa \
        libglib2.0-0 \
        libgomp1 \
        libsm6 \
        libxext6 \
        libxrender1 \
        libxi6 \
        libfontconfig1 \
        libfreetype6 \
        libexpat1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir cadquery

RUN groupadd -g ${GROUP_GID} ${UGNAME} && \
    useradd -u ${USER_UID} -g ${GROUP_GID} -m -s /bin/bash ${UGNAME}

WORKDIR /app

COPY --chown=${UGNAME}:${UGNAME} test.py assembly_drawing.py /app/

RUN chown -R ${UGNAME}:${UGNAME} /app

USER ${UGNAME}

CMD ["python", "test.py"]
