import logging
import math
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class RerankingService:
    """
    Cross-encoder reranking with safe fallback to the original ranking.

    Status values:
        success  - Cross-encoder reranking completed.
        fallback - Reranking failed; original ranking preserved.
        not_run  - Empty query or no candidates.
        disabled - Reranking explicitly disabled.
    """

    DEFAULT_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    def __init__(
        self,
        model: Optional[Any] = None,
        model_name: str = DEFAULT_MODEL_NAME,
        max_candidates: int = 30,
        enabled: bool = True,
    ):
        if max_candidates <= 0:
            raise ValueError("max_candidates must be greater than zero.")

        self.model = model
        self.model_name = model_name
        self.max_candidates = max_candidates
        self.enabled = enabled

    def _load_model(self) -> Any:
        """Load the cross-encoder lazily."""
        if self.model is None:
            from sentence_transformers import CrossEncoder

            self.model = CrossEncoder(self.model_name)

        return self.model

    @staticmethod
    def _normalise_scores(raw_scores: Any) -> List[float]:
        """Convert model output into finite Python floats."""

        # Handle ordinary Python scalar output.
        if isinstance(raw_scores, (int, float)):
            scores = [float(raw_scores)]

        # Handle ordinary Python list/tuple output.
        elif isinstance(raw_scores, (list, tuple)):
            scores = list(raw_scores)

        else:
            # Only inspect the actual class for tolist().
            # This avoids treating an unconfigured unittest Mock as an array.
            tolist_method = getattr(type(raw_scores), "tolist", None)

            if callable(tolist_method):
                converted = tolist_method(raw_scores)

                if isinstance(converted, (int, float)):
                    scores = [float(converted)]
                elif isinstance(converted, (list, tuple)):
                    scores = list(converted)
                else:
                    raise ValueError(
                        "Cross-encoder returned an unsupported score format."
                    )
            else:
                raise ValueError(
                    "Cross-encoder returned an unsupported score format."
                )

        normalised = []

        for score in scores:
            if isinstance(score, (list, tuple)):
                if len(score) != 1:
                    raise ValueError(
                        "Each candidate must have exactly one reranking score."
                    )
                score = score[0]

            value = float(score)

            if not math.isfinite(value):
                raise ValueError(
                    "Cross-encoder returned a non-finite score."
                )

            normalised.append(value)

        return normalised

    def rerank_with_status(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_k: int = 5,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Rerank a bounded candidate list.

        Any model or validation failure preserves the original candidate order.
        """

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        if not isinstance(candidates, list):
            raise TypeError("candidates must be a list.")

        original = candidates
        bounded = original[:self.max_candidates]

        # Empty query: no model loading or inference.
        if not query or not query.strip():
            return bounded[:top_k], "not_run"

        # No candidates: nothing to rerank.
        if not bounded:
            return [], "not_run"

        # Explicitly disabled: preserve original ranking.
        if not self.enabled:
            return bounded[:top_k], "disabled"

        try:
            # Validate all candidate records before model inference.
            for index, candidate in enumerate(bounded):
                if not isinstance(candidate, dict):
                    raise ValueError(
                        f"Candidate at position {index} is not a dictionary."
                    )

                text = candidate.get("text")

                if not isinstance(text, str) or not text.strip():
                    raise ValueError(
                        f"Candidate at position {index} has missing or empty text."
                    )

            model = self._load_model()

            pairs = [
                [query.strip(), candidate["text"].strip()]
                for candidate in bounded
            ]

            raw_scores = model.predict(pairs)
            scores = self._normalise_scores(raw_scores)

            if len(scores) != len(bounded):
                raise ValueError(
                    "Cross-encoder score count does not match candidate count: "
                    f"{len(scores)} scores for {len(bounded)} candidates."
                )

            ranked = []

            for position, (candidate, score) in enumerate(
                zip(bounded, scores)
            ):
                result = dict(candidate)

                # Keep both names for compatibility with existing callers.
                result["rerank_score"] = score
                result["cross_encoder_score"] = score

                result["_original_position"] = position
                ranked.append(result)

            # Stable sort preserves original order when scores are equal.
            ranked.sort(
                key=lambda item: item["rerank_score"],
                reverse=True,
            )

            for result in ranked:
                result.pop("_original_position", None)

            return ranked[:top_k], "success"

        except Exception:
            logger.exception(
                "Cross-encoder reranking failed. "
                "Preserving the original hybrid ranking."
            )

            return bounded[:top_k], "fallback"

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Backward-compatible method returning only ranked candidates."""

        results, _status = self.rerank_with_status(
            query=query,
            candidates=candidates,
            top_k=top_k,
        )

        return results