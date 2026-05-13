"""
Prometheus metrics instrumentation
"""

from prometheus_client import Counter, Histogram, Gauge, Info
from typing import Literal
import time
import logging

logger = logging.getLogger(__name__)

# Define all metrics as specified in design Section 12.2

# 1. Agent execution duration histogram
agent_execution_duration_seconds = Histogram(
    'agent_execution_duration_seconds',
    'Time spent executing each agent',
    ['agent_name', 'status'],
    buckets=[1, 5, 10, 15, 20, 25, 30, 45, 60]
)

# 2. Cache hit counter
cache_hit_total = Counter(
    'cache_hit_total',
    'Total number of cache hits',
    ['ticker']
)

# 3. Cache miss counter
cache_miss_total = Counter(
    'cache_miss_total',
    'Total number of cache misses'
)

# 4. API error counter
api_error_total = Counter(
    'api_error_total',
    'Total number of external API errors',
    ['api_name', 'error_type', 'http_status']
)

# 5. Token usage counter
token_usage_total = Counter(
    'token_usage_total',
    'Total number of tokens used by LLMs',
    ['agent_name', 'model_name', 'token_type']
)

# 6. Active sessions gauge
active_sessions = Gauge(
    'active_sessions',
    'Number of currently active analysis sessions'
)

# 7. Report generation duration histogram
report_generation_duration_seconds = Histogram(
    'report_generation_duration_seconds',
    'Total time to generate a complete report',
    buckets=[10, 20, 30, 40, 50, 60, 75, 90, 120]
)

# Additional useful metrics

# Agent retry counter
agent_retry_total = Counter(
    'agent_retry_total',
    'Total number of agent retries',
    ['agent_name', 'attempt_number']
)

# SSE connection counter
sse_connection_total = Counter(
    'sse_connection_total',
    'Total number of SSE connections',
    ['status']  # connected, disconnected, error
)

# Revision loop counter
revision_loop_total = Counter(
    'revision_loop_total',
    'Total number of revision loops triggered',
    ['iteration_count']
)

# Vector store operations
vector_store_operation_duration_seconds = Histogram(
    'vector_store_operation_duration_seconds',
    'Time spent on vector store operations',
    ['operation'],  # embed, store, retrieve
    buckets=[0.1, 0.5, 1, 2, 5, 10]
)


