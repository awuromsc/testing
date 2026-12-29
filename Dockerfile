FROM python:3.11-slim
WORKDIR /opt/card
COPY . .
ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 3000
CMD ["python", "-u", "main.py"]
