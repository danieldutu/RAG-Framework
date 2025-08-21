"""PDF Evidence Generator for creating evidence documents from citations."""

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Union, Tuple

from opentelemetry import trace
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.pdfgen import canvas

# Try to import svglib for SVG support
try:
    from svglib.svglib import svg2rlg
    SVG_SUPPORT = True
except ImportError:
    SVG_SUPPORT = False
    logger = logging.getLogger(__name__)
    logger.warning("svglib not installed, SVG support will be limited. Install with 'pip install svglib'")

# Set up logger
logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)

class EvidenceGenerator:
    """Evidence Generator for creating PDF evidence documents from citations."""
    
    def __init__(
        self,
        title: str = "Evidence Document",
        author: str = "RAG System",
        page_size=letter,
        margin: float = 0.5 * inch,
        logo_path1: Optional[str] = None,
        logo_path2: Optional[str] = None,
    ):
        """Initialize the Evidence Generator.
        
        Args:
            title: Title for the evidence document
            author: Author name for the evidence document
            page_size: Page size tuple (width, height)
            margin: Margin size in points
            logo_path1: Path to first logo (top left)
            logo_path2: Path to second logo (top right)
        """
        self.title = title
        self.author = author
        self.page_size = page_size
        self.margin = margin
        
        # Set default logo paths if not provided
        if logo_path1 is None:
            self.logo_path1 = os.path.join(os.path.dirname(__file__), "../../../logo/wbaa_logo.png")
        else:
            self.logo_path1 = logo_path1
            
        if logo_path2 is None:
            self.logo_path2 = os.path.join(os.path.dirname(__file__), "../../../logo/ING-8c32bac2.png")
        else:
            self.logo_path2 = logo_path2
        
        # Set up styles
        self.styles = getSampleStyleSheet()
        self.styles.add(ParagraphStyle(
            name='Citation',
            parent=self.styles['Normal'],
            leftIndent=20,
            rightIndent=20,
            spaceAfter=12,
            backColor=colors.lightgrey,
            borderPadding=5,
        ))
        
        # Add small italic style for the squad text
        self.styles.add(ParagraphStyle(
            name='SmallItalic',
            parent=self.styles['Italic'],
            fontSize=8,
            alignment=1,  # Center alignment
        ))
        
        logger.info("Initialized EvidenceGenerator")
    
    def _load_image(self, image_path):
        """Load image from path, handling different formats including SVG."""
        if not os.path.exists(image_path):
            logger.warning(f"Image path does not exist: {image_path}")
            return None
            
        ext = os.path.splitext(image_path)[1].lower()
        
        # Handle SVG files
        if ext == '.svg' and SVG_SUPPORT:
            try:
                drawing = svg2rlg(image_path)
                return drawing
            except Exception as e:
                logger.error(f"Error loading SVG: {e}")
                return None
        else:
            # For non-SVG files or if svglib not available, use reportlab's Image
            try:
                return Image(image_path)
            except Exception as e:
                logger.error(f"Error loading image: {e}")
                return None
    
    def _add_logos_to_canvas(self, canvas, doc):
        """Add logos and header text to the canvas on each page."""
        try:
            # Add header line
            canvas.saveState()
            canvas.setStrokeColor(colors.black)
            canvas.setLineWidth(1)
            canvas.line(self.margin, doc.height + 0.6*inch, 
                       doc.width + self.margin, doc.height + 0.6*inch)
            canvas.restoreState()
            
            # Add squad text at the very top (centered)
            canvas.saveState()
            canvas.setFont("Helvetica-Oblique", 8)
            text_width = canvas.stringWidth("Common RAG WBAA squad", "Helvetica-Oblique", 8)
            canvas.drawString((doc.width / 2) - (text_width / 2) + self.margin, 
                             doc.height + 0.8*inch, "Common RAG WBAA squad")
            canvas.restoreState()
            
            # Load and add left logo (ING logo)
            left_logo = self._load_image(self.logo_path2)  # ING logo
            if left_logo and isinstance(left_logo, Image):
                # Get original image dimensions to preserve aspect ratio
                orig_width = left_logo.imageWidth
                orig_height = left_logo.imageHeight
                
                # Set a target height and calculate width to maintain aspect ratio
                target_height = 0.5*inch
                scaled_width = (orig_width / orig_height) * target_height
                
                left_logo.drawHeight = target_height
                left_logo.drawWidth = scaled_width
                
                # Position at top left with proper alignment
                left_logo.drawOn(canvas, self.margin + 0.1*inch, doc.height + 0.65*inch)
            
            # Load and add right logo (WBAA logo)
            right_logo = self._load_image(self.logo_path1)  # WBAA logo
            if right_logo and isinstance(right_logo, Image):
                # Get original image dimensions to preserve aspect ratio
                orig_width = right_logo.imageWidth
                orig_height = right_logo.imageHeight
                
                # Set a target height and calculate width to maintain aspect ratio
                target_height = 0.5*inch  # Match height with other logo for symmetry
                scaled_width = (orig_width / orig_height) * target_height
                
                right_logo.drawHeight = target_height
                right_logo.drawWidth = scaled_width
                
                # Position at top right with proper alignment - adjust vertical position to match left logo
                right_logo.drawOn(canvas, doc.width + self.margin - scaled_width - 0.1*inch, doc.height + 0.65*inch - 0.05*inch)
                    
        except Exception as e:
            logger.error(f"Error adding header elements: {e}")
    
    @tracer.start_as_current_span("generate_evidence_document")
    def generate_evidence_document(
        self,
        output_path: Union[str, Path],
        question: str,
        answer: str,
        citations: List[Dict],
    ) -> Path:
        """Generate a PDF document with evidence citations.
        
        Args:
            output_path: Path to save the PDF
            question: Original question
            answer: Answer to the question
            citations: List of citation dictionaries
            
        Returns:
            Path to the generated PDF
        """
        output_path = Path(output_path)
        
        # Create the document
        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=self.page_size,
            rightMargin=self.margin,
            leftMargin=self.margin,
            topMargin=self.margin + 0.9*inch,  # Increased top margin for logos and header
            bottomMargin=self.margin,
            title=self.title,
            author=self.author,
        )
        
        # Create a function to add logos to each page
        def add_page_elements(canvas, doc):
            self._add_logos_to_canvas(canvas, doc)
        
        # Add content
        elements = []
        
        # Add title (squad text is now added directly to canvas)
        elements.append(Paragraph(self.title, self.styles['Title']))
        elements.append(Spacer(1, 0.25 * inch))
        
        # Add date
        date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        elements.append(Paragraph(f"Generated on: {date_str}", self.styles['Italic']))
        elements.append(Spacer(1, 0.25 * inch))
        
        # Add question
        elements.append(Paragraph("Question:", self.styles['Heading2']))
        elements.append(Paragraph(question, self.styles['Normal']))
        elements.append(Spacer(1, 0.25 * inch))
        
        # Add answer
        elements.append(Paragraph("Answer:", self.styles['Heading2']))
        elements.append(Paragraph(answer, self.styles['Normal']))
        elements.append(Spacer(1, 0.25 * inch))
        
        # Add evidence
        elements.append(Paragraph("Supporting Evidence:", self.styles['Heading2']))
        elements.append(Spacer(1, 0.1 * inch))
        
        # Add each citation
        for i, citation in enumerate(citations):
            # Add citation metadata
            source = citation['metadata'].get('filename', 'Unknown Source')
            page_num = citation['metadata'].get('page_num', None)
            
            # Create citation header with page number if available
            if page_num:
                citation_header = f"Citation {i+1}: {source} (Page {page_num})"
            else:
                citation_header = f"Citation {i+1}: {source}"
                
            elements.append(Paragraph(citation_header, self.styles['Heading3']))
            
            # Add relevance score if available
            if 'relevance_score' in citation:
                score = citation['relevance_score']
                score_str = f"Relevance Score: {score:.2f}"
                elements.append(Paragraph(score_str, self.styles['Italic']))
                elements.append(Spacer(1, 0.1 * inch))
            
            # Add citation text
            citation_text = citation['text']
            elements.append(Paragraph(citation_text, self.styles['Citation']))
            elements.append(Spacer(1, 0.2 * inch))
        
        # Build the document with the onFirstPage and onLaterPages callbacks
        doc.build(elements, onFirstPage=add_page_elements, onLaterPages=add_page_elements)
        
        logger.info("Generated evidence document at %s", output_path)
        return output_path


