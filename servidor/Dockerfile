# NO PROBADO. Contenedor Windows (el host debe ser build 26100 o superior).
FROM python:3.12-windowsservercore-ltsc2025
WORKDIR C:/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
ENV BALGRES_DATA=C:/datos
EXPOSE 8089
CMD ["python", "-m", "uvicorn", "app.main:desde_entorno", "--factory", "--host", "0.0.0.0", "--port", "8089"]
