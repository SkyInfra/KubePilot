FROM python:3.12-alpine
WORKDIR /app
COPY store.py telemetry.py .
USER 65532:65532
EXPOSE 8080
CMD ["python", "-B", "store.py"]
