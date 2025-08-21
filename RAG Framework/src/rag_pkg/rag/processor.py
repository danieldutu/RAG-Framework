"""PDF Processor module for RAG pipeline."""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Union

import fitz  # PyMuPDF
from opentelemetry import trace

# Set up logger
logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)

class PDFProcessor:
    """PDF Processor class for handling PDF extraction and preparation for RAG."""

    def __init__(self, use_markdown: bool = True):
        """Initialize the PDF processor.
        
        Args:
            use_markdown: Whether to extract PDF content as markdown (True) or plain text (False)
        """
        self.use_markdown = use_markdown
        logger.info("Initialized PDFProcessor with use_markdown=%s", use_markdown)
    
    @tracer.start_as_current_span("extract_text_from_pdf")
    def extract_text_from_pdf(self, pdf_path: Union[str, Path]) -> List[str]:
        """Extract text from a PDF file, one entry per page.
        
        Args:
            pdf_path: Path to the PDF file
            
        Returns:
            List of extracted text strings, one per page
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        logger.info("Extracting text from PDF: %s", pdf_path)
        
        try:
            # If using markdown extraction
            if self.use_markdown:
                # For markdown we'll use pymupdf4llm which is optimized for RAG
                try:
                    import pymupdf4llm
                    markdown_pages = pymupdf4llm.md.from_file(str(pdf_path))
                    return markdown_pages
                except ImportError:
                    logger.warning("pymupdf4llm not available, falling back to standard PyMuPDF text extraction")
                    # Fall back to standard extraction if pymupdf4llm is not available
            
            # Standard PyMuPDF text extraction
            doc = fitz.open(pdf_path)
            pages = []
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text = page.get_text()
                pages.append(text)
            
            return pages
                
        except Exception as e:
            logger.error("Error extracting text from PDF: %s", e)
            raise
    
    @tracer.start_as_current_span("prepare_for_retrieval")
    def prepare_for_retrieval(self, pages: List[str], metadata: Optional[Dict] = None) -> Dict:
        """Prepare the extracted text for retrieval using either colpali or standard retrievers.
        
        Args:
            pages: List of page text content
            metadata: Optional metadata about the PDF
            
        Returns:
            Dictionary containing processed data for retrieval
        """
        # This will be expanded with colpali integration
        processed_data = {
            "pages": pages,
            "metadata": metadata or {},
            "format": "markdown" if self.use_markdown else "text"
        }
        
        logger.info("Prepared %d pages for retrieval", len(pages))
        return processed_data


def process_pdfs(
    pdf_paths: List[Union[str, Path]], 
    use_markdown: bool = True,
    metadata: Optional[List[Dict]] = None
) -> List[Dict]:
    """Process multiple PDFs for RAG.
    
    Args:
        pdf_paths: List of paths to PDF files
        use_markdown: Whether to use markdown extraction
        metadata: Optional list of metadata dictionaries, one per PDF
        
    Returns:
        List of processed PDF data dictionaries
    """
    processor = PDFProcessor(use_markdown=use_markdown)
    
    if metadata and len(metadata) != len(pdf_paths):
        raise ValueError("If provided, metadata list length must match pdf_paths length")
    
    processed_data = []
    
    for i, pdf_path in enumerate(pdf_paths):
        pdf_metadata = metadata[i] if metadata else None
        
        # Extract text
        pages = processor.extract_text_from_pdf(pdf_path)
        
        # Add filename to metadata if not present
        if pdf_metadata is None:
            pdf_metadata = {}
        if "filename" not in pdf_metadata:
            pdf_metadata["filename"] = Path(pdf_path).name
        
        # Prepare for retrieval
        processed_pdf = processor.prepare_for_retrieval(pages, pdf_metadata)
        processed_data.append(processed_pdf)
    
    return processed_data 


if __name__ == "__main__":
    # Configure basic logging
    logging.basicConfig(level=logging.INFO, 
                       format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # Test the PDF processor
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python processor.py <pdf_file_path>")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    print(f"Processing PDF: {pdf_path}")
    
    # Process the PDF
    processed_data = process_pdfs([pdf_path])
    
    # Print summary information
    for doc in processed_data:
        print(f"\nDocument: {doc['metadata'].get('filename', 'unknown')}")
        print(f"Format: {doc.get('format', 'text')}")
        print(f"Number of pages: {len(doc['pages'])}")
        
        # Print preview of first page
        if doc['pages']:
            preview = doc['pages'][0][:500] + "..." if len(doc['pages'][0]) > 500 else doc['pages'][0]
            print(f"\nFirst page preview:\n{preview}") 