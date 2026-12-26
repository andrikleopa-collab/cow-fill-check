FROM python:3.12-slim
WORKDIR /app
COPY *.py example.json ./
USER nobody
CMD ["python", "-m", "unittest", "discover", "-v"]
