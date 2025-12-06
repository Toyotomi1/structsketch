# StructSketch - AI Data Structure Visualizer

## Overview

StructSketch is a web-based application that leverages AI to automatically generate visual diagrams of data structures. Users provide text descriptions of data structures (linked lists, stacks, queues, binary trees, graphs, etc.), and the application uses Hugging Face's language models to generate Mermaid.js diagram code, which is then rendered as interactive visualizations in the browser.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture

**Technology Stack**: Vanilla JavaScript with Mermaid.js for diagram rendering

**Design Pattern**: Single-page application (SPA) with client-side rendering
- The application uses a straightforward HTML/CSS/JavaScript approach without frontend frameworks
- Mermaid.js (version 10.6.1) is loaded via CDN for diagram visualization
- Font Awesome is integrated for iconography
- Custom CSS with CSS variables for theming and styling

**Rationale**: 
- Simplicity and minimal dependencies reduce complexity
- Mermaid.js provides powerful diagramming capabilities without custom rendering logic
- CDN delivery ensures fast loading and reduces bundle size

### Backend Architecture

**Framework**: Flask (Python web framework)

**Design Pattern**: RESTful API server
- Lightweight Flask application serving both static content and API endpoints
- Single `main.py` entry point keeps the codebase simple and maintainable
- Template rendering for the main interface using Jinja2 (Flask's default)

**Rationale**:
- Flask provides minimal overhead while offering essential web server capabilities
- Python ecosystem offers excellent AI/ML integration libraries
- Simple deployment model suitable for containerized environments like Replit

### AI Integration

**Service**: Hugging Face Inference API

**Model Strategy**: Fallback chain with multiple models
- Primary: `meta-llama/Llama-3.2-3B-Instruct`
- Fallback 1: `HuggingFaceH4/zephyr-7b-beta`
- Fallback 2: `microsoft/Phi-3-mini-4k-instruct`

**Rationale**:
- Multiple model fallback ensures reliability if one model is unavailable
- Instruction-tuned models are better at following structured output requirements
- External API approach avoids hosting models locally, reducing infrastructure costs
- Token-based authentication keeps API keys secure in environment variables

**Prompt Engineering**:
- Structured prompts with explicit rules for different data structure types
- Output constraints to generate clean Mermaid code without markdown wrappers
- Styling directives embedded in prompt for colorful, visually appealing diagrams

### Authentication & Security

**API Key Management**: Environment variable-based configuration
- `HUGGINGFACE_API_TOKEN` stored as environment variable
- Graceful degradation when token is unavailable

**Rationale**:
- Environment variables prevent hardcoding secrets in source code
- Follows 12-factor app methodology for configuration management

### Application Flow

1. User inputs data structure description in the web interface
2. Frontend sends description to Flask backend via AJAX/fetch
3. Backend constructs AI prompt and queries Hugging Face API
4. AI generates Mermaid.js diagram code
5. Backend returns Mermaid code to frontend
6. Frontend uses Mermaid.js library to render the diagram

## External Dependencies

### Third-Party Services

**Hugging Face Inference API**
- Purpose: AI-powered text generation for creating Mermaid diagram code
- Authentication: API token via environment variable
- Models used: Llama 3.2, Zephyr 7B, Phi-3 (fallback chain)

### Frontend Libraries (CDN-hosted)

**Mermaid.js** (v10.6.1)
- Purpose: Client-side diagram rendering from text-based definitions
- Supports flowcharts, graphs, and various diagram types

**Font Awesome** (v6.4.0)
- Purpose: Icon library for UI elements

### Python Dependencies

**Flask** (v2.3.3)
- Web framework for routing, templating, and request handling

**requests** (v2.31.0)
- HTTP library for making API calls (though huggingface_hub may handle this)

**python-dotenv** (v1.0.0)
- Environment variable management for local development

**huggingface_hub**
- Official Hugging Face client library for API interactions
- Note: Missing from requirements.txt but imported in main.py

### Infrastructure Assumptions

- Application designed for Replit hosting environment
- Expects environment variable configuration support
- No database required (stateless application)
- No persistent storage needed