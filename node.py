import sys
import time
import json
import random
import threading
from concurrent import futures
import grpc

import genetic_pb2
import genetic_pb2_grpc

# ==========================================
# PARÂMETROS DO ALGORITMO GENÉTICO
# ==========================================
DIMENSIONS = 10
BOUNDS = (-5.0, 5.0)
POP_SIZE = 50             # Tamanho da subpopulação por ilha
MAX_GENERATIONS = 200
MIGRATION_INTERVAL = 20   # Migra a cada 20 gerações
MIGRATION_COUNT = 5       # Envia os 5 melhores indivíduos
MUTATION_RATE = 0.1
MUTATION_SIGMA = 0.2
RPC_TIMEOUT = 1.5         # Timeout em segundos para detecção de falha
MAX_RETRIES = 2           # Tentativas antes de acionar bypass


def sphere_function(genes):
    return sum(x ** 2 for x in genes)


class IslandNode(genetic_pb2_grpc.MigrationServiceServicer):
    def __init__(self, node_id, port, ring_ports):
        self.node_id = node_id
        self.port = port
        self.ring_ports = ring_ports
        self.lamport_clock = 0
        self.lock = threading.Lock()

        # Estatísticas e Métricas para o Relatório
        self.stats = {
            "node_id": node_id,
            "port": port,
            "pop_size": POP_SIZE,
            "max_generations": MAX_GENERATIONS,
            "migrations_sent": 0,
            "migrations_received": 0,
            "failures_detected": 0,
            "bypasses_executed": 0,
            "fitness_history": [],
            "execution_time_sec": 0.0,
            "final_best_fitness": None,
            "final_lamport_clock": 0,
        }

        # Inicializa população aleatória
        self.population = [
            [random.uniform(*BOUNDS) for _ in range(DIMENSIONS)]
            for _ in range(POP_SIZE)
        ]

    def increment_clock(self, received_ts=None):
        with self.lock:
            if received_ts is not None:
                self.lamport_clock = max(self.lamport_clock, received_ts) + 1
            else:
                self.lamport_clock += 1
            return self.lamport_clock

    def get_ordered_targets(self):
        """Retorna a lista de portas sucessoras na ordem do anel."""
        idx = self.ring_ports.index(self.port)
        n = len(self.ring_ports)
        # Ordem circular começando pelo próximo nó e excluindo a própria porta
        return [self.ring_ports[(idx + offset) % n] for offset in range(1, n)]

    # ==========================================
    # SERVIDOR gRPC (Recebimento de Migrantes)
    # ==========================================
    def SendMigrants(self, request, context):
        local_ts = self.increment_clock(request.lamport_timestamp)
        incoming = [list(ind.genes) for ind in request.migrants]

        with self.lock:
            # Ordena população atual (pior para melhor) e substitui os piores
            self.population.sort(key=sphere_function, reverse=True)
            replace_count = min(len(incoming), len(self.population))
            for i in range(replace_count):
                self.population[i] = incoming[i]
            self.stats["migrations_received"] += 1

        print(
            f"[Nó {self.node_id} | Lamport={local_ts}] "
            f"Recebeu {len(incoming)} migrantes do Nó {request.sender_id}."
        )
        return genetic_pb2.MigrationResponse(
            success=True, receiver_lamport_timestamp=local_ts
        )

    # ==========================================
    # CLIENTE gRPC COM TOLERÂNCIA A FALHAS (BYPASS)
    # ==========================================
    def migrate_to_ring(self, best_individuals):
        targets = self.get_ordered_targets()
        migrants_proto = [
            genetic_pb2.Individual(genes=ind, fitness=sphere_function(ind))
            for ind in best_individuals
        ]

        for hop_index, target_port in enumerate(targets):
            target_addr = f"localhost:{target_port}"

            for attempt in range(1, MAX_RETRIES + 1):
                send_ts = self.increment_clock()
                try:
                    with grpc.insecure_channel(target_addr) as channel:
                        stub = genetic_pb2_grpc.MigrationServiceStub(channel)
                        request = genetic_pb2.MigrationRequest(
                            sender_id=self.node_id,
                            lamport_timestamp=send_ts,
                            migrants=migrants_proto,
                        )
                        response = stub.SendMigrants(request, timeout=RPC_TIMEOUT)
                        self.increment_clock(response.receiver_lamport_timestamp)

                        with self.lock:
                            self.stats["migrations_sent"] += 1
                            if hop_index > 0:
                                self.stats["bypasses_executed"] += 1

                        if hop_index > 0:
                            print(
                                f"[Nó {self.node_id} | Lamport={self.lamport_clock}] "
                                f"FAILOVER: Migrantes redirecionados com sucesso para porta {target_port}!"
                            )
                        else:
                            print(
                                f"[Nó {self.node_id} | Lamport={self.lamport_clock}] "
                                f"Migrantes enviados para porta {target_port}."
                            )
                        return True

                except grpc.RpcError as e:
                    with self.lock:
                        self.stats["failures_detected"] += 1
                    print(
                        f"[Nó {self.node_id} | Lamport={self.lamport_clock}] "
                        f"FALHA ao contatar porta {target_port} (tentativa {attempt}/{MAX_RETRIES}): {e.code().name}"
                    )
                    time.sleep(0.3 * attempt)  # Backoff leve antes de tentar novamente

            print(
                f"[Nó {self.node_id}] Porta {target_port} considerada INATIVA. "
                f"Acionando bypass para o próximo nó do anel..."
            )

        print(f"[Nó {self.node_id}] ALERTA: Todos os nós vizinhos estão inacessíveis. Evoluindo isoladamente.")
        return False

    # ==========================================
    # MOTOR GENÉTICO LOCAL
    # ==========================================
    def tournament_selection(self, pop, k=3):
        candidates = random.sample(pop, k)
        return min(candidates, key=sphere_function)

    def crossover(self, p1, p2):
        alpha = random.random()
        return [alpha * g1 + (1 - alpha) * g2 for g1, g2 in zip(p1, p2)]

    def mutate(self, ind):
        return [
            max(BOUNDS[0], min(BOUNDS[1], g + random.gauss(0, MUTATION_SIGMA)))
            if random.random() < MUTATION_RATE
            else g
            for g in ind
        ]

    def run_evolution(self):
        # Pequena pausa inicial para dar tempo de todos os servidores subirem
        time.sleep(3.0)
        start_time = time.perf_counter()

        for gen in range(1, MAX_GENERATIONS + 1):
            self.increment_clock()

            with self.lock:
                current_pop = [ind[:] for ind in self.population]

            current_pop.sort(key=sphere_function)
            best_ind = current_pop[0]
            best_fit = sphere_function(best_ind)

            if gen % 10 == 0 or gen == 1:
                self.stats["fitness_history"].append((gen, best_fit))

            # Elitismo (mantém os 2 melhores) + Reprodução
            next_pop = [current_pop[0][:], current_pop[1][:]]
            while len(next_pop) < POP_SIZE:
                p1 = self.tournament_selection(current_pop)
                p2 = self.tournament_selection(current_pop)
                child = self.mutate(self.crossover(p1, p2))
                next_pop.append(child)

            with self.lock:
                self.population = next_pop

            # Evento de Migração periódica
            if gen % MIGRATION_INTERVAL == 0:
                best_migrants = [ind[:] for ind in current_pop[:MIGRATION_COUNT]]
                self.migrate_to_ring(best_migrants)

            # Simula carga computacional realista por geração
            time.sleep(0.05)

        elapsed = time.perf_counter() - start_time
        with self.lock:
            self.population.sort(key=sphere_function)
            final_best = sphere_function(self.population[0])
            self.stats["execution_time_sec"] = round(elapsed, 4)
            self.stats["final_best_fitness"] = final_best
            self.stats["final_lamport_clock"] = self.lamport_clock

        filename = f"metrics_node_{self.node_id}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(self.stats, f, indent=4)

        print(
            f"\n=== [Nó {self.node_id}] CONCLUÍDO em {elapsed:.2f}s | "
            f"Melhor Fitness: {final_best:.6e} | Lamport Final: {self.lamport_clock} ==="
        )
        print(f"Métricas salvas em: {filename}")


def serve():
    if len(sys.argv) < 4:
        print("Uso: python node.py <node_id> <sua_porta> <porta_1> <porta_2> [porta_3 ...]")
        print("Exemplo (anel de 3 nós): python node.py 1 50051 50051 50052 50053")
        sys.exit(1)

    node_id = int(sys.argv[1])
    my_port = int(sys.argv[2])
    ring_ports = [int(p) for p in sys.argv[3:]]

    node = IslandNode(node_id, my_port, ring_ports)
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=5))
    genetic_pb2_grpc.add_MigrationServiceServicer_to_server(node, server)
    server.add_insecure_port(f"[::]:{my_port}")
    server.start()

    print(f"[Nó {node_id}] Servidor gRPC ativo na porta {my_port}. Anel configurado: {ring_ports}")

    try:
        node.run_evolution()
        # Mantém o servidor vivo por mais 5s para atender eventuais nós atrasados
        time.sleep(5.0)
    except KeyboardInterrupt:
        print(f"\n[Nó {node_id}] Encerrado manualmente.")
    finally:
        server.stop(0)


if __name__ == "__main__":
    serve()
