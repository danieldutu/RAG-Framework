"""Telemetry utilities for the RAG package."""

import logging
from typing import Dict, Optional

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, Resource

logger = logging.getLogger(__name__)

def configure_telemetry(
    service_name: str = "rag-pkg",
    attributes: Optional[Dict[str, str]] = None,
    console_export: bool = False
) -> None:
    """Configure OpenTelemetry for the RAG package.
    
    Args:
        service_name: Name of the service for telemetry
        attributes: Optional additional resource attributes
        console_export: Whether to export spans to console (useful for debugging)
    """
    # Create resource with service name and attributes
    resource_attributes = {SERVICE_NAME: service_name}
    if attributes:
        resource_attributes.update(attributes)
    
    resource = Resource.create(resource_attributes)
    
    # Create tracer provider
    tracer_provider = TracerProvider(resource=resource)
    
    # Configure console exporter for debugging if requested
    if console_export:
        console_exporter = ConsoleSpanExporter()
        tracer_provider.add_span_processor(BatchSpanProcessor(console_exporter))
        logger.info("Configured console span exporter for OpenTelemetry")
    
    # Set global tracer provider
    trace.set_tracer_provider(tracer_provider)
    
    logger.info("Configured OpenTelemetry with service name: %s", service_name)


if __name__ == "__main__":
    # Configure basic logging
    logging.basicConfig(level=logging.INFO, 
                        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # Test the telemetry configuration
    configure_telemetry(console_export=True)
    
    # Create a tracer and a span
    tracer = trace.get_tracer(__name__)
    with tracer.start_as_current_span("test_span") as span:
        span.set_attribute("test.attribute", "test_value")
        logger.info("Created test span with attribute") 