def generate_evidence_pdf(
    citations: List[Dict],
    output_path: Union[str, Path],
    question: Optional[str] = None,
    answer: Optional[str] = None,
    title: str = "Evidence Document",
    create_annotations: bool = False,
    pdf_dir: Optional[Union[str, Path]] = None
) -> Tuple[Path, Optional[List[Dict]]]:
    """Generate a PDF document with evidence citations.
    
    Args:
        citations: List of citation dictionaries
        output_path: Path to save the PDF
        question: Original question
        answer: Answer to the question
        title: Title for the evidence document
        create_annotations: Whether to create annotation PDFs
        pdf_dir: Directory containing source PDFs
        
    Returns:
        Tuple of (Path to the generated PDF, List of citations with annotation paths)
    """
    generator = EvidenceGenerator(title=title)
    
    if question is None:
        question = "No question provided"
    
    if answer is None:
        answer = "No answer provided"
    
    output_path = generator.generate_evidence_document(
        output_path=output_path,
        question=question,
        answer=answer,
        citations=citations,
    )
    
    # Create annotation PDFs if requested
    if create_annotations:
        try:
            from ..annotations import annotate_citations
            
            # Create annotations directory next to the main PDF
            output_dir = Path(output_path).parent / "annotations"
            
            # Annotate the citations
            annotated_citations = annotate_citations(
                citations=citations,
                output_dir=output_dir,
                pdf_dir=pdf_dir
            )
            
            logger.info(f"Created annotation PDFs in {output_dir}")
            return output_path, annotated_citations
            
        except ImportError as e:
            logger.warning(f"Could not import annotation module: {e}")
            return output_path, None
    
    return output_path, None


