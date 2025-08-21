"""Generator module for RAG question answering."""

import logging
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from langchain.text_splitter import RecursiveCharacterTextSplitter
from opentelemetry import trace
from google.cloud import aiplatform
from langchain_google_genai import GoogleGenerativeAI

# Set up logger and tracer
logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)

class RAGGenerator:
    """RAG Generator class for answering questions using retrieved context."""

    def __init__(
        self,
        model_name: str = "gemini-1.5-pro",
        temperature: float = 0.2,
        max_output_tokens: int = 2048,
        top_p: float = 0.8,
        top_k: int = 40,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ):
        """Initialize the RAG Generator.
        
        Args:
            model_name: Name of the Google Gemini model to use
            temperature: Model temperature (0-1)
            max_output_tokens: Maximum output token length
            top_p: Top-p sampling parameter
            top_k: Top-k sampling parameter
            chunk_size: Size of text chunks for splitting
            chunk_overlap: Overlap between chunks
        """
        self.model_name = model_name
        self.model_params = {
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
            "top_p": top_p,
            "top_k": top_k,
        }
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
        
        # Get API key from environment variables
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            logger.warning("GOOGLE_API_KEY not found in environment variables. Authentication may fail.")
        
        # Initialize the LLM with API key
        self.llm = GoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,  # Use API key from environment variables
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_output_tokens=max_output_tokens,
        )
        
        logger.info("Initialized RAGGenerator with model %s", model_name)

    @tracer.start_as_current_span("split_documents")
    def split_documents(self, processed_docs: List[Dict]) -> List[Dict]:
        """Split processed documents into chunks suitable for retrieval.
        
        Args:
            processed_docs: List of processed document dictionaries
            
        Returns:
            List of dictionaries containing chunked text
        """
        chunked_docs = []
        
        for doc in processed_docs:
            pages = doc["pages"]
            metadata = doc["metadata"]
            format_type = doc.get("format", "text")
            
            # Instead of combining all pages, process each page separately 
            # to track page numbers in the chunked data
            for page_num, page_text in enumerate(pages):
                # Skip empty pages
                if not page_text.strip():
                    continue
                    
                # Split the page text into chunks
                page_chunks = self.text_splitter.split_text(page_text)
                
                # Create chunk metadata with page number
                for i, chunk in enumerate(page_chunks):
                    chunk_data = {
                        "text": chunk,
                        "metadata": {
                            **metadata, 
                            "chunk_id": len(chunked_docs),
                            "page_num": page_num + 1  # Pages are 1-indexed for display
                        },
                        "format": format_type
                    }
                    chunked_docs.append(chunk_data)
        
        logger.info("Split %d documents into %d chunks", len(processed_docs), len(chunked_docs))
        return chunked_docs

    @tracer.start_as_current_span("retrieve_context")
    def retrieve_context(self, query: str, chunked_docs: List[Dict], top_k: int = 3) -> List[Dict]:
        """Retrieve the most relevant context chunks for a query.
        
        Args:
            query: The query to retrieve context for
            chunked_docs: List of text chunks with metadata
            top_k: Number of top chunks to retrieve
            
        Returns:
            List of relevant context chunks with metadata
        """
        # Create a more sophisticated relevance score using multiple factors
        scored_chunks = []
        query_words = set(query.lower().split())
        
        # Count word frequency across all documents for IDF calculation
        total_docs = len(chunked_docs)
        word_doc_count = {}
        for chunk in chunked_docs:
            text = chunk["text"].lower()
            words_in_doc = set(text.split())
            for word in words_in_doc:
                word_doc_count[word] = word_doc_count.get(word, 0) + 1
        
        for i, chunk in enumerate(chunked_docs):
            text = chunk["text"]
            text_lower = text.lower()
            text_words = text_lower.split()
            text_word_set = set(text_words)
            
            # Base score: Word overlap (like before)
            overlap = len(query_words.intersection(text_word_set))
            base_score = overlap / max(len(query_words), 1)
            
            # TF-IDF style scoring
            tfidf_score = 0
            for query_word in query_words:
                if query_word in text_word_set:
                    # Term frequency
                    tf = text_lower.count(query_word) / max(len(text_words), 1)
                    # Inverse document frequency
                    idf = 1.0
                    if query_word in word_doc_count:
                        idf = max(0.5, total_docs / (1 + word_doc_count[query_word]))
                    tfidf_score += tf * idf
            
            # Position bias: Chunks from earlier in the document might be more important (introductory material)
            position_bias = 1.0 - (0.5 * (i / max(len(chunked_docs), 1)))
            
            # Exact phrase matching
            phrase_bonus = 0
            for phrase in query.lower().split(","):
                clean_phrase = phrase.strip()
                if len(clean_phrase.split()) > 1 and clean_phrase in text_lower:
                    phrase_bonus += 0.2
            
            # Combine all factors
            final_score = base_score * 0.3 + tfidf_score * 0.4 + position_bias * 0.2 + phrase_bonus
            
            # Add a small random factor to break ties (0-0.05)
            import random
            final_score += random.uniform(0, 0.05)
            
            scored_chunks.append({
                "text": text,
                "metadata": chunk["metadata"],
                "format": chunk.get("format", "text"),
                "score": round(final_score, 2)  # Round to 2 decimal places
            })
        
        # Sort by score in descending order
        sorted_chunks = sorted(scored_chunks, key=lambda x: x["score"], reverse=True)
        
        # Return top k chunks
        top_chunks = sorted_chunks[:top_k]
        logger.info("Retrieved %d relevant chunks for query: %s", len(top_chunks), query)
        
        return top_chunks

    @tracer.start_as_current_span("generate_answer")
    def generate_answer(
        self, 
        query: str, 
        context_chunks: List[Dict]
    ) -> Tuple[str, List[Dict]]:
        """Generate an answer to a query using retrieved context.
        
        Args:
            query: The query to answer
            context_chunks: List of relevant context chunks
            
        Returns:
            Tuple containing (answer, list of citations)
        """
        # Create formatted context string
        context_text = "\n\n---\n\n".join([chunk["text"] for chunk in context_chunks])
        
        # Construct prompt
        prompt = f"""
        Answer the following question based on the provided context.
        If you cannot answer the question based on the context, say "I don't have enough information to answer this question."
        Provide your answer based only on the context provided, not prior knowledge.
        Use bullet points where appropriate.
        
        Context:
        {context_text}
        
        Question: {query}
        
        Answer:
        """
        
        # Generate answer
        try:
            response = self.llm.invoke(prompt)
            answer = response.strip()
            
            # Prepare citations
            citations = []
            for i, chunk in enumerate(context_chunks):
                if chunk["score"] > 0:  # Only include actually relevant chunks
                    citation = {
                        "text": chunk["text"][:200] + "...",  # Truncate for citation
                        "metadata": chunk["metadata"],
                        "relevance_score": chunk["score"]
                    }
                    citations.append(citation)
            
            return answer, citations
            
        except Exception as e:
            logger.error("Error generating answer: %s", e)
            return "An error occurred while generating the answer.", []


