#!/usr/bin/env python3
"""
Export OpenAPI specification from FastAPI application.

This script:
1. Imports the FastAPI app
2. Exports the OpenAPI JSON schema
3. Saves it to docs/openapi.json
4. Verifies the agent interface schema exists

Usage:
    python scripts/export_openapi.py
"""
import json
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.main import app  # noqa: E402


def export_openapi():
    """Export OpenAPI schema to docs/openapi.json."""
    # Get OpenAPI schema from FastAPI
    openapi_schema = app.openapi()
    
    # Create docs directory if it doesn't exist
    docs_dir = Path(__file__).parent.parent / "docs"
    docs_dir.mkdir(exist_ok=True)
    
    # Write OpenAPI schema
    openapi_path = docs_dir / "openapi.json"
    with open(openapi_path, "w", encoding="utf-8") as f:
        json.dump(openapi_schema, f, indent=2, ensure_ascii=False)
    
    print(f"✅ OpenAPI schema exported to: {openapi_path}")
    print(f"   Title: {openapi_schema.get('info', {}).get('title')}")
    print(f"   Version: {openapi_schema.get('info', {}).get('version')}")
    print(f"   Endpoints: {len(openapi_schema.get('paths', {}))}")
    
    return openapi_path


def verify_agent_interface_schema():
    """Verify that agent interface schema exists and is valid JSON."""
    schema_path = Path(__file__).parent.parent / "docs" / "agent_interface_schema.json"
    
    if not schema_path.exists():
        print(f"⚠️  Agent interface schema not found at: {schema_path}")
        print("   Creating schema from Pydantic models...")
        
        # Import agent schemas
        from app.agents.schemas import AgentInput, AgentOutput  # noqa: E402
        
        # Export JSON schemas
        schema = {
            "AgentInput": AgentInput.model_json_schema(),
            "AgentOutput": AgentOutput.model_json_schema(),
        }
        
        # Write schema
        with open(schema_path, "w", encoding="utf-8") as f:
            json.dump(schema, f, indent=2, ensure_ascii=False)
        
        print(f"✅ Agent interface schema created at: {schema_path}")
    else:
        # Verify it's valid JSON
        try:
            with open(schema_path, "r", encoding="utf-8") as f:
                schema = json.load(f)
            print(f"✅ Agent interface schema verified at: {schema_path}")
            print(f"   Schemas: {', '.join(schema.keys())}")
        except json.JSONDecodeError as e:
            print(f"❌ Agent interface schema is invalid JSON: {e}")
            return False
    
    return True


def main():
    """Main entry point."""
    print("=" * 60)
    print("OpenAPI Documentation Export")
    print("=" * 60)
    print()
    
    # Export OpenAPI schema
    try:
        openapi_path = export_openapi()
    except Exception as e:
        print(f"❌ Failed to export OpenAPI schema: {e}")
        return 1
    
    print()
    
    # Verify agent interface schema
    try:
        if not verify_agent_interface_schema():
            return 1
    except Exception as e:
        print(f"❌ Failed to verify agent interface schema: {e}")
        return 1
    
    print()
    print("=" * 60)
    print("✅ Documentation export complete!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("1. Review the OpenAPI schema at docs/openapi.json")
    print("2. Import into Postman, Swagger UI, or other API tools")
    print("3. Verify all endpoints are documented with request/response schemas")
    print()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
