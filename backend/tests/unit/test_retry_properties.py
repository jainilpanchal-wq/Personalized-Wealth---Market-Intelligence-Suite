"""
Property-based tests for retry logic with exponential backoff.

Property 13: Retry Backoff Sequence
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.core.retry import with_retry


# ============================================================
# Property 13: Retry Backoff Sequence
# ============================================================
# Validates: Requirements 13.1, 13.2
# Assertion: Retry decorator must implement exponential backoff
#            with delays [1.0, 2.0, 4.0] seconds and max 4 attempts.
# ============================================================

@pytest.mark.asyncio
@given(failures_before_success=st.integers(min_value=1, max_value=3))
@settings(max_examples=20, deadline=None)
async def test_property_13_retry_backoff_sequence(failures_before_success: int):
    """
    Property 13: Retry Backoff Sequence
    
    Given an external API that fails N times (1 ≤ N ≤ 3) then succeeds,
    when the retry decorator is applied with max_retries=3,
    then:
      1. Sleep durations must follow exponential backoff: base_delay * (2 ** attempt)
         For base_delay=1.0: [1.0, 2.0, 4.0] for attempts 0, 1, 2
      2. Total attempts must be ≤ 4 (initial + 3 retries)
      3. Function eventually succeeds if N ≤ 3
    """
    call_count = 0
    sleep_durations = []
    
    # Mock function that fails N times then succeeds
    async def mock_api_call():
        nonlocal call_count
        call_count += 1
        if call_count <= failures_before_success:
            raise Exception(f"API failure {call_count}")
        return {"status": "success", "data": "test"}
    
    # Mock asyncio.sleep to capture sleep durations
    original_sleep = asyncio.sleep
    
    async def mock_sleep(duration):
        sleep_durations.append(duration)
        # Don't actually sleep in tests
        await original_sleep(0)
    
    with patch("asyncio.sleep", side_effect=mock_sleep):
        # Apply retry decorator
        decorated_func = with_retry(max_retries=3, base_delay=1.0)(mock_api_call)
        
        # Execute the function
        result = await decorated_func()
        
        # Assertions
        
        # 1. Total attempts should be failures_before_success + 1 (final success)
        assert call_count == failures_before_success + 1, (
            f"Expected {failures_before_success + 1} attempts, got {call_count}"
        )
        
        # 2. Total attempts must not exceed 4 (initial + 3 retries)
        assert call_count <= 4, (
            f"Retry limit violated: {call_count} attempts (max 4)"
        )
        
        # 3. Sleep durations must follow exponential backoff
        # Formula: base_delay * (backoff_multiplier ** attempt)
        # For base_delay=1.0, backoff_multiplier=2.0:
        #   attempt 0 (1st retry): 1.0 * (2 ** 0) = 1.0
        #   attempt 1 (2nd retry): 1.0 * (2 ** 1) = 2.0
        #   attempt 2 (3rd retry): 1.0 * (2 ** 2) = 4.0
        expected_sleeps = [1.0 * (2.0 ** i) for i in range(failures_before_success)]
        assert sleep_durations == expected_sleeps, (
            f"Backoff sequence incorrect: expected {expected_sleeps}, "
            f"got {sleep_durations}"
        )
        
        # 4. Function must eventually succeed
        assert result["status"] == "success", "Function should succeed after retries"


@pytest.mark.asyncio
async def test_retry_exhaustion_after_max_attempts():
    """
    Verify that retry decorator raises exception after max_retries exhausted.
    """
    call_count = 0
    
    async def always_fails():
        nonlocal call_count
        call_count += 1
        raise Exception(f"Persistent failure {call_count}")
    
    # Mock sleep to avoid delays
    with patch("asyncio.sleep", new_callable=AsyncMock):
        decorated_func = with_retry(max_retries=3, base_delay=1.0)(always_fails)
        
        # Should raise after 4 attempts (initial + 3 retries)
        with pytest.raises(Exception, match="Persistent failure"):
            await decorated_func()
        
        # Verify exactly 4 attempts were made
        assert call_count == 4, f"Expected 4 attempts, got {call_count}"


@pytest.mark.asyncio
async def test_retry_immediate_success():
    """
    Verify that retry decorator doesn't retry when function succeeds immediately.
    """
    call_count = 0
    sleep_count = 0
    
    async def succeeds_immediately():
        nonlocal call_count
        call_count += 1
        return {"status": "success"}
    
    async def mock_sleep(duration):
        nonlocal sleep_count
        sleep_count += 1
    
    with patch("asyncio.sleep", side_effect=mock_sleep):
        decorated_func = with_retry(max_retries=3, base_delay=1.0)(succeeds_immediately)
        result = await decorated_func()
        
        # Should succeed on first attempt
        assert call_count == 1, "Should only call once on immediate success"
        assert sleep_count == 0, "Should not sleep on immediate success"
        assert result["status"] == "success"


@pytest.mark.asyncio
async def test_retry_backoff_calculation():
    """
    Verify exponential backoff calculation: delay = base_delay * (2 ** attempt)
    """
    sleep_durations = []
    
    async def fails_three_times():
        if len(sleep_durations) < 3:
            raise Exception("Retry me")
        return "success"
    
    async def mock_sleep(duration):
        sleep_durations.append(duration)
        await asyncio.sleep(0)
    
    with patch("asyncio.sleep", side_effect=mock_sleep):
        decorated_func = with_retry(max_retries=3, base_delay=1.0)(fails_three_times)
        result = await decorated_func()
        
        # Verify backoff sequence: 1.0, 2.0, 4.0
        assert sleep_durations == [1.0, 2.0, 4.0], (
            f"Backoff calculation incorrect: {sleep_durations}"
        )


@pytest.mark.asyncio
async def test_retry_with_different_base_delay():
    """
    Verify retry decorator respects custom base_delay parameter.
    """
    sleep_durations = []
    
    async def fails_twice():
        if len(sleep_durations) < 2:
            raise Exception("Retry me")
        return "success"
    
    async def mock_sleep(duration):
        sleep_durations.append(duration)
        await asyncio.sleep(0)
    
    with patch("asyncio.sleep", side_effect=mock_sleep):
        # Use base_delay=2.0 instead of default 1.0
        decorated_func = with_retry(max_retries=3, base_delay=2.0)(fails_twice)
        result = await decorated_func()
        
        # Verify backoff sequence: 2.0, 4.0 (base_delay * 2^0, base_delay * 2^1)
        assert sleep_durations == [2.0, 4.0], (
            f"Custom base_delay not respected: {sleep_durations}"
        )


@pytest.mark.asyncio
@given(
    max_retries=st.integers(min_value=1, max_value=5),
    base_delay=st.floats(min_value=0.5, max_value=3.0),
)
@settings(max_examples=30, deadline=None)
async def test_retry_configuration_invariants(max_retries: int, base_delay: float):
    """
    Property test: Verify retry decorator respects configuration parameters.
    
    Invariants:
    1. Total attempts ≤ max_retries + 1
    2. Each sleep duration = base_delay * (2 ** attempt_number)
    3. Number of sleeps = min(failures, max_retries)
    """
    call_count = 0
    sleep_durations = []
    
    # Fail exactly max_retries times, then succeed
    async def controlled_failure():
        nonlocal call_count
        call_count += 1
        if call_count <= max_retries:
            raise Exception(f"Failure {call_count}")
        return "success"
    
    async def mock_sleep(duration):
        sleep_durations.append(duration)
        await asyncio.sleep(0)
    
    with patch("asyncio.sleep", side_effect=mock_sleep):
        decorated_func = with_retry(
            max_retries=max_retries,
            base_delay=base_delay
        )(controlled_failure)
        
        result = await decorated_func()
        
        # Invariant 1: Total attempts = max_retries + 1
        assert call_count == max_retries + 1, (
            f"Expected {max_retries + 1} attempts, got {call_count}"
        )
        
        # Invariant 2: Sleep durations follow exponential backoff
        expected_sleeps = [base_delay * (2 ** i) for i in range(max_retries)]
        assert len(sleep_durations) == len(expected_sleeps), (
            f"Sleep count mismatch: expected {len(expected_sleeps)}, "
            f"got {len(sleep_durations)}"
        )
        
        for i, (actual, expected) in enumerate(zip(sleep_durations, expected_sleeps)):
            assert abs(actual - expected) < 0.01, (
                f"Sleep duration {i} incorrect: expected {expected}, got {actual}"
            )
        
        # Invariant 3: Function eventually succeeds
        assert result == "success"
