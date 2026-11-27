
from typing import Any, Callable, Dict, List


class SemanticRetrievalAdapter:
    """
    Standard interface around the existing semantic retriever.
    """

    def __init__(
        self,
        search_function: Callable[..., Any]
    ):
        if not callable(search_function):
            raise TypeError(
                "search_function must be callable."
            )

        self.search_function = search_function

    def search(
        self,
        query: str,
        top_k: int = 10
    ) -> List[Dict[str, Any]]:

        if not isinstance(query, str) or not query.strip():
            return []

        if top_k <= 0:
            return []

        results = self.search_function(
            query=query,
            top_k=top_k
        )

        if results is None:
            return []

        if not isinstance(results, list):
            raise TypeError(
                "The search function must return a list."
            )

        return results
