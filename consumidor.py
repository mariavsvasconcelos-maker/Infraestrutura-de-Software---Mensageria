"""
Consumidor da fila de guias do Rota Vital.

Fica em loop: retira mensagens da fila, gera a guia de transporte e,
SO DEPOIS de processar com sucesso, apaga a mensagem (a "confirmacao").
Se o processamento falhar, a mensagem NAO e apagada: ela fica invisivel
durante o visibility timeout (15 s) e depois volta para a fila.

Uso:
    python consumidor.py                  # le a fila "guias"
    python consumidor.py guias-com-dlq    # (extra) le outra fila
"""
import json
import os
import sys
import time

import boto3

sys.stdout.reconfigure(line_buffering=True)  # mostra cada linha na hora (Git Bash)

FILA = sys.argv[1] if len(sys.argv) > 1 else "guias"

# Cliente SQS apontando para o ElasticMQ local.
# As credenciais sao falsas: o ElasticMQ aceita qualquer valor.
sqs = boto3.client(
    "sqs", endpoint_url="http://localhost:9324", region_name="us-east-1",
    aws_access_key_id="x", aws_secret_access_key="x")
url = sqs.get_queue_url(QueueName=FILA)["QueueUrl"]


def agora():
    return time.strftime("%H:%M:%S")


def processar(pedido):
    """Gera a guia de transporte. Pedido sem requisicaoId e invalido."""
    if "requisicaoId" not in pedido:
        raise ValueError("mensagem sem requisicaoId")
    print(agora(), os.getpid(), "guia G-" + pedido["requisicaoId"], pedido.get("hospital"))


print(agora(), os.getpid(), f"consumidor ouvindo a fila '{FILA}'")

while True:
    # Long polling: espera ate 10 s por mensagens e traz ate 10 de cada vez.
    # Pede tambem o ApproximateReceiveCount (quantas vezes a mensagem ja foi entregue).
    resp = sqs.receive_message(
        QueueUrl=url, MaxNumberOfMessages=10, WaitTimeSeconds=10,
        MessageSystemAttributeNames=["ApproximateReceiveCount"])

    for m in resp.get("Messages", []):
        try:
            processar(json.loads(m["Body"]))
            # So chega aqui se processar() deu certo: agora sim apaga da fila.
            sqs.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])
        except Exception as e:
            # Nao apaga: a mensagem volta para a fila quando o visibility timeout acabar.
            print(agora(), os.getpid(), "falhou; volta para a fila:", e, m.get("Attributes"))
