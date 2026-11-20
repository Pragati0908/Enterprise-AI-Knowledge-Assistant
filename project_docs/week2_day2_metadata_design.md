
# Week 2 – Day 2
## Enhanced Document Metadata Extraction

### 1. Objective

Implement a separate document-level metadata extraction service
for the Enterprise AI Decision Intelligence project.

### 2. Existing Project 1 Components Reused

- DocumentProcessor
- OCRService
- TextCleaner
- Existing PDF, DOCX, XLSX and PPTX parsing
- Existing upload and document-processing pipeline

### 3. New Component

File:
backend/app/services/document_metadata_service.py

Class:
DocumentMetadataService

Main method:
extract_metadata(file_path, text)

### 4. Metadata Fields

- filename
- file_extension
- document_type
- document_date
- dates_found
- organisations
- version
- keywords
- metadata_status

### 5. Extraction Approach

- Document type: filename and text-based rules
- Dates: regular-expression extraction
- Primary date: recognised date labels
- Organisations: explicitly labelled organisation fields
- Version: version and revision labels
- Keywords: frequency-based keyword extraction

### 6. Testing

Test file:
backend/tests/test_document_metadata_service.py

Test cases:
- Invoice classification
- Purchase order classification
- Contract classification
- Compliance policy classification
- Version extraction
- Multiple date extraction
- Empty text validation
- Missing file validation

### 7. Existing Data Protection

No changes made to:
- Existing PDF, DOCX, XLSX and PPTX parsers
- Existing document-processing pipeline
- Existing chunk generation
- Existing SQLite tables
- Existing FAISS index
- Existing metadata.json
- Existing embedding API

### 8. Current Limitations

- Organisation extraction currently relies on labelled fields.
- Date extraction depends on recognised date formats.
- Keyword extraction is frequency-based.
- Document classification is rule-based.
- Metadata is not yet persisted.
- Metadata is not yet connected to document uploads.

### 9. Next Steps

- Improve entity extraction.
- Add document-level metadata management.
- Add passage-level source traceability.
- Integrate the new metadata service after validating the
  existing parser and processing interfaces.
