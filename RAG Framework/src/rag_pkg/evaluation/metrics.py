"""Metrics and evaluation module for RAG systems."""

import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import re

from opentelemetry import trace

# Set up logger
logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)

class RAGEvaluator:
    """RAG Evaluator for assessing system performance."""
    
    def __init__(self):
        """Initialize the RAG Evaluator."""
        logger.info("Initialized RAGEvaluator")
    
    @tracer.start_as_current_span("calculate_exact_match")
    def calculate_exact_match(self, prediction: str, ground_truth: str) -> float:
        """Calculate exact match score (1.0 if strings match exactly, 0.0 otherwise).
        
        Args:
            prediction: Predicted answer
            ground_truth: Ground truth answer
            
        Returns:
            Exact match score (1.0 or 0.0)
        """
        return 1.0 if prediction.strip() == ground_truth.strip() else 0.0
    
    @tracer.start_as_current_span("calculate_token_overlap")
    def calculate_token_overlap(self, prediction: str, ground_truth: str) -> float:
        """Calculate token overlap score (Jaccard similarity).
        
        Args:
            prediction: Predicted answer
            ground_truth: Ground truth answer
            
        Returns:
            Token overlap score (0.0-1.0)
        """
        # Normalize and tokenize by splitting on whitespace
        pred_tokens = set(re.sub(r'[^\w\s]', '', prediction.lower()).split())
        truth_tokens = set(re.sub(r'[^\w\s]', '', ground_truth.lower()).split())
        
        # Calculate Jaccard similarity
        if not pred_tokens and not truth_tokens:
            return 1.0
        
        intersection = len(pred_tokens.intersection(truth_tokens))
        union = len(pred_tokens.union(truth_tokens))
        
        return intersection / union if union > 0 else 0.0
    
    @tracer.start_as_current_span("evaluate_answers")
    def evaluate_answers(
        self, 
        predictions: List[str], 
        ground_truths: List[str],
        questions: Optional[List[str]] = None,
    ) -> Dict:
        """Evaluate a list of predicted answers against ground truths.
        
        Args:
            predictions: List of predicted answers
            ground_truths: List of ground truth answers
            questions: Optional list of questions
            
        Returns:
            Dictionary of evaluation metrics
        """
        if len(predictions) != len(ground_truths):
            raise ValueError("Number of predictions must match number of ground truths")
        
        if questions and len(questions) != len(predictions):
            raise ValueError("If provided, number of questions must match number of predictions")
        
        # Initialize results
        results = {
            "metrics": {
                "exact_match": {
                    "individual": [],
                    "average": 0.0
                },
                "token_overlap": {
                    "individual": [],
                    "average": 0.0
                }
            },
            "predictions": [],
            "timestamp": datetime.now().isoformat()
        }
        
        # Calculate metrics for each prediction
        total_exact_match = 0.0
        total_token_overlap = 0.0
        
        for i, (pred, truth) in enumerate(zip(predictions, ground_truths)):
            # Calculate metrics
            exact_match = self.calculate_exact_match(pred, truth)
            token_overlap = self.calculate_token_overlap(pred, truth)
            
            # Add to totals
            total_exact_match += exact_match
            total_token_overlap += token_overlap
            
            # Add individual metrics
            results["metrics"]["exact_match"]["individual"].append(exact_match)
            results["metrics"]["token_overlap"]["individual"].append(token_overlap)
            
            # Add prediction details
            prediction_detail = {
                "prediction": pred,
                "ground_truth": truth,
                "exact_match": exact_match,
                "token_overlap": token_overlap
            }
            
            # Add question if provided
            if questions:
                prediction_detail["question"] = questions[i]
            
            results["predictions"].append(prediction_detail)
        
        # Calculate averages
        num_predictions = len(predictions)
        results["metrics"]["exact_match"]["average"] = total_exact_match / num_predictions
        results["metrics"]["token_overlap"]["average"] = total_token_overlap / num_predictions
        
        # Add summary metrics
        results["num_evaluated"] = num_predictions
        results["summary"] = {
            "exact_match_avg": results["metrics"]["exact_match"]["average"],
            "token_overlap_avg": results["metrics"]["token_overlap"]["average"]
        }
        
        logger.info(
            "Evaluated %d answers: exact_match=%.2f, token_overlap=%.2f",
            num_predictions,
            results["summary"]["exact_match_avg"],
            results["summary"]["token_overlap_avg"]
        )
        
        return results
    
    @tracer.start_as_current_span("generate_latex_report")
    def generate_latex_report(
        self,
        evaluation_results: Dict,
        output_path: Union[str, Path],
        title: str = "RAG Evaluation Report",
    ) -> Path:
        """Generate a LaTeX report from evaluation results.
        
        Args:
            evaluation_results: Dictionary of evaluation results
            output_path: Path to save the LaTeX file
            title: Title for the report
            
        Returns:
            Path to the generated LaTeX file
        """
        output_path = Path(output_path)
        
        # Start LaTeX document
        latex_content = [
            r"\documentclass{article}",
            r"\usepackage[utf8]{inputenc}",
            r"\usepackage{booktabs}",
            r"\usepackage{graphicx}",
            r"\usepackage{hyperref}",
            r"\usepackage{longtable}",
            r"\title{" + title + "}",
            r"\author{RAG Evaluation System}",
            r"\date{" + datetime.now().strftime("%Y-%m-%d") + "}",
            r"\begin{document}",
            r"\maketitle",
        ]
        
        # Add summary section
        latex_content.extend([
            r"\section{Summary}",
            r"This report contains evaluation results for " + 
            str(evaluation_results["num_evaluated"]) + " predictions.",
            r"\begin{table}[h]",
            r"\centering",
            r"\begin{tabular}{lr}",
            r"\toprule",
            r"Metric & Value \\",
            r"\midrule",
            f"Exact Match & {evaluation_results['summary']['exact_match_avg']:.2f} \\\\",
            f"Token Overlap & {evaluation_results['summary']['token_overlap_avg']:.2f} \\\\",
            r"\bottomrule",
            r"\end{tabular}",
            r"\caption{Summary Metrics}",
            r"\end{table}",
        ])
        
        # Add detailed results section
        latex_content.extend([
            r"\section{Detailed Results}",
            r"\begin{longtable}{p{0.3\textwidth}p{0.3\textwidth}p{0.3\textwidth}ll}",
            r"\toprule",
        ])
        
        # Add table headers
        if "question" in evaluation_results["predictions"][0]:
            latex_content.append(r"Question & Prediction & Ground Truth & Exact & Overlap \\")
        else:
            latex_content.append(r"Prediction & Ground Truth & Exact & Overlap \\")
        
        latex_content.append(r"\midrule")
        latex_content.append(r"\endhead")
        
        # Add table rows
        for i, pred_result in enumerate(evaluation_results["predictions"]):
            pred = pred_result["prediction"].replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")
            truth = pred_result["ground_truth"].replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")
            
            # Truncate long strings
            if len(pred) > 100:
                pred = pred[:100] + "..."
            if len(truth) > 100:
                truth = truth[:100] + "..."
            
            row = []
            if "question" in pred_result:
                question = pred_result["question"].replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")
                if len(question) > 100:
                    question = question[:100] + "..."
                row.append(question)
            
            row.extend([
                pred,
                truth,
                f"{pred_result['exact_match']:.1f}",
                f"{pred_result['token_overlap']:.2f}"
            ])
            
            latex_content.append(" & ".join(row) + r" \\")
        
        # Close table and document
        latex_content.extend([
            r"\bottomrule",
            r"\end{longtable}",
            r"\end{document}"
        ])
        
        # Write to file
        with open(output_path, "w") as f:
            f.write("\n".join(latex_content))
        
        logger.info("Generated LaTeX report at %s", output_path)
        return output_path


