import asyncio
import os
import sys

# Добавляем корень проекта в PYTHONPATH для импорта src
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from neo4j import AsyncGraphDatabase
from src.config import settings
from src.graph.vector_search import HybridSearcher
from src.graph.traversal import GraphTraverser

async def main():
    driver = AsyncGraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
    )
    
    searcher = HybridSearcher(driver)
    
    print("=== 1. Лексический поиск (Full-Text) по слову 'флотация' ===")
    text_results = await searcher.fulltext_search("флотация", top_k=5)
    for r in text_results:
        print(f"Узел: {r.name}, Label: {r.label}, Score: {r.score}")

    print("\n=== 2. Гибридный поиск по слову 'флотация' ===")
    # Для теста гибридного поиска генерируем фейковый эмбеддинг (вектор из нулей размером 256)
    # В реальности на Этапе 6 сюда будет передаваться реальный эмбеддинг от LLM/Embedder
    # Вектор должен иметь ненулевую длину (l2-norm > 0) для косинусного расстояния
    dummy_embedding = [0.1] * 256
    hybrid_results = await searcher.hybrid_search(
        embedding=dummy_embedding, 
        text_query="флотация", 
        top_k=5
    )
    for r in hybrid_results:
        print(f"Узел: {r.name}, Label: {r.label}, Score: {r.score}")

    print("\n=== 3. Обход графа (Traversal) от найденных узлов ===")
    if hybrid_results:
        traverser = GraphTraverser(driver)
        entry_nodes = [r.name for r in hybrid_results]
        print(f"Точки входа: {entry_nodes}")
        
        # Ищем пути с длиной 1-2 и минимальной уверенностью > 0.0 (для теста)
        paths = await traverser.find_paths(entry_nodes, max_hops=2, min_confidence=0.0)
        
        for i, p in enumerate(paths[:5]):  # Выводим первые 5 путей
            node_names = [n.name for n in p.nodes]
            rel_types = [r.type for r in p.relationships]
            print(f"Путь {i+1}: Узлы {node_names}, Связи {rel_types}")
    else:
        print("Сущности не найдены, обход графа невозможен.")
        
    await driver.close()

if __name__ == "__main__":
    asyncio.run(main())
