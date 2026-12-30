FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[api]"
USER 10001
EXPOSE 8000
CMD ["uvicorn","pact_verify.api:app","--host","0.0.0.0","--no-access-log"]
