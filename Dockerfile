# InfraBuddy Lambda container image; runtime matches pyproject.toml.
FROM public.ecr.aws/lambda/python:3.12

WORKDIR ${LAMBDA_TASK_ROOT}
COPY . .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir ".[chatops]"

CMD ["server.handler"]