class MetricsRecorder:
    """
    Helper class for recording metrics during analysis sessions
    """
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.start_time = time.time()
        self.agent_start_times = {}
    
    def record_agent_start(self, agent_name: str):
        """
        Record agent execution start
        
        Args:
            agent_name: Name of the agent
        """
        self.agent_start_times[agent_name] = time.time()
        logger.debug(f"Agent {agent_name} started for session {self.session_id}")
    
    def record_agent_complete(
        self,
        agent_name: str,
        status: Literal["completed", "failed"]
    ):
        """
        Record agent execution completion
        
        Args:
            agent_name: Name of the agent
            status: Execution status (completed or failed)
        """
        if agent_name in self.agent_start_times:
            duration = time.time() - self.agent_start_times[agent_name]
            agent_execution_duration_seconds.labels(
                agent_name=agent_name,
                status=status
            ).observe(duration)
            
            # Check SLA thresholds and log warnings
            sla_thresholds = {
                "SEC_Filer": 30,
                "Sentiment_Analyst": 20,
                "Technical_Analyst": 20,
                "Critic": 15,
            }
            
            threshold = sla_thresholds.get(agent_name, 30)
            if duration > threshold:
                logger.warning(
                    f"Agent {agent_name} exceeded SLA: {duration:.2f}s > {threshold}s "
                    f"(session: {self.session_id})"
                )
            
            del self.agent_start_times[agent_name]
            logger.debug(
                f"Agent {agent_name} {status} in {duration:.2f}s "
                f"(session: {self.session_id})"
            )
    
    def record_cache_hit(self, ticker: str):
        """
        Record cache hit
        
        Args:
            ticker: Stock ticker symbol
        """
        cache_hit_total.labels(ticker=ticker).inc()
        logger.info(f"Cache hit for {ticker} (session: {self.session_id})")
    
    def record_cache_miss(self):
        """Record cache miss"""
        cache_miss_total.inc()
        logger.info(f"Cache miss (session: {self.session_id})")
    
    def record_api_error(
        self,
        api_name: str,
        error_type: str,
        http_status: str = "unknown"
    ):
        """
        Record external API error
        
        Args:
            api_name: Name of the API (edgar, newsapi, reddit, yfinance)
            error_type: Type of error (timeout, connection, http_error, etc.)
            http_status: HTTP status code if applicable
        """
        api_error_total.labels(
            api_name=api_name,
            error_type=error_type,
            http_status=http_status
        ).inc()
        logger.error(
            f"API error: {api_name} - {error_type} (status: {http_status}, "
            f"session: {self.session_id})"
        )
    
    def record_token_usage(
        self,
        agent_name: str,
        model_name: str,
        prompt_tokens: int,
        completion_tokens: int
    ):
        """
        Record LLM token usage
        
        Args:
            agent_name: Name of the agent
            model_name: LLM model name
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens
        """
        token_usage_total.labels(
            agent_name=agent_name,
            model_name=model_name,
            token_type="prompt"
        ).inc(prompt_tokens)
        
        token_usage_total.labels(
            agent_name=agent_name,
            model_name=model_name,
            token_type="completion"
        ).inc(completion_tokens)
        
        logger.debug(
            f"Token usage: {agent_name}/{model_name} - "
            f"prompt: {prompt_tokens}, completion: {completion_tokens} "
            f"(session: {self.session_id})"
        )
    
    def record_agent_retry(self, agent_name: str, attempt_number: int):
        """
        Record agent retry attempt
        
        Args:
            agent_name: Name of the agent
            attempt_number: Retry attempt number (1, 2, 3)
        """
        agent_retry_total.labels(
            agent_name=agent_name,
            attempt_number=str(attempt_number)
        ).inc()
        logger.warning(
            f"Agent {agent_name} retry attempt {attempt_number} "
            f"(session: {self.session_id})"
        )
    
    def record_revision_loop(self, iteration_count: int):
        """
        Record revision loop execution
        
        Args:
            iteration_count: Number of iterations performed (1, 2, 3)
        """
        revision_loop_total.labels(
            iteration_count=str(iteration_count)
        ).inc()
        logger.info(
            f"Revision loop completed with {iteration_count} iterations "
            f"(session: {self.session_id})"
        )
    
    def record_report_complete(self):
        """Record complete report generation"""
        duration = time.time() - self.start_time
        report_generation_duration_seconds.observe(duration)
        
        # Check overall SLA
        if duration > 60:
            logger.warning(
                f"Report generation exceeded 60s SLA: {duration:.2f}s "
                f"(session: {self.session_id})"
            )
        else:
            logger.info(
                f"Report generated in {duration:.2f}s "
                f"(session: {self.session_id})"
            )
    
    def record_vector_store_operation(
        self,
        operation: Literal["embed", "store", "retrieve"],
        duration: float
    ):
        """
        Record vector store operation duration
        
        Args:
            operation: Type of operation
            duration: Duration in seconds
        """
        vector_store_operation_duration_seconds.labels(
            operation=operation
        ).observe(duration)
        logger.debug(
            f"Vector store {operation} took {duration:.2f}s "
            f"(session: {self.session_id})"
        )


def increment_active_sessions():
    """Increment active sessions gauge"""
    active_sessions.inc()


def decrement_active_sessions():
    """Decrement active sessions gauge"""
    active_sessions.dec()


def record_sse_connection(status: Literal["connected", "disconnected", "error"]):
    """
    Record SSE connection event
    
    Args:
        status: Connection status
    """
    sse_connection_total.labels(status=status).inc()


def get_cache_hit_rate() -> float:
    """
    Calculate cache hit rate
    
    Returns:
        Cache hit rate as a percentage (0-100)
    """
    try:
        hits = cache_hit_total._value.get()
        misses = cache_miss_total._value.get()
        total = hits + misses
        
        if total == 0:
            return 0.0
        
        return (hits / total) * 100
    except Exception as e:
        logger.error(f"Failed to calculate cache hit rate: {e}")
        return 0.0
