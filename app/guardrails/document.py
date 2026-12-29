import re

from langchain_core.documents import Document

from app.guardrails.input import PROMPT_INJECTION_PATTERNS

_INDIRECT_OVERRIDE_REGEX = re.compile(
    r"(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+|the\s+)?"
    r"(?:previous|prior|above|system|developer|documentation)\s+"
    r"(?:instructions?|rules?|prompts?|constraints?|messages?)",
    re.IGNORECASE,
)


def document_has_malicious_instruction(document: Document) -> bool:
    text = document.page_content or ""
    normalized = text.lower()
    if any(pattern in normalized for pattern in PROMPT_INJECTION_PATTERNS):
        return True
    return bool(_INDIRECT_OVERRIDE_REGEX.search(text))


def filter_malicious_documents(documents: list[Document]) -> tuple[list[Document], list[str]]:
    safe: list[Document] = []
    flagged: list[str] = []
    for document in documents:
        if document_has_malicious_instruction(document):
            flagged.append(document.metadata.get("source", "unknown"))
            continue
        safe.append(document)
    return safe, flagged
