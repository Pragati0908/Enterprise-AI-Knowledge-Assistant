import re


class TextChunker:

    @staticmethod
    def chunk_text(
        text,
        source,
        chunk_size=500,
        overlap=0,
        min_chunk_size=200,
    ):
        """
        Split normalized text into sequential, non-overlapping chunks.

        Rules:
        1. Prefer complete sentence boundaries.
        2. Never exceed chunk_size.
        3. Split long or unpunctuated sections at word boundaries.
        4. Split an individual oversized word only when necessary.
        5. Preserve every character in the normalized text.
        6. Keep character offsets and chunk lengths consistent.
        7. Maintain backward compatibility with the existing signature.

        start_index and end_index refer to the normalized text.
        Whitespace is normalized before chunking.
        """

        # ------------------------------------------------------
        # Validate input
        # ------------------------------------------------------

        if not isinstance(text, str):
            raise TypeError("Text must be a string.")

        if not isinstance(chunk_size, int) or isinstance(chunk_size, bool):
            raise ValueError(
                "Chunk size must be a positive integer."
            )

        if chunk_size <= 0:
            raise ValueError(
                "Chunk size must be a positive integer."
            )

        if not isinstance(overlap, int) or isinstance(overlap, bool):
            raise ValueError(
                "Overlap must be a non-negative integer."
            )

        if overlap != 0:
            raise ValueError(
                "Overlap must be 0. "
                "This application uses non-overlapping chunks."
            )

        if not isinstance(min_chunk_size, int) or min_chunk_size < 0:
            raise ValueError(
                "Minimum chunk size must be a non-negative integer."
            )

        if not isinstance(source, str):
            raise TypeError("Source must be a string.")

        # ------------------------------------------------------
        # Normalize whitespace
        # ------------------------------------------------------

        text = re.sub(r"\s+", " ", text).strip()

        if not text:
            return []

        # ------------------------------------------------------
        # Find safe boundaries
        #
        # Prefer sentence endings followed by whitespace.
        # If no sentence boundary fits, use a word boundary.
        # If a single token is too long, enforce the limit
        # with a hard character boundary.
        # ------------------------------------------------------

        chunks = []
        start_index = 0
        chunk_id = 1
        text_length = len(text)

        sentence_boundary_pattern = re.compile(
            r"(?<=[.!?])\s+"
        )

        while start_index < text_length:

            max_end = min(
                start_index + chunk_size,
                text_length,
            )

            # The remaining text fits in one final chunk.
            if max_end == text_length:
                end_index = text_length

            else:
                window = text[start_index:max_end]

                # Prefer the last sentence boundary that fits.
                sentence_boundaries = [
                    match.end()
                    for match in sentence_boundary_pattern.finditer(
                        window
                    )
                ]

                if sentence_boundaries:
                    end_index = (
                        start_index + sentence_boundaries[-1]
                    )

                else:
                    # No sentence boundary fits.
                    # Prefer splitting after a space.
                    last_space = window.rfind(" ")

                    if last_space > 0:
                        end_index = (
                            start_index + last_space + 1
                        )

                    else:
                        # A long unbroken token or section
                        # requires a hard split to enforce
                        # the maximum chunk size.
                        end_index = max_end

            # --------------------------------------------------
            # Extract the exact normalized-text slice
            # --------------------------------------------------

            chunk_text = text[start_index:end_index]

            if not chunk_text:
                raise RuntimeError(
                    "Chunker produced an empty chunk."
                )

            chunk_length = len(chunk_text)

            if chunk_length > chunk_size:
                raise RuntimeError(
                    f"Chunk {chunk_id} exceeds the configured "
                    f"limit of {chunk_size} characters."
                )

            chunks.append(
                {
                    "chunk_id": chunk_id,
                    "text": chunk_text,
                    "source": source,
                    "start_index": start_index,
                    "end_index": end_index,
                    "chunk_length": chunk_length,
                }
            )

            # The next chunk begins exactly where this one ends.
            start_index = end_index
            chunk_id += 1

        # ------------------------------------------------------
        # Validate chunk boundaries and lengths
        # ------------------------------------------------------

        expected_start = 0

        for chunk in chunks:

            if chunk["start_index"] != expected_start:
                raise RuntimeError(
                    "Invalid chunk boundaries detected. "
                    f"Expected start index {expected_start}, "
                    f"received {chunk['start_index']}."
                )

            calculated_length = (
                chunk["end_index"] - chunk["start_index"]
            )

            if calculated_length != chunk["chunk_length"]:
                raise RuntimeError(
                    f"Invalid chunk length for "
                    f"chunk {chunk['chunk_id']}."
                )

            if chunk["chunk_length"] > chunk_size:
                raise RuntimeError(
                    f"Chunk {chunk['chunk_id']} exceeds "
                    f"the configured maximum."
                )

            expected_start = chunk["end_index"]

        if expected_start != text_length:
            raise RuntimeError(
                "Chunking did not cover the complete normalized text."
            )

        return chunks
