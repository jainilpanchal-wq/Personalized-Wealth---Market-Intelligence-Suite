"""
OpenTelemetry distributed tracing configuration
"""

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.celery import CeleryInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.trace import Status, StatusCode
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


def configure_tracing(
    service_name: str = "wealth-intelligence-backend",
    service_version: str = "1.0.0",
    otlp_endpoint: Optional[str] = None,
    enable_console_export: bool = False,
) -> TracerProvider:
    """
    Configure OpenTelemetry tracing with OTLP exporter
    
    Args:
        service_name: Name of the service
        service_version: Version of the service
        otlp_endpoint: OTLP collector endpoint (e.g., "http://localhost:4317")
        enable_console_export: Whether to export traces to console (for debugging)
    
    Returns:
        Configured TracerProvider
    """
    # Create resource with service information
    resource = Resource.create({
        SERVICE_NAME: service_name,
        SERVICE_VERSION: service_version,
        "deployment.environment": "production",
    })
    
    # Create tracer provider
    provider = TracerProvider(resource=resource)
    
    # Add OTLP exporter if endpoint provided
    if otlp_endpoint:
        try:
            otlp_exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
            provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
            logger.info(f"OTLP trace exporter configured: {otlp_endpoint}")
        except Exception as e:
            logger.error(f"Failed to configure OTLP exporter: {e}")
    
    # Add console exporter for debugging
    if enable_console_export:
        console_exporter = ConsoleSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(console_exporter))
        logger.info("Console trace exporter configured")
    
    # Set as global tracer provider
    trace.set_tracer_provider(provider)
    
    return provider


def instrument_fastapi(app):
    """
    Instrument FastAPI application with OpenTelemetry
    
    Args:
        app: FastAPI application instance
    """
    FastAPIInstrumentor.instrument_app(app)
    logger.info("FastAPI instrumented with OpenTelemetry")


def instrument_celery():
    """
    Instrument Celery with OpenTelemetry
    """
    CeleryInstrumentor().instrument()
    logger.info("Celery instrumented with OpenTelemetry")


def instrument_redis(redis_client):
    """
    Instrument Redis client with OpenTelemetry
    
    Args:
        redis_client: Redis client instance
    """
    RedisInstrumentor().instrument(redis_client=redis_client)
    logger.info("Redis instrumented with OpenTelemetry")


def instrument_sqlalchemy(engine):
    """
    Instrument SQLAlchemy engine with OpenTelemetry
    
    Args:
        engine: SQLAlchemy engine instance
    """
    SQLAlchemyInstrumentor().instrument(engine=engine)
    logger.info("SQLAlchemy instrumented with OpenTelemetry")


class AnalysisTracer:
    """
    Custom tracer for analysis session workflows
    """
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.tracer = trace.get_tracer(__name__)
    
    def start_analysis_span(self, ticker: str, company_name: str):
        """
        Start root span for analysis session
        
        Returns:
            Span context manager
        """
        return self.tracer.start_as_current_span(
            "analysis_session",
            attributes={
                "session_id": self.session_id,
                "ticker": ticker,
                "company_name": company_name,
            }
        )
    
    def start_validation_span(self):
        """Start span for query validation"""
        return self.tracer.start_as_current_span(
            "validate_query",
            attributes={"session_id": self.session_id}
        )
    
    def start_cache_lookup_span(self, ticker: str):
        """Start span for cache lookup"""
        return self.tracer.start_as_current_span(
            "cache_lookup",
            attributes={
                "session_id": self.session_id,
                "ticker": ticker,
            }
        )
    
    def start_dispatch_span(self):
        """Start span for parallel agent dispatch"""
        return self.tracer.start_as_current_span(
            "dispatch_parallel_agents",
            attributes={"session_id": self.session_id}
        )
    
    def start_agent_span(self, agent_name: str):
        """
        Start span for individual agent execution
        
        Args:
            agent_name: Name of the agent (SEC_Filer, Sentiment_Analyst, etc.)
        """
        return self.tracer.start_as_current_span(
            f"agent_{agent_name}",
            attributes={
                "session_id": self.session_id,
                "agent_name": agent_name,
            }
        )
    
    def start_external_api_span(self, api_name: str, endpoint: str):
        """
        Start span for external API call
        
        Args:
            api_name: Name of the API (edgar, newsapi, reddit, yfinance)
            endpoint: API endpoint being called
        """
        return self.tracer.start_as_current_span(
            f"external_api_{api_name}",
            attributes={
                "session_id": self.session_id,
                "api_name": api_name,
                "endpoint": endpoint,
            }
        )
    
    def start_llm_call_span(self, model: str, task: str):
        """
        Start span for LLM call
        
        Args:
            model: Model name (mistral:7b, qwen2.5:7b, etc.)
            task: Task type (summarization, extraction, sentiment, contradiction)
        """
        return self.tracer.start_as_current_span(
            "llm_call",
            attributes={
                "session_id": self.session_id,
                "model": model,
                "task": task,
            }
        )
    
    def start_summary_generation_span(self):
        """Start span for AI summary generation"""
        return self.tracer.start_as_current_span(
            "generate_summary",
            attributes={"session_id": self.session_id}
        )
    
    def start_store_emit_span(self):
        """Start span for storing and emitting results"""
        return self.tracer.start_as_current_span(
            "store_and_emit",
            attributes={"session_id": self.session_id}
        )
    
    def record_error(self, span, error: Exception):
        """
        Record error in span
        
        Args:
            span: Current span
            error: Exception that occurred
        """
        span.set_status(Status(StatusCode.ERROR, str(error)))
        span.record_exception(error)
    
    def add_event(self, span, event_name: str, attributes: Optional[Dict[str, Any]] = None):
        """
        Add event to span
        
        Args:
            span: Current span
            event_name: Name of the event
            attributes: Optional event attributes
        """
        span.add_event(event_name, attributes=attributes or {})
    
    def set_attributes(self, span, attributes: Dict[str, Any]):
        """
        Set multiple attributes on span
        
        Args:
            span: Current span
            attributes: Dictionary of attributes to set
        """
        for key, value in attributes.items():
            span.set_attribute(key, value)


def get_current_span():
    """
    Get the current active span
    
    Returns:
        Current span or None
    """
    return trace.get_current_span()


def add_span_attribute(key: str, value: Any):
    """
    Add attribute to current span
    
    Args:
        key: Attribute key
        value: Attribute value
    """
    span = get_current_span()
    if span:
        span.set_attribute(key, value)


def add_span_event(event_name: str, attributes: Optional[Dict[str, Any]] = None):
    """
    Add event to current span
    
    Args:
        event_name: Name of the event
        attributes: Optional event attributes
    """
    span = get_current_span()
    if span:
        span.add_event(event_name, attributes=attributes or {})


def record_span_error(error: Exception):
    """
    Record error in current span
    
    Args:
        error: Exception that occurred
    """
    span = get_current_span()
    if span:
        span.set_status(Status(StatusCode.ERROR, str(error)))
        span.record_exception(error)
