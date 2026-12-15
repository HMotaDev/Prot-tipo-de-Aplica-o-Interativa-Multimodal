FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
# A chave entra em tempo de execução: docker run --env-file .env -p 8501:8501 assistente-contratacoes
CMD ["streamlit", "run", "app/assistente.py", "--server.address=0.0.0.0", "--server.port=8501"]
