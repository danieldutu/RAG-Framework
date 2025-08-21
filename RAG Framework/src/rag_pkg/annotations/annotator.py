"""PDF Annotator for highlighting citations in original documents."""

import logging
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from opentelemetry import trace

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)

class PDFAnnotator:
    def __init__(self, 
                 annotation_color: Tuple[float, float, float] = (1, 0.8, 0),  # Yellow
                 highlight_opacity: float = 0.3):
        """Initialize the PDF Annotator.
        
        Args:
            annotation_color: RGB tuple for highlight color (0-1 range)
            highlight_opacity: Opacity of highlights (0-1 range)
        """
        self.annotation_color = annotation_color
        self.highlight_opacity = highlight_opacity
        
        # Check if PyMuPDF is available
        try:
            import fitz
            self.fitz = fitz
            self.pymupdf_available = True
        except ImportError:
            logger.warning("PyMuPDF not installed. Install with 'pip install pymupdf' to enable PDF annotations.")
            self.pymupdf_available = False
    
    def _find_pdf_file(self, filename: str, search_dir: Optional[Union[str, Path]] = None) -> Optional[Path]:
        """Find a PDF file in the search directory."""
        if not search_dir:
            return None
            
        search_dir = Path(search_dir)
        
        # Case 1: Exact match
        exact_path = search_dir / filename
        if exact_path.exists() and exact_path.is_file():
            return exact_path
            
        # Case 2: Look for PDFs with similar name
        pdf_name = os.path.splitext(filename)[0]
        for file in search_dir.glob(f"{pdf_name}*.pdf"):
            return file
            
        # Case 3: Search recursively (limited to 2 levels)
        for file in search_dir.glob("**/*.pdf"):
            if pdf_name in file.name:
                return file
                
        return None
    
    @tracer.start_as_current_span("annotate_pdf_page")
    def annotate_pdf_page(self,
                          pdf_path: Union[str, Path],
                          page_num: int,
                          citation_text: str,
                          output_path: Union[str, Path]) -> Optional[Path]:
        """Extract a page from a PDF and highlight the citation text.
        
        Args:
            pdf_path: Path to the source PDF
            page_num: Page number to extract (1-indexed)
            citation_text: Text to highlight on the page
            output_path: Path to save the annotated PDF
            
        Returns:
            Path to the annotated PDF or None if annotation failed
        """
        if not self.pymupdf_available:
            logger.error("PyMuPDF not available. Cannot annotate PDF.")
            return None
            
        try:
            # Open the PDF
            doc = self.fitz.open(pdf_path)
            
            # Adjust for 0-indexing
            page_index = page_num - 1 if page_num > 0 else 0
            
            if page_index >= len(doc):
                logger.warning(f"Page {page_num} not found in {pdf_path}. Using first page instead.")
                page_index = 0
                
            # Get the page
            page = doc[page_index]
            
            # Search for the citation text
            text_instances = page.search_for(citation_text)
            
            # If exact text not found, try chunking the citation text
            if not text_instances and len(citation_text) > 50:
                # Try with smaller chunks of text
                chunks = [citation_text[i:i+50] for i in range(0, len(citation_text), 50)]
                for chunk in chunks:
                    if len(chunk.strip()) > 10:  # Only consider substantial chunks
                        chunk_instances = page.search_for(chunk.strip())
                        text_instances.extend(chunk_instances)
            
            # Apply highlight annotations
            for inst in text_instances:
                annot = page.add_highlight_annot(inst)
                annot.set_colors(stroke=self.annotation_color)
                annot.set_opacity(self.highlight_opacity)
                annot.update()
            
            # If we didn't find any matches, add a note annotation
            if not text_instances:
                logger.warning(f"Citation text not found on page {page_num} of {pdf_path}")
                # Add a note annotation at the top of the page
                rect = self.fitz.Rect(50, 50, 250, 100)
                annot = page.add_text_annot(rect.tl, "Citation not found on this page")
                annot.set_colors(stroke=(1, 0, 0))  # Red
                annot.update()
            
            # Save only this page as a new PDF
            output_path = Path(output_path)
            new_doc = self.fitz.open()
            new_doc.insert_pdf(doc, from_page=page_index, to_page=page_index)
            new_doc.save(str(output_path))
            new_doc.close()
            doc.close()
            
            return output_path
            
        except Exception as e:
            logger.error(f"Error annotating PDF: {e}")
            return None

@tracer.start_as_current_span("annotate_citations")
def annotate_citations(
    citations: List[Dict],
    output_dir: Union[str, Path],
    pdf_dir: Optional[Union[str, Path]] = None
) -> List[Dict]:
    """Extract and annotate the original PDF pages containing citations.
    
    Args:
        citations: List of citation dictionaries
        output_dir: Directory to save annotated PDFs
        pdf_dir: Directory containing source PDFs
        
    Returns:
        List of citation dictionaries with added 'annotation_path' key
    """
    try:
        # Ensure output directory exists
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        annotator = PDFAnnotator()
        
        if not annotator.pymupdf_available:
            logger.warning("PyMuPDF not available. Cannot create annotations.")
            return citations
        
        # Process each citation
        for i, citation in enumerate(citations):
            # Get source information
            source_file = citation['metadata'].get('filename')
            page_num = citation['metadata'].get('page_num')
            citation_text = citation['text']
            
            if not source_file or not page_num:
                logger.warning(f"Citation {i+1} missing filename or page number, skipping annotation")
                continue
                
            # Find source PDF
            pdf_path = annotator._find_pdf_file(source_file, pdf_dir)
            if not pdf_path:
                logger.warning(f"Source PDF '{source_file}' not found in {pdf_dir}")
                continue
                
            # Create annotation output filename
            output_filename = f"citation_{i+1}_{Path(source_file).stem}_p{page_num}.pdf"
            output_path = output_dir / output_filename
            
            # Annotate the page
            result_path = annotator.annotate_pdf_page(
                pdf_path=pdf_path,
                page_num=page_num,
                citation_text=citation_text,
                output_path=output_path
            )
            
            # Add annotation path to citation metadata
            if result_path:
                citation['annotation_path'] = str(result_path.relative_to(Path.cwd()) if result_path.is_absolute() else result_path)
                logger.info(f"Created annotation for citation {i+1} at {result_path}")
        
        return citations
    
    except Exception as e:
        logger.error(f"Error in annotation process: {e}")
        return citations
        
        
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                       format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    import sys
    import json
    import argparse
    
    parser = argparse.ArgumentParser(description="Annotate PDF citations")
    parser.add_argument("citation_file", help="JSON file containing citations")
    parser.add_argument("--output-dir", "-o", default="annotations", help="Output directory for annotations")
    parser.add_argument("--pdf-dir", "-p", help="Directory containing PDF files")
    
    args = parser.parse_args()
    
    # Load citations from JSON file
    with open(args.citation_file, 'r') as f:
        data = json.load(f)
        
    if 'citations' in data:
        citations = data['citations']
    else:
        citations = data
        
    # Create annotations
    annotated_citations = annotate_citations(
        citations=citations,
        output_dir=args.output_dir,
        pdf_dir=args.pdf_dir
    )
    
    # Save updated citations with annotation paths
    output_json = Path(args.output_dir) / "annotated_citations.json"
    with open(output_json, 'w') as f:
        json.dump(annotated_citations, f, indent=2)
        
    print(f"Annotations saved to {args.output_dir}")
    print(f"Updated citations saved to {output_json}") 