def evaluate_answers(
    predictions: List[str],
    ground_truths: List[str],
    questions: Optional[List[str]] = None,
    output_json: Optional[Union[str, Path]] = None,
) -> Dict:
    """Evaluate predicted answers against ground truths.
    
    Args:
        predictions: List of predicted answers
        ground_truths: List of ground truth answers
        questions: Optional list of questions
        output_json: Optional path to save results as JSON
        
    Returns:
        Dictionary of evaluation metrics
    """
    evaluator = RAGEvaluator()
    
    # Run evaluation
    results = evaluator.evaluate_answers(
        predictions=predictions,
        ground_truths=ground_truths,
        questions=questions,
    )
    
    # Save to JSON if requested
    if output_json:
        output_path = Path(output_json)
        with open(output_path, "w") as f:
            json.dump(results, f, indent=2)
        logger.info("Saved evaluation results to %s", output_path)
    
    return results


def generate_latex_report(
    evaluation_results: Dict,
    output_path: Union[str, Path],
    title: str = "RAG Evaluation Report",
) -> Path:
    """Generate a LaTeX report from evaluation results.
    
    Args:
        evaluation_results: Dictionary of evaluation results
        output_path: Path to save the LaTeX file
        title: Title for the report
        
    Returns:
        Path to the generated LaTeX file
    """
    evaluator = RAGEvaluator()
    return evaluator.generate_latex_report(
        evaluation_results=evaluation_results,
        output_path=output_path,
        title=title,
    )


if __name__ == "__main__":
    # Configure basic logging
    logging.basicConfig(level=logging.INFO, 
                        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # Test the evaluation system
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python metrics.py <output_dir> [<test_data_json>]")
        sys.exit(1)
    
    output_dir = Path(sys.argv[1])
    output_dir.mkdir(exist_ok=True)
    
    # If test data is provided, load it
    if len(sys.argv) > 2:
        test_data_path = sys.argv[2]
        with open(test_data_path, 'r') as f:
            test_data = json.load(f)
    else:
        # Create sample test data
        test_data = {
            "questions": [
                "What are the key features of RAG systems?",
                "How does RAG reduce hallucinations?",
                "When should you use RAG instead of fine-tuning?"
            ],
            "predictions": [
                "RAG systems combine retrieval and generation to provide accurate answers.",
                "RAG reduces hallucinations by grounding responses in factual information from reliable sources.",
                "Use RAG when you need up-to-date information and transparency in the generation process."
            ],
            "ground_truths": [
                "RAG systems combine retrieval and generation with external knowledge sources.",
                "RAG reduces hallucinations by grounding responses in factual information.",
                "Use RAG for real-time data access and when explainability is important."
            ]
        }
    
    # Run evaluation
    results = evaluate_answers(
        predictions=test_data["predictions"],
        ground_truths=test_data["ground_truths"],
        questions=test_data.get("questions"),
        output_json=output_dir / "evaluation_results.json"
    )
    
    # Generate LaTeX report
    latex_path = generate_latex_report(
        evaluation_results=results,
        output_path=output_dir / "evaluation_report.tex",
        title="Sample RAG Evaluation Report"
    )
    
    print(f"Evaluation complete. Results saved to {output_dir}")
    print(f"Summary metrics: Exact Match = {results['summary']['exact_match_avg']:.2f}, " 
          f"Token Overlap = {results['summary']['token_overlap_avg']:.2f}") 