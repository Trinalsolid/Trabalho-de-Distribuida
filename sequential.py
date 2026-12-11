import sys
import time
import json
import random

DIMENSIONS = 10
BOUNDS = (-5.0, 5.0)
MAX_GENERATIONS = 200
MUTATION_RATE = 0.1
MUTATION_SIGMA = 0.2


def sphere_function(genes):
    return sum(x ** 2 for x in genes)


def tournament_selection(pop, k=3):
    candidates = random.sample(pop, k)
    return min(candidates, key=sphere_function)


def crossover(p1, p2):
    alpha = random.random()
    return [alpha * g1 + (1 - alpha) * g2 for g1, g2 in zip(p1, p2)]


def mutate(ind):
    return [
        max(BOUNDS[0], min(BOUNDS[1], g + random.gauss(0, MUTATION_SIGMA)))
        if random.random() < MUTATION_RATE
        else g
        for g in ind
    ]


def run_sequential(total_pop_size):
    population = [
        [random.uniform(*BOUNDS) for _ in range(DIMENSIONS)]
        for _ in range(total_pop_size)
    ]

    fitness_history = []
    start_time = time.perf_counter()

    for gen in range(1, MAX_GENERATIONS + 1):
        population.sort(key=sphere_function)
        best_fit = sphere_function(population[0])

        if gen % 10 == 0 or gen == 1:
            fitness_history.append((gen, best_fit))

        next_pop = [population[0][:], population[1][:]]
        while len(next_pop) < total_pop_size:
            p1 = tournament_selection(population)
            p2 = tournament_selection(population)
            child = mutate(crossover(p1, p2))
            next_pop.append(child)

        population = next_pop
        time.sleep(0.05)  # Mesmo custo simulado de avaliação por geração

    elapsed = time.perf_counter() - start_time
    population.sort(key=sphere_function)
    final_best = sphere_function(population[0])

    stats = {
        "mode": "sequential",
        "total_pop_size": total_pop_size,
        "max_generations": MAX_GENERATIONS,
        "execution_time_sec": round(elapsed, 4),
        "final_best_fitness": final_best,
        "fitness_history": fitness_history,
    }

    with open("metrics_sequential.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=4)

    print(f"=== [SEQUENCIAL | Pop={total_pop_size}] Concluído em {elapsed:.2f}s | Melhor Fitness: {final_best:.6e} ===")


if __name__ == "__main__":
    pop = int(sys.argv[1]) if len(sys.argv) > 1 else 150
    run_sequential(pop)
