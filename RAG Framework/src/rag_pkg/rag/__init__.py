"""RAG module for PDF processing."""

from rag_pkg.rag.processor import process_pdfs
from rag_pkg.rag.generator import answer_questions

__all__ = ["process_pdfs", "answer_questions"] 