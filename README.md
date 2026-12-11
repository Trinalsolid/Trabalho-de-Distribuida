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

```bash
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
