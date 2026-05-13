"""
Property-based tests for citation handling.

Tests Properties 9 and 10 from the design document.
"""

import pytest
from hypothesis import given, settings, strategies as st
from datetime import datetime
import json

from app.agents.schemas import Citation


class TestCitationProperties:
    """Property-based tests for citation schema and serialization."""

    @given(
        source_type=st.sampled_from(["sec_filing", "news_article", "reddit_post", "market_data"]),
        source_identifier=st.text(min_size=1, max_size=200),
        claim_text=st.text(min_size=1, max_size=500),
    )
    @settings(max_examples=100)
    def test_citation_schema_completeness(
        self,
        source_type: str,
        source_identifier: str,
        claim_text: str,
    ):
        """
        Property 9: Citation Schema Completeness
        
        Validates: Requirements 9.3
        
        Every citation must have all required fields populated:
        - source_type
        - source_identifier
        - retrieval_timestamp
        - claim_text
        
        All fields must be non-null and non-empty strings (except timestamp).
        """
        # Create a citation
        citation = Citation(
            session_id="test-session-123",
            agent_name="Test_Agent",
            source_type=source_type,
            source_identifier=source_identifier,
            source_url=f"https://example.com/{source_identifier}",
            claim_text=claim_text,
            content_hash="abc123def456",
            retrieval_timestamp=datetime.utcnow(),
            metadata={},
        )
        
        # Assert all required fields are present and non-null
        assert citation.source_type is not None, "source_type must not be None"
        assert citation.source_type != "", "source_type must not be empty"
        assert citation.source_type in ["sec_filing", "news_article", "reddit_post", "market_data"]
        
        assert citation.source_identifier is not None, "source_identifier must not be None"
        assert citation.source_identifier != "", "source_identifier must not be empty"
        
        assert citation.retrieval_timestamp is not None, "retrieval_timestamp must not be None"
        assert isinstance(citation.retrieval_timestamp, datetime), "retrieval_timestamp must be datetime"
        
        assert citation.claim_text is not None, "claim_text must not be None"
        assert citation.claim_text != "", "claim_text must not be empty"
        
        # Assert session_id and agent_name are also present
        assert citation.session_id is not None
        assert citation.agent_name is not None

    @given(
        source_type=st.sampled_from(["sec_filing", "news_article", "reddit_post", "market_data"]),
        source_identifier=st.text(min_size=1, max_size=200),
        claim_text=st.text(min_size=1, max_size=500),
        source_url=st.one_of(st.none(), st.text(min_size=10, max_size=200)),
    )
    @settings(max_examples=100)
    def test_citation_round_trip_serialization(
        self,
        source_type: str,
        source_identifier: str,
        claim_text: str,
        source_url: str,
    ):
        """
        Property 10: Citation Round-Trip Serialization
        
        Validates: Requirements 9.6
        
        Serializing a Citation to JSON and deserializing it back
        must produce an equivalent Citation object.
        """
        # Create original citation
        original = Citation(
            session_id="test-session-456",
            agent_name="Test_Agent",
            source_type=source_type,
            source_identifier=source_identifier,
            source_url=source_url or f"https://example.com/{source_identifier}",
            claim_text=claim_text,
            content_hash="hash123",
            retrieval_timestamp=datetime(2024, 1, 15, 12, 30, 45),  # Fixed timestamp for determinism
            metadata={"key": "value"},
        )
        
        # Serialize to JSON
        json_str = original.model_dump_json()
        
        # Verify it's valid JSON
        json_obj = json.loads(json_str)
        assert isinstance(json_obj, dict), "Serialized citation must be a JSON object"
        
        # Deserialize back to Citation
        deserialized = Citation.model_validate_json(json_str)
        
        # Assert all fields match
        assert deserialized.session_id == original.session_id
        assert deserialized.agent_name == original.agent_name
        assert deserialized.source_type == original.source_type
        assert deserialized.source_identifier == original.source_identifier
        assert deserialized.source_url == original.source_url
        assert deserialized.claim_text == original.claim_text
        assert deserialized.content_hash == original.content_hash
        assert deserialized.metadata == original.metadata
        
        # Timestamp comparison (allowing for microsecond precision)
        assert deserialized.retrieval_timestamp == original.retrieval_timestamp
        
        # Verify the objects are equivalent
        assert deserialized.model_dump() == original.model_dump()