def answer_questions(
    processed_docs: List[Dict],
    questions: List[str],
    model_name: str = "gemini-1.5-pro",
    temperature: float = 0.2,
) -> Tuple[List[str], List[List[Dict]]]:
    """Answer a list of questions using a RAG approach.
    
    Args:
        processed_docs: List of processed document dictionaries
        questions: List of questions to answer
        model_name: Name of the Google model to use
        temperature: Model temperature (0-1)
        
    Returns:
        Tuple containing (list of answers, list of citation lists)
    """
    generator = RAGGenerator(
        model_name=model_name,
        temperature=temperature,
    )
    
    # Split documents into chunks
    chunked_docs = generator.split_documents(processed_docs)
    
    answers = []
    all_citations = []
    
    # Process each question
    for question in questions:
        # Retrieve relevant context
        relevant_chunks = generator.retrieve_context(question, chunked_docs)
        
        # Generate answer with citations
        answer, citations = generator.generate_answer(question, relevant_chunks)
        
        answers.append(answer)
        all_citations.append(citations)
    
    return answers, all_citations


if __name__ == "__main__":
    # Test the generator functionality
    from processor import process_pdfs
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python generator.py <pdf_file_path> [<question>]")
        sys.exit(1)
        
    pdf_path = sys.argv[1]
    question = sys.argv[2] if len(sys.argv) > 2 else "What is the main topic of this document?"
    
    # Process the PDF
    processed_data = process_pdfs([pdf_path])
    
    # Answer the question
    answers, citations = answer_questions(processed_data, [question])
    
    print(f"Question: {question}")
    print(f"Answer: {answers[0]}")
    print("\nCitations:")
    for i, citation in enumerate(citations[0]):
        print(f"{i+1}. From {citation['metadata'].get('filename', 'unknown')}:")
        print(f"   {citation['text']}")
        print() 