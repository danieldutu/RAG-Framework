#!/usr/bin/env python
"""Example script for using the annotation functionality to highlight citations in source PDFs."""

import argparse
import logging
import os
import sys
from pathlib import Path

# Add parent directory to sys.path so we can import rag_pkg
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import the load_env function
try:
    from load_env import load_env
    # Load environment variables from .env file
    load_env()
except ImportError:
    # Try other common paths
    sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
    try:
        from load_env import load_env
        load_env()
    except ImportError:
        print("Warning: load_env.py not found, environment variables not loaded")

from rag_pkg.rag import process_pdfs, answer_questions
from rag_pkg.evidence import generate_evidence_pdf
from rag_pkg.annotations import annotate_citations
from rag_pkg.evaluation import evaluate_answers, generate_latex_report
from rag_pkg.utils import setup_logging

def main():
    parser = argparse.ArgumentParser(description="Generate annotations for citations in PDFs")
    parser.add_argument("pdf_paths", nargs="+", help="Paths to PDF files to process")
    parser.add_argument("-q", "--question", required=True, help="Question to answer")
    parser.add_argument("-o", "--output-dir", default="output", help="Output directory")
    parser.add_argument(
        "-m", "--model", 
        default=os.environ.get("MODEL_NAME", "gemini-1.5-pro"),
        help="Model to use for answering"
    )
    parser.add_argument(
        "-t", "--temperature", 
        type=float, 
        default=float(os.environ.get("TEMPERATURE", "0.0")),
        help="Temperature for LLM"
    )
    parser.add_argument(
        "-g", "--ground-truth",
        help="Path to ground truth JSON file for evaluation (optional)"
    )
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    
    args = parser.parse_args()
    
    # Check for API key
    if "GOOGLE_API_KEY" not in os.environ:
        print("Error: GOOGLE_API_KEY not found in environment variables")
        print("Please set the GOOGLE_API_KEY environment variable or add it to .env file")
        return 1
    
    # Set up logging
    log_level = logging.DEBUG if args.debug else logging.INFO
    setup_logging(log_level)
    logger = logging.getLogger(__name__)
    
    # Ensure output directory exists
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        logger.info(f"Processing {len(args.pdf_paths)} PDFs...")
        
        # Process PDFs
        processed_docs = process_pdfs(args.pdf_paths)
        
        # Answer question
        logger.info(f"Answering question: {args.question}")
        answers, all_citations = answer_questions(
            processed_docs=processed_docs,
            questions=[args.question],
            model_name=args.model,
            temperature=args.temperature
        )
        
        # Get the first answer and its citations
        answer = answers[0]
        citations = all_citations[0]
        
        # Generate evidence PDF
        evidence_path = output_dir / "evidence.pdf"
        logger.info(f"Generating evidence PDF at {evidence_path}")
        evidence_pdf, _ = generate_evidence_pdf(
            citations=citations,
            output_path=evidence_path,
            question=args.question,
            answer=answer,
            title="Evidence Document"
        )
        
        # Create annotation PDFs
        annotations_dir = output_dir / "annotations"
        logger.info(f"Generating annotation PDFs in {annotations_dir}")
        
        pdf_dir = Path(args.pdf_paths[0]).parent
        annotated_citations = annotate_citations(
            citations=citations,
            output_dir=annotations_dir,
            pdf_dir=pdf_dir
        )
        
        # Optional evaluation if ground truth is provided
        if args.ground_truth:
            try:
                import json
                logger.info(f"Loading ground truth from {args.ground_truth}")
                with open(args.ground_truth, 'r') as f:
                    ground_truth_data = json.load(f)
                
                # Extract ground truth answers
                if isinstance(ground_truth_data, dict):
                    if "answers" in ground_truth_data:
                        ground_truths = ground_truth_data["answers"]
                    elif "ground_truths" in ground_truth_data:
                        ground_truths = ground_truth_data["ground_truths"]
                    else:
                        # Try to extract from a different structure
                        ground_truths = [item.get("answer", "") for item in ground_truth_data.get("questions", [])]
                elif isinstance(ground_truth_data, list):
                    ground_truths = [item.get("answer", "") for item in ground_truth_data]
                else:
                    raise ValueError("Unsupported ground truth format")
                
                # Ensure we have ground truth for the question
                if len(ground_truths) > 0:
                    logger.info("Evaluating answer against ground truth")
                    # Run evaluation
                    eval_results = evaluate_answers(
                        predictions=[answer],
                        ground_truths=[ground_truths[0]],
                        questions=[args.question],
                        output_json=output_dir / "evaluation_results.json"
                    )
                    
                    # Generate LaTeX report
                    logger.info("Generating LaTeX evaluation report")
                    latex_path = generate_latex_report(
                        evaluation_results=eval_results,
                        output_path=output_dir / "evaluation_report.tex",
                        title="RAG Evaluation Report"
                    )
                    
                    # Print evaluation summary
                    print("\nEvaluation Results:")
                    print(f"  Exact Match: {eval_results['summary']['exact_match_avg']:.2f}")
                    print(f"  Token Overlap: {eval_results['summary']['token_overlap_avg']:.2f}")
                    print(f"  Report: {latex_path}")
            except Exception as e:
                logger.error(f"Error in evaluation: {e}", exc_info=True)
                print("\nWarning: Evaluation failed, but annotation was successful")
        
        # Print results
        print("\nQuestion:")
        print(f"  {args.question}")
        print("\nAnswer:")
        print(f"  {answer}")
        print("\nEvidence and Annotations:")
        print(f"  Evidence PDF: {evidence_pdf}")
        print(f"  Annotation PDFs: {annotations_dir}")
        print(f"  Created {sum(1 for c in annotated_citations if 'annotation_path' in c)} annotation PDFs")
        
        # Optionally, open the evidence PDF
        if sys.platform == 'darwin':  # macOS
            os.system(f"open {evidence_pdf}")
            
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        return 1
        
    return 0

if __name__ == "__main__":
    sys.exit(main()) 