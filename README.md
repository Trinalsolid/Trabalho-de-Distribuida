# Computação Distribuída: Algoritmo Genético em Modelo de Ilhas com gRPC e Relógios de Lamport

Repositório do trabalho de Computação Distribuída. O projeto implementa um **Algoritmo Genético Distribuído (AGD)** no modelo de ilhas sobre uma topologia em anel descentralizado, com comunicação remota via **gRPC**, ordenação causal através de **Relógios Lógicos de Lamport**, mecanismos de **tolerância a falhas** (*timeout*, retentativas com *backoff* e desvio/*bypass* no anel) e coleta de métricas para comparação com uma execução sequencial na minimização da função contínua *Sphere*.

## Tecnologias e Requisitos

* **Python 3.12+** (testado em ambiente virtual `venv`)
* **gRPC / Protocol Buffers** (`grpcio`, `grpcio-tools`)

---

## Estrutura do Projeto

* `genetic.proto` — Contrato do serviço gRPC (`MigrationService`), mensagens de migração e atualização do timestamp lógico.
* `genetic_pb2.py` e `genetic_pb2_grpc.py` — Módulos gerados automaticamente a partir do `genetic.proto`.
* `node.py` — Nó autônomo do anel com motor genético local, servidor/cliente gRPC, relógio lógico de Lamport, tratamento de falhas com *bypass* e exportação de métricas em JSON.
* `sequential.py` — Execução sequencial em processo único (*baseline* de desempenho) com população global equivalente.
* `README.md` — Documentação de configuração, execução, testes e versionamento.

---

## Instruções de Configuração e Execução

### 1. Configuração do Ambiente e Compilação do Protobuf

Abra o terminal na pasta raiz do projeto, crie e ative o ambiente virtual, instale as dependências e compile o contrato `genetic.proto`:

```bash
# Criar o ambiente virtual
python -m venv venv

# Ativar o ambiente virtual (Windows - PowerShell)
.\venv\Scripts\Activate.ps1

# Ativar o ambiente virtual (Windows - CMD)
venv\Scripts\activate.bat

# Ativar o ambiente virtual (Linux / macOS)
source venv/bin/activate

# Atualizar o pip e instalar as dependências
python -m pip install --upgrade pip
pip install grpcio grpcio-tools

# Compilar o contrato genetic.proto (gera genetic_pb2.py e genetic_pb2_grpc.py)
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. genetic.proto
```

### 2. Execução Distribuída Normal (Anel com 3 Nós)
Abra 3 terminais na pasta do projeto (com o venv ativado em cada um) e inicie os nós em sequência — cada processo aguarda 3 segundos antes de iniciar a evolução para dar tempo de os demais servidores subirem:

```bash
# Terminal 1 - Nó 1 (porta 50051)
python node.py 1 50051 50051 50052 50053

# Terminal 2 - Nó 2 (porta 50052)
python node.py 2 50052 50051 50052 50053

# Terminal 3 - Nó 3 (porta 50053)
python node.py 3 50053 50051 50052 50053
```
Ao final das 200 gerações (e de mais 5 segundos de espera para encerramento gracioso do servidor), cada nó grava suas métricas em metrics_node_1.json, metrics_node_2.json e metrics_node_3.json.

### 3. Execução Sequencial (Baseline para Análise de Desempenho)
Para executar o algoritmo em um único processo sem comunicação em rede (com população total equivalente a 3 ilhas de 50 indivíduos = 150 indivíduos):

```bash
python sequential.py 150
```
### 4. Teste de Tolerância a Falhas (Queda / Interrupção de Nó)
Inicie os 3 nós normalmente conforme a Seção 2.
Durante a execução das gerações, pressione Ctrl + C no Terminal 2 (Nó 2, porta 50052) para simular a interrupção abrupta de um nó do anel.
Acompanhe nos demais terminais a detecção de falha (grpc.RpcError após RPC_TIMEOUT = 1.5s e MAX_RETRIES = 2 com backoff progressivo) e o redirecionamento automático dos migrantes (bypass) para o próximo nó ativo do anel.

### 5. Parâmetros Configuráveis no Código
Caso deseje inspecionar ou alterar os parâmetros do experimento, eles ficam concentrados no topo de node.py e sequential.py:
Espaço de busca e gerações: DIMENSIONS = 10, BOUNDS = (-5.0, 5.0), MAX_GENERATIONS = 200.
População e migração (node.py): POP_SIZE = 50 por ilha, MIGRATION_INTERVAL = 20 gerações, MIGRATION_COUNT = 5 melhores indivíduos.
Operadores genéticos: MUTATION_RATE = 0.1, MUTATION_SIGMA = 0.2, seleção por torneio ($k=3$) e elitismo dos 2 melhores indivíduos.
Tolerância a falhas (node.py): RPC_TIMEOUT = 1.5, MAX_RETRIES = 2.
