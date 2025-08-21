"""Evaluation module for assessing RAG system performance."""

from rag_pkg.evaluation.metrics import evaluate_answers, generate_latex_report

__all__ = ["evaluate_answers", "generate_latex_report"] 