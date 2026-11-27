
"""
Week 3 - BM25 Lexical Retriever

Uses the existing metadata records as the document collection.
No separate database or external dependency is required.
"""

import math
import re
from collections import Counter


class LexicalRetriever:

    def __init__(
        self,
        metadata_store,
        k1=1.5,
        b=0.75,
    ):
        self.metadata_store = metadata_store
        self.k1 = k1
        self.b = b

    @staticmethod
    def tokenize(text):
        """Normalize text into searchable tokens."""

        if not isinstance(text, str):
            return []

        return re.findall(
            r"[a-z0-9]+(?:[-_][a-z0-9]+)*",
            text.casefold()
        )

    def retrieve(self, query, top_k=10):

        if not query or not query.strip():
            return []

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        records = self.metadata_store.get_all()

        if not records:
            return []

        query_tokens = self.tokenize(query)

        if not query_tokens:
            return []

        documents = [
            self.tokenize(record.get("text", ""))
            for record in records
        ]

        document_lengths = [
            len(tokens) for tokens in documents
        ]

        average_length = (
            sum(document_lengths) / len(document_lengths)
            if document_lengths else 0
        )

        if average_length == 0:
            return []

        document_frequency = Counter()

        for tokens in documents:
            for term in set(tokens):
                document_frequency[term] += 1

        total_documents = len(documents)
        scored_results = []

        for index, tokens in enumerate(documents):

            if not tokens:
                continue

            frequencies = Counter(tokens)
            document_length = len(tokens)
            score = 0.0

            for term in query_tokens:

                frequency = frequencies.get(term, 0)

                if frequency == 0:
                    continue

                df = document_frequency[term]

                # BM25 inverse document frequency.
                idf = math.log(
                    1 + (
                        total_documents - df + 0.5
                    ) / (
                        df + 0.5
                    )
                )

                denominator = frequency + self.k1 * (
                    1 - self.b
                    + self.b * document_length / average_length
                )

                term_score = idf * (
                    frequency * (self.k1 + 1)
                ) / denominator

                score += term_score

            if score <= 0:
                continue

            result = dict(records[index])
            result["bm25_score"] = float(score)

            scored_results.append(result)

        scored_results.sort(
            key=lambda item: item["bm25_score"],
            reverse=True,
        )

        return scored_results[:top_k]
