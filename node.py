import sys
import time
import random
import threading
import grpc
import genetic_pb2
import genetic_pb2_grpc
from concurrent import futures

# --- FUNÇÃO DE AVALIAÇÃO (Exemplo: Minimizar a função Sphere: f(x) = sum(xi^2)) ---
def evaluate(genes):
    return sum(g ** 2 for g in genes)

class MigrationServicer(genetic_pb2_grpc.MigrationServiceServicer):
    def __init__(self, node_instance):
        self.node = node_instance

    def SendMigrants(self, request, context):
        with self.node.lock:
            # Regra de atualização do Relógio de Lamport ao receber mensagem:
            # L = max(L_local, L_recebido) + 1
            self.node.lamport_clock = max(self.node.lamport_clock, request.lamport_timestamp) + 1
            
            print(f"\n[Nó {self.node.node_id}] 📥 Recebidos {len(request.migrants)} migrantes do Nó {request.sender_id} | Lamport Clock atualizado: {self.node.lamport_clock}")

            # Injeta os migrantes recebidos substituindo os piores indivíduos da população local
            for ind_proto in request.migrants:
                new_ind = {'genes': list(ind_proto.genes), 'fitness': ind_proto.fitness}
                # Substitui o pior indivíduo atual
                self.node.population[-1] = new_ind
            
            # Reordena a população pelo fitness (menor é melhor para minimização)
            self.node.population.sort(key=lambda x: x['fitness'])

            return genetic_pb2.MigrationResponse(
                success=True,
                receiver_lamport_timestamp=self.node.lamport_clock
            )

class IslandNode:
    def __init__(self, node_id, port, peer_host, peer_port, pop_size=20, gene_length=5):
        self.node_id = node_id
        self.port = port
        self.peer_host = peer_host
        self.peer_port = peer_port
        self.pop_size = pop_size
        self.gene_length = gene_length
        
        self.lamport_clock = 0
        self.lock = threading.Lock()
        self.population = []
        
        self.initialize_population()

    def initialize_population(self):
        for _ in range(self.pop_size):
            genes = [random.uniform(-5.0, 5.0) for _ in range(self.gene_length)]
            fitness = evaluate(genes)
            self.population.append({'genes': genes, 'fitness': fitness})
        self.population.sort(key=lambda x: x['fitness'])

    def evolve_generation(self):
        with self.lock:
            # Incrementa o relógio de Lamport por evento local (evolução de geração)
            self.lamport_clock += 1

            # Seleção simples (elitismo + torneio)
            new_population = self.population[:2] # Mantém os 2 melhores (elitismo)

            while len(new_population) < self.pop_size:
                # Torneio simples
                p1 = min(random.sample(self.population, 3), key=lambda x: x['fitness'])
                p2 = min(random.sample(self.population, 3), key=lambda x: x['fitness'])
                
                # Crossover (aritmético simples)
                alpha = random.random()
                child_genes = [alpha * g1 + (1 - alpha) * g2 for g1, g2 in zip(p1['genes'], p2['genes'])]
                
                # Mutação com pequena chance
                if random.random() < 0.2:
                    idx = random.randint(0, self.gene_length - 1)
                    child_genes[idx] += random.gauss(0, 0.5)

                fitness = evaluate(child_genes)
                new_population.append({'genes': child_genes, 'fitness': fitness})

            self.population = new_population
            self.population.sort(key=lambda x: x['fitness'])

    def send_migrants_to_peer(self):
        with self.lock:
            # Incrementa o relógio de Lamport antes de enviar mensagem
            self.lamport_clock += 1
            timestamp = self.lamport_clock
            # Seleciona os 2 melhores indivíduos para migrar
            best_individuals = self.population[:2]
            
            migrants_proto = [
                genetic_pb2.Individual(genes=ind['genes'], fitness=ind['fitness'])
                for ind in best_individuals
            ]
            
            request = genetic_pb2.MigrationRequest(
                sender_id=self.node_id,
                lamport_timestamp=timestamp,
                migrants=migrants_proto
            )

        try:
            channel = grpc.insecure_channel(f'{self.peer_host}:{self.peer_port}')
            stub = genetic_pb2_grpc.MigrationServiceStub(channel)
            response = stub.SendMigrants(request, timeout=2)
            with self.lock:
                self.lamport_clock = max(self.lamport_clock, response.receiver_lamport_timestamp) + 1
            print(f"[Nó {self.node_id}] 📤 Migração enviada com sucesso (Lamport: {timestamp})")
        except grpc.RpcError as e:
            print(f"[Nó {self.node_id}] ⚠️ Falha ao conectar ao peer: {e.code().name}")

    def start_server(self):
        server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
        genetic_pb2_grpc.add_MigrationServiceServicer_to_server(MigrationServicer(self), server)
        server.add_insecure_port(f'[::]:{self.port}')
        server.start()
        print(f"[Nó {self.node_id}] Servidor gRPC rodando na porta {self.port}...")
        server.wait_for_termination()

    def run(self):
        # Inicia o servidor gRPC em uma Thread separada
        server_thread = threading.Thread(target=self.start_server, daemon=True)
        server_thread.start()

        time.sleep(1) # Aguarda o servidor subir

        generation = 0
        migration_interval = 5 # Migra a cada 5 gerações

        while generation < 50:
            generation += 1
            self.evolve_generation()
            
            print(f"[Nó {self.node_id}] Geração {generation:2d} | Melhor Fitness Local: {self.population[0]['fitness']:.5f} | Lamport: {self.lamport_clock}")

            if generation % migration_interval == 0:
                self.send_migrants_to_peer()

            time.sleep(1.0)

if __name__ == '__main__':
    if len(sys.argv) < 5:
        print("Uso: python node.py <node_id> <port> <peer_host> <peer_port>")
        print("Exemplo: python node.py 1 50051 localhost 50052")
        sys.exit(1)

    node_id = int(sys.argv[1])
    port = int(sys.argv[2])
    peer_host = sys.argv[3]
    peer_port = int(sys.argv[4])

    node = IslandNode(node_id, port, peer_host, peer_port)
    node.run()