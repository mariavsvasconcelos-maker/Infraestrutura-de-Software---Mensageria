"""
Produtor de pedidos de guia do Rota Vital.

Publica 20 pedidos validos (R-001 a R-020) e 1 pedido invalido,
sem requisicaoId, que o consumidor nunca consegue processar.

Uso:
    python produtor.py                  # publica na fila "guias"
    python produtor.py guias-com-dlq    # (extra) publica em outra fila
"""
import json
import sys

import boto3

FILA = sys.argv[1] if len(sys.argv) > 1 else "guias"

# Cliente SQS apontando para o ElasticMQ local (credenciais falsas).
sqs = boto3.client(
    "sqs", endpoint_url="http://localhost:9324", region_name="us-east-1",
    aws_access_key_id="x", aws_secret_access_key="x")
url = sqs.get_queue_url(QueueName=FILA)["QueueUrl"]

# 20 pedidos validos
for i in range(1, 21):
    pedido = {"requisicaoId": f"R-{i:03d}", "hospital": "H-Recife"}
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps(pedido))
    print("enviada:", pedido)

# 1 pedido invalido: falta o requisicaoId
invalido = {"hospital": "H-Recife"}
sqs.send_message(QueueUrl=url, MessageBody=json.dumps(invalido))
print("enviada:", invalido, "<- invalida")

print(f"21 mensagens enviadas para a fila '{FILA}'")
