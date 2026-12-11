
# Week 2 – Advanced Document Intelligence

## Objective

Improve document understanding, metadata extraction,
entity identification and source traceability.

## Day 1 – Document Processing Assessment

- Reviewed existing document-processing services.
- Reviewed upload and embedding endpoints.
- Examined OCR and chunking.
- Identified improvement areas.

## Day 2 – Metadata Extraction

Implemented:
- Document type identification
- Document date extraction
- Organisation extraction
- Version extraction
- Keyword extraction

Service:
document_metadata_service.py

## Day 3 – Entity Identification

Implemented:
- Document ID extraction
- Organisation identification
- Date extraction
- Monetary value extraction
- Quantity extraction
- Email identification

Service:
entity_extraction_service.py

## Day 4 – Source Traceability

Implemented:
- Document-level identifiers
- Passage-level identifiers
- Evidence IDs
- Source locations
- Character offsets

Service:
source_traceability_service.py

## Day 5 – Integration and Testing

Implemented:
- Combined document intelligence service
- Unit tests
- Integration tests

Service:
advanced_document_intelligence_service.py

## Deliverables

- Metadata extraction service
- Entity identification service
- Source traceability service
- Combined document intelligence service
- Week 2 unit tests
- Week 2 technical documentation

## Pending Integration Checks

- Confirm compatibility with existing processing return values.
- Confirm existing database document identifiers.
- Confirm page, slide, sheet and cell-level source locations.
- Confirm FAISS and metadata alignment after integration.
- Run existing application regression tests.
