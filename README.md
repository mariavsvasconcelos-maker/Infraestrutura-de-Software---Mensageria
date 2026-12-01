# Atividade Individual 2: Mensageria

**Infraestrutura de Software · ADS · CESAR School · 2026.2**

Uma fila compatível com o Amazon SQS, um produtor e dois consumidores gerando as **guias de transporte do Rota Vital**.

| | |
|---|---|
| **Caminho escolhido** | **A: ElasticMQ local** (roda no Docker e usa a mesma API do Amazon SQS) |
| **Linguagem** | Python + boto3 (SDK da AWS) |
| **Extra opcional feito** | Fila de mensagens mortas (DLQ) com `maxReceiveCount = 3` |
| **Vídeo** | _cole aqui o link do vídeo_ |

---

## Sumário

1. [A ideia em 1 minuto](#1-a-ideia-em-1-minuto)
2. [Estrutura do repositório](#2-estrutura-do-repositório)
3. [Pré-requisitos](#3-pré-requisitos)
4. [Como rodar (passo a passo)](#4-como-rodar-passo-a-passo)
5. [Resultados e evidências](#5-resultados-e-evidências)
6. [Extra: fila de mensagens mortas (DLQ)](#6-extra-fila-de-mensagens-mortas-dlq)
7. [Perguntas (responder no README)](#7-perguntas-responder-no-readme)
8. [Uso de IA](#8-uso-de-ia)
9. [Referências](#9-referências)

---

## 1. A ideia em 1 minuto

O hospital não chama o emissor de guias diretamente. O **produtor** deixa os pedidos numa **fila**, e os **consumidores** retiram, processam e só então confirmam (apagam) cada mensagem.

```mermaid
flowchart LR
    P["produtor.py<br/>20 pedidos válidos<br/>+ 1 inválido"] -->|send_message| F[("Fila guias<br/>ElasticMQ :9324<br/>VisibilityTimeout = 15 s")]
    F -->|receive_message| A["consumidor.py<br/>terminal A"]
    F -->|receive_message| B["consumidor.py<br/>terminal B"]
    A -.->|"delete_message<br/>(só se deu certo)"| F
    B -.->|"delete_message<br/>(só se deu certo)"| F
```

As quatro ideias da atividade, e onde cada uma aparece:

| Ideia | Onde ver |
|---|---|
| A mensagem só sai da fila quando o consumidor confirma | [consumidor.py:56](consumidor.py#L56): o `delete_message` vem **depois** do `processar` |
| Vários consumidores dividem o trabalho | [Seção 5.4](#54-passo-52-dois-consumidores): 10 guias para cada consumidor |
| A fila padrão entrega pelo menos uma vez | [Pergunta 3](#pergunta-3) |
| Uma falha faz a mensagem voltar depois do visibility timeout | [Seção 5.3](#53-passo-51-um-consumidor): a mensagem inválida volta a cada 15 s |

---

## 2. Estrutura do repositório

```
.
├── README.md                     <- este arquivo (como rodar, resultados, respostas, uso de IA)
├── requirements.txt              <- dependência Python (boto3)
├── produtor.py                   <- publica 20 pedidos válidos + 1 inválido
├── consumidor.py                 <- gera a guia e SÓ ENTÃO apaga a mensagem
├── dlq/
│   └── atributos-guias-com-dlq.json   <- (extra) fila com DLQ e maxReceiveCount = 3
└── evidencias/
    ├── 01-elasticmq-no-ar.png ... 09-dlq-mensagem-morta.png   <- prints de cada etapa
    └── logs/                     <- saída completa, em texto, de cada etapa
```

### O que mudei em relação ao código do enunciado

A lógica é **a mesma do PDF**: `processar()`, depois `delete_message()`; se der erro, não apaga. Só acrescentei coisas que ajudam a enxergar o que acontece:

| Mudança | Por quê |
|---|---|
| Horário (`HH:MM:SS`) no começo de cada linha do consumidor | Para provar que a mensagem inválida volta **a cada 15 s** |
| Nome da fila opcional na linha de comando (`python consumidor.py guias-com-dlq`) | Para reaproveitar o mesmo código no extra da DLQ. Sem argumento, usa `guias` |
| O produtor imprime cada mensagem enviada | Para evidenciar que a mensagem inválida foi publicada |
| `sys.stdout.reconfigure(line_buffering=True)` | No Git Bash, o Python pode segurar as linhas e mostrar tudo de uma vez só no final; com isso cada linha aparece na hora |

---

## 3. Pré-requisitos

| Ferramenta | Versão usada | Para quê |
|---|---|---|
| Docker Desktop | 29.2.1 | Rodar o ElasticMQ |
| ElasticMQ (`softwaremill/elasticmq-native`) | 1.7.1 | A fila compatível com o SQS |
| AWS CLI v2 | 2.43.0 | Criar e inspecionar a fila |
| Python | 3.14.0 | Rodar o produtor e o consumidor (o enunciado sugere 3.12; funciona igual) |
| boto3 | 1.44.17 | SDK da AWS para Python |

Sistema: Windows 11, com todos os comandos no **Git Bash**, como o enunciado recomenda.

---

## 4. Como rodar (passo a passo)

Vamos usar **4 terminais Git Bash**, todos abertos na pasta do projeto:

| Terminal | O que roda |
|---|---|
| 1 | ElasticMQ (fica rodando) |
| 2 | AWS CLI e o primeiro consumidor |
| 3 | O segundo consumidor (Passo 5.2) |
| 4 | Produtor |

### 4.1 Preparar o Python (só na primeira vez)

```bash
python -m venv .venv
source .venv/Scripts/activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

> Em todo terminal novo que for rodar Python, ative o ambiente de novo com `source .venv/Scripts/activate`.

### 4.2 Subir a fila (terminal 1, deixe rodando)

```bash
docker run --rm --name elasticmq -p 9324:9324 softwaremill/elasticmq-native
```

Quando aparecer `=== ElasticMQ server (1.7.1) started ... ===`, a fila está no ar. Print: [01-elasticmq-no-ar.png](evidencias/01-elasticmq-no-ar.png).

### 4.3 Criar a fila `guias` com visibility timeout de 15 s (terminal 2)

```bash
# Credenciais falsas: o ElasticMQ aceita qualquer valor, mas a CLI exige que existam
export AWS_ACCESS_KEY_ID=x AWS_SECRET_ACCESS_KEY=x AWS_DEFAULT_REGION=us-east-1

aws sqs create-queue --queue-name guias --attributes VisibilityTimeout=15 \
    --endpoint-url http://localhost:9324

# Conferir o visibility timeout
aws sqs get-queue-attributes --queue-url http://localhost:9324/000000000000/guias \
    --attribute-names VisibilityTimeout --endpoint-url http://localhost:9324
```

A CLI devolve `"QueueUrl": "http://localhost:9324/000000000000/guias"` e depois `"VisibilityTimeout": "15"`. Print: [02-fila-criada.png](evidencias/02-fila-criada.png).

### 4.4 Passo 5.1: um consumidor

```bash
python consumidor.py      # terminal 2
python produtor.py        # terminal 4 (depois que o consumidor já estiver ouvindo)
```

**O que esperar:** as 20 guias (`G-R-001` a `G-R-020`) aparecem no consumidor, e a mensagem inválida aparece como `falhou; volta para a fila` **a cada 15 s**, com `ApproximateReceiveCount` subindo (1, 2, 3...). Para parar o consumidor, use `Ctrl+C`.

### 4.5 Limpar a fila antes do próximo teste

A mensagem inválida nunca é apagada, então ela continua na fila. Para começar o Passo 5.2 do zero:

```bash
aws sqs purge-queue --queue-url http://localhost:9324/000000000000/guias \
    --endpoint-url http://localhost:9324
```

### 4.6 Passo 5.2: dois consumidores

```bash
python consumidor.py      # terminal 2 (anote o PID que aparece)
python consumidor.py      # terminal 3 (outro PID)
python produtor.py        # terminal 4
```

**O que esperar:** as guias se dividem entre os dois PIDs, e a mensagem inválida continua voltando, às vezes em um consumidor, às vezes no outro.

### 4.7 Desligar tudo

Use `Ctrl+C` nos consumidores e no ElasticMQ (ou rode `docker stop elasticmq`). O ElasticMQ guarda as filas **em memória** e o contêiner foi iniciado com `--rm`. Por isso, ao desligar, as filas somem, e na próxima vez é preciso repetir o passo 4.3.

---

## 5. Resultados e evidências

Todos os prints estão em [evidencias/](evidencias/), e a saída completa de cada etapa, em texto, está em [evidencias/logs/](evidencias/logs/).

### 5.1 Fila no ar e criada com visibility timeout

| ElasticMQ no ar | Fila criada com `VisibilityTimeout = 15` |
|---|---|
| ![ElasticMQ no ar](evidencias/01-elasticmq-no-ar.png) | ![Fila criada](evidencias/02-fila-criada.png) |

### 5.2 Produtor: 21 mensagens, incluindo a inválida

![Produtor](evidencias/03-produtor.png)

### 5.3 Passo 5.1: um consumidor

![Um consumidor](evidencias/04-um-consumidor.png)

- As **20 guias** foram geradas (G-R-001 a G-R-020), em ordem.
- A mensagem inválida voltou **exatamente a cada 15 segundos**:

| Horário | `ApproximateReceiveCount` | Tempo desde a entrega anterior |
|---|---|---|
| 15:47:49 | 1 | — |
| 15:48:04 | 2 | 15 s |
| 15:48:19 | 3 | 15 s |
| 15:48:34 | 4 | 15 s |

Depois de parar o consumidor, consultei a fila: `ApproximateNumberOfMessages = 0` e `ApproximateNumberOfMessagesNotVisible = 1`. Ou seja, as 20 mensagens válidas foram apagadas e só sobrou a inválida, "escondida" enquanto o visibility timeout não acabava. Print: [05-estado-da-fila-e-purge.png](evidencias/05-estado-da-fila-e-purge.png).

### 5.4 Passo 5.2: dois consumidores

![Dois consumidores](evidencias/06-dois-consumidores.png)

| | Consumidor A (PID 21236) | Consumidor B (PID 22988) |
|---|---|---|
| Guias geradas | R-001, R-003, R-005 ... R-019 (**ímpares**) | R-002, R-004, R-006 ... R-020 (**pares**) |
| Total | 10 | 10 |
| Mensagem inválida | 1ª entrega (15:49:16) | 2ª, 3ª e 4ª entregas (15:49:31, 15:49:46, 15:50:01) |

- **Divisão:** cada mensagem foi entregue a **um só** consumidor, e o trabalho ficou meio a meio. Nesta execução a divisão saiu alternada (ímpares e pares), mas isso não é regra: em outra execução pode sair diferente.
- **Ordem:** cada terminal viu as suas mensagens em ordem crescente, mas **não existe uma ordem única** entre os dois. G-R-001 e G-R-002 foram geradas no mesmo segundo, em processos diferentes, e não dá para dizer qual ficou pronta primeiro.
- **Reentrega:** a mensagem inválida passou do consumidor A para o B. Quando o visibility timeout acaba, ela vai para quem estiver pedindo mensagens naquele momento.

---

## 6. Extra: fila de mensagens mortas (DLQ)

Criei uma DLQ (`guias-dlq`) e uma fila principal (`guias-com-dlq`) configurada para mandar para a DLQ a mensagem que for recebida mais de **3** vezes sem ser apagada:

```bash
aws sqs create-queue --queue-name guias-dlq --endpoint-url http://localhost:9324
aws sqs create-queue --queue-name guias-com-dlq \
    --attributes file://dlq/atributos-guias-com-dlq.json \
    --endpoint-url http://localhost:9324

python consumidor.py guias-com-dlq     # um terminal
python produtor.py guias-com-dlq       # outro terminal

# depois de ~1 minuto, ver o que ficou na DLQ:
aws sqs receive-message --queue-url http://localhost:9324/000000000000/guias-dlq \
    --query "Messages[].Body" --endpoint-url http://localhost:9324
```

O arquivo [dlq/atributos-guias-com-dlq.json](dlq/atributos-guias-com-dlq.json) contém o `VisibilityTimeout` e a `RedrivePolicy` (`deadLetterTargetArn` + `maxReceiveCount: 3`).

**Resultado:** a mensagem inválida falhou 3 vezes (contagem 1, 2, 3, de 15 em 15 s) e, na tentativa seguinte, o ElasticMQ a moveu para a DLQ. A fila principal ficou vazia, e a mensagem `{"hospital": "H-Recife"}` ficou guardada na `guias-dlq`.

| Criação | Consumidor (3 falhas e para) | Mensagem na DLQ |
|---|---|---|
| ![](evidencias/07-dlq-criacao.png) | ![](evidencias/08-dlq-consumidor.png) | ![](evidencias/09-dlq-mensagem-morta.png) |

---

## 7. Perguntas (responder no README)

### Pergunta 1

> **Por que o consumidor só apaga a mensagem depois de processar? O que aconteceria se apagasse antes?**

Apagar a mensagem é o jeito de o consumidor avisar a fila: **"pronto, terminei"**.

- **Apagando depois, como fiz:** se der algum problema no meio do caminho (um erro, o programa fechar, o computador desligar), a mensagem **continua na fila**. Depois de 15 segundos ela volta e alguém tenta de novo. **Nenhum pedido se perde.**
- **Se apagasse antes:** a mensagem sairia da fila assim que fosse lida. Se o processamento desse errado depois disso, o pedido do hospital **sumiria para sempre**, e a guia nunca seria emitida.

**No meu teste:** a mensagem inválida deu erro no `processar()`, então a linha do `delete_message` ([consumidor.py:56](consumidor.py#L56)) nunca rodou. Por isso ela continuou na fila.

### Pergunta 2

> **Com dois consumidores, como as mensagens se dividiram? A ordem foi mantida? O que a documentação do SQS diz sobre ordem nas filas padrão?**

**Como se dividiram:** meio a meio, 10 para cada.

| Consumidor A (PID 21236) | Consumidor B (PID 22988) |
|---|---|
| Guias ímpares: R-001, R-003, R-005 ... R-019 | Guias pares: R-002, R-004, R-006 ... R-020 |

Nenhuma guia saiu repetida, porque, enquanto um consumidor está com uma mensagem, o outro não a enxerga.

**A ordem foi mantida?** Não totalmente. Cada consumidor recebeu as suas mensagens em ordem, mas os dois trabalham **ao mesmo tempo**. Por isso não dá para garantir que a guia G-R-001 ficou pronta antes da G-R-002.

**O que diz a documentação do SQS:** a fila padrão **tenta** manter a ordem ("best-effort ordering"), mas **não garante**: às vezes as mensagens chegam fora de ordem. Quando a ordem é obrigatória, o certo é usar uma **fila FIFO** (*First In, First Out*: o primeiro que entra é o primeiro que sai).

### Pergunta 3

> **A fila padrão garante entrega pelo menos uma vez, e a mesma mensagem pode chegar duas vezes. O que isso exige do consumidor? Como vocês o tornariam idempotente?**

**O que exige:** o consumidor precisa aguentar receber a **mesma mensagem mais de uma vez** sem causar problema. Um exemplo de como isso acontece: o consumidor gera a guia, mas fecha antes de apagar a mensagem. Ela volta e é processada de novo.

**Idempotente** quer dizer que fazer a mesma coisa uma vez ou várias vezes dá o **mesmo resultado**. Aqui, isso significa que o mesmo pedido nunca pode gerar duas guias.

**Como eu faria:**

1. Usar o `requisicaoId` como a "identidade" de cada pedido.
2. Guardar num banco de dados as guias já emitidas, com o `requisicaoId` marcado como **único**. Assim o banco não aceita duas guias para o mesmo pedido, mesmo que dois consumidores tentem ao mesmo tempo.
3. Antes de gerar a guia, verificar se ela já existe. **Se já existir, não gera de novo:** só apaga a mensagem e segue.

**Exemplo:** se a mensagem do pedido R-001 chegar duas vezes, a primeira entrega gera a guia G-R-001. Na segunda, o consumidor vê que a guia já existe e só confirma (apaga a mensagem).

### Pergunta 4

> **Expliquem o visibility timeout com o que viram na mensagem inválida. Para que serve uma DLQ?**

**Visibility timeout** (tempo de invisibilidade): quando um consumidor pega uma mensagem, ela **não sai da fila**. Ela só fica **escondida** dos outros por um tempo, que aqui é de 15 segundos.

- Se o consumidor apagar a mensagem nesse tempo, ela sai da fila.
- Se não apagar, ela **volta a aparecer** e é entregue de novo.

**O que vi na mensagem inválida:** ela falhou e voltou **exatamente a cada 15 segundos**, e a contagem de entregas foi subindo:

| Horário | Entrega número (`ApproximateReceiveCount`) |
|---|---|
| 15:47:49 | 1 |
| 15:48:04 | 2 |
| 15:48:19 | 3 |
| 15:48:34 | 4 |

Com dois consumidores, ela passou de um para o outro: quem estivesse pedindo mensagens na hora em que ela voltou ficou com ela.

**Para que serve a DLQ:** a mensagem inválida **nunca** vai dar certo, então ficaria voltando para sempre. A **DLQ** (*Dead Letter Queue*, ou fila de mensagens mortas) é uma fila separada para onde vão as mensagens que já falharam muitas vezes. Ela **tira a mensagem problemática do caminho** e a guarda para alguém analisar depois.

**No meu teste (extra):** configurei a DLQ com limite de 3 tentativas. A mensagem inválida falhou 3 vezes e depois foi movida para a fila `guias-dlq` ([seção 6](#6-extra-fila-de-mensagens-mortas-dlq)).

### Pergunta 5

> **No Rota Vital, qual a diferença entre o hospital chamar a emissão de guia diretamente (síncrono) e passar por uma fila (assíncrono)? O que se ganha e o que se perde?**

**A diferença:**

- **Síncrono (direto):** o hospital pede a guia e **fica esperando** a resposta. É como uma **ligação telefônica**: só funciona se o outro lado atender na hora.
- **Assíncrono (com fila):** o hospital **deixa o pedido na fila** e continua o trabalho, e a guia é gerada logo depois. É como **deixar um recado**: o recado fica guardado até alguém pegar.

**O que se ganha usando a fila:**

- **Nenhum pedido se perde**, mesmo se o sistema de guias estiver fora do ar: os pedidos esperam na fila.
- **Aguenta picos:** se chegarem muitos pedidos de uma vez, eles esperam a vez na fila em vez de derrubar o sistema.
- **Fica fácil crescer:** é só ligar mais consumidores, como fiz com dois.
- **Tenta de novo sozinha** quando dá erro, e a DLQ separa as mensagens que nunca vão dar certo.

**O que se perde usando a fila:**

- **Não tem resposta na hora:** o hospital precisa de outro jeito de saber que a guia ficou pronta, por exemplo consultando depois ou recebendo um aviso.
- **Dá mais trabalho:** é preciso cuidar de mensagens repetidas (pergunta 3), da ordem (pergunta 2) e da DLQ (pergunta 4).

**Minha conclusão:** no Rota Vital a fila vale a pena, porque o mais importante é que **nenhum pedido de transporte de paciente se perca**, mesmo se o sistema de guias cair.

---

## 8. Uso de IA

Declaração conforme a PO-CESAR-021.

| | |
|---|---|
| **Ferramenta** | Claude Code (Anthropic), modelo Claude Opus 5.5, usado dentro do VS Code |
| **Finalidade** | Instalar e configurar o ambiente (AWS CLI v2, ambiente Python, ElasticMQ no Docker). Adaptar o código do enunciado (horário nas linhas, nome da fila opcional). Executar os cenários do Passo 5 e o extra da DLQ, guardando as saídas em `evidencias/logs/`. Gerar as imagens de `evidencias/` a partir dessas saídas reais. Rascunhar este README e as respostas. |
| **Como validei** | Conferi nos logs cada resultado esperado: 20 guias geradas, a mensagem inválida voltando de 15 em 15 s com o `ApproximateReceiveCount` subindo, a divisão 10/10 entre os dois PIDs e a mensagem indo para a DLQ depois de 3 falhas. Comparei o comportamento com a documentação da AWS (visibility timeout, filas padrão e DLQ). Reli o código linha a linha para conseguir explicá-lo. Revisei as respostas e as reescrevi com as minhas palavras. Refiz o fluxo do zero na gravação do vídeo. |

> Observação: as imagens em `evidencias/` foram geradas a partir das saídas reais da execução na minha máquina (em 01/12/2026), que estão completas em `evidencias/logs/`.

---

## 9. Referências

- ElasticMQ: <https://github.com/softwaremill/elasticmq>
- AWS CLI v2, instalação: <https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html>
- Visibility timeout: <https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html>
- Filas padrão (entrega pelo menos uma vez, ordem): <https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues.html>
- Filas de mensagens mortas: <https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html>
- Lambda com SQS: <https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html>