if __name__ == "__main__":
    # Configure basic logging
    logging.basicConfig(level=logging.INFO, 
                       format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # Test the evidence generator
    import sys
    import json
    
    if len(sys.argv) < 2:
        print("Usage: python generator.py <output_pdf_path> [<test_data_json>]")
        sys.exit(1)
    
    output_path = sys.argv[1]
    
    # If test data is provided, load it
    if len(sys.argv) > 2:
        test_data_path = sys.argv[2]
        with open(test_data_path, 'r') as f:
            test_data = json.load(f)
    else:
        # Create sample test data
        test_data = {
            "question": "What are the key features of RAG systems?",
            "answer": """
            The key features of Retrieval Augmented Generation (RAG) systems include:
            
            • Integration with external knowledge sources
            • Ability to ground responses in factual data
            • Support for citation and evidence
            • Reduced hallucinations compared to standard LLMs
            • Up-to-date information when connected to current data sources
            """,
            "citations": [
                {
                    "text": "Retrieval Augmented Generation (RAG) combines the strengths of retrieval systems and language models, allowing the model to access and utilize external knowledge sources when generating responses.",
                    "metadata": {
                        "filename": "rag_overview.pdf",
                        "chunk_id": 3
                    },
                    "relevance_score": 0.92
                },
                {
                    "text": "One of the key advantages of RAG is its ability to reduce hallucinations by grounding the generation in factual information from reliable sources.",
                    "metadata": {
                        "filename": "llm_comparison.pdf",
                        "chunk_id": 7
                    },
                    "relevance_score": 0.85
                }
            ]
        }
    
    # Generate the evidence document
    output_pdf, annotated_citations = generate_evidence_pdf(
        citations=test_data["citations"],
        output_path=output_path,
        question=test_data["question"],
        answer=test_data["answer"],
        title="RAG Evidence Document",
        create_annotations=True,
        pdf_dir=os.path.dirname(output_path) if len(sys.argv) <= 2 else None
    )
    
    print(f"Generated evidence PDF at {output_pdf}")
    if annotated_citations:
        print(f"Generated {len(annotated_citations)} annotation PDFs") 