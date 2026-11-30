FROM python:3.12-slim
WORKDIR /app
COPY app.py index.html style.css app.js ./
CMD ["python", "app.py"]
