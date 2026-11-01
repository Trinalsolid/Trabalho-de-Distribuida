# Computação Distribuído: Algoritmo Genético em Modelo de Ilhas com gRPC e Relógios de Lamport

Repositório do trabalho de Computação Distribuídos. O projeto implementa um **Algoritmo Genético Distribuído** utilizando topologia em anel P2P, comunicação síncrona via **gRPC**, e sincronização causal de eventos através de **Relógios Lógicos de Lamport**.

##
* **Python 3.12+**
* **gRPC / Protocol Buffers** (`grpcio`, `grpcio-tools`)

---

## Instruções de Configuração e Execução

### 1. Pré-requisitos
Certifique-se de ter o Python instalado na sua máquina. Abra o terminal na pasta do projeto e configure o ambiente virtual:

```bash
# Criar o ambiente virtual
python -m venv venv

# Ativar o ambiente virtual (PowerShell / Windows)
.\venv\Scripts\Activate

# Ativar o ambiente virtual (CMD / Windows)
venv\Scripts\activate.bat

# Instalar os pacotes para compilar e rodar o algoritmo
python -m pip install --upgrade pip
pip install grpcio grpcio-tools

#após instalar os pacotes compileo código com:
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. genetic.proto

#abra mais 2 terminais separados e execute 
python node.py 1 50051 localhost 50052

python node.py 2 50052 localhost 50051