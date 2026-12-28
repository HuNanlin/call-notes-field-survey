FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py fieldnote.py ./
ENV PYTHONDONTWRITEBYTECODE=1 BIND_HOST=0.0.0.0 PORT=4176
USER 65534:65534
EXPOSE 4176
CMD ["python","app.py"]
