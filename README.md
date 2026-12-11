# Computação Distribuída: Algoritmo Genético em Modelo de Ilhas com gRPC e Relógios de Lamport

Repositório do trabalho de Computação Distribuída. O projeto implementa um **Algoritmo Genético Distribuído (AGD)** no modelo de ilhas sobre uma topologia em anel descentralizado, com comunicação remota via **gRPC**, ordenação causal através de **Relógios Lógicos de Lamport**, mecanismos de **tolerância a falhas** (*timeout*, retentativas com *backoff* e desvio/*bypass* no anel) e coleta de métricas para comparação com uma execução sequencial na minimização da função contínua *Sphere*.

## Tecnologias e Requisitos

* **Python 3.12+**
* **gRPC / Protocol Buffers** (`grpcio`, `grpcio-tools`)

---

## Estrutura do Projeto

* `genetic.proto` — Contrato do serviço gRPC (`MigrationService`), mensagens de migração e atualização do timestamp lógico.
* `genetic_pb2.py` e `genetic_pb2_grpc.py` — Código gerado automaticamente a partir do `genetic.proto`.
* `node.py` — Nó autônomo do anel com motor genético local, servidor/cliente gRPC, relógio lógico de Lamport, tratamento de falhas com *bypass* e exportação de métricas em JSON.
* `sequential.py` — Execução sequencial em processo único (*baseline* de desempenho) com população global equivalente.
* `README.md` — Documentação de configuração, execução, testes e envio ao Git.

---

## Instruções de Configuração e Execução

### 1. Configuração do Ambiente e Compilação do Protobuf

Abra o terminal na pasta do projeto (`Codigo`), crie e ative o ambiente virtual, instale as dependências e compile o arquivo `genetic.proto`:
# Criar o ambiente virtual
python -m venv venv

# Ativar o ambiente virtual (PowerShell / Windows)
.\venv\Scripts\Activate.ps1

# Ativar o ambiente virtual (CMD / Windows)
venv\Scripts\activate.bat

# Atualizar o pip e instalar as dependências
python -m pip install --upgrade pip
pip install grpcio grpcio-tools

# Compilar o contrato genetic.proto
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. genetic.proto

2. Execução Distribuída Normal (Anel com 3 Nós)
Abra 3 terminais na pasta do projeto (com o venv ativado em cada um) e execute os nós passando <node_id> <sua_porta> <lista_de_portas_do_anel>:
# Terminal 1 - Nó 1
python node.py 1 50051 50051 50052 50053

# Terminal 2 - Nó 2
python node.py 2 50052 50051 50052 50053

# Terminal 3 - Nó 3
python node.py 3 50053 50051 50052 50053

Ao final da execução, cada nó salva suas métricas em metrics_node_1.json, metrics_node_2.json e metrics_node_3.json.

3. Execução Sequencial (Baseline para Análise de Desempenho)
Para comparar o desempenho e a convergência frente a uma execução em um único processo (com população total equivalente de 150 indivíduos):

# Execução Sequencial (Baseline para Análise de Desempenho)
python sequential.py 150
