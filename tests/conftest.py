"""Pytest fixtures for omni-librarian tests."""

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest

from omni_librarian.core.config import LibrarianConfig
from omni_librarian.core.models import (
    ContentBlock,
    DocumentMetadata,
    InputFormat,
    ParsedDocument,
    ParserStatus,
)


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_config() -> LibrarianConfig:
    """Create a sample configuration for tests."""
    return LibrarianConfig()


@pytest.fixture
def sample_metadata() -> DocumentMetadata:
    """Create sample document metadata."""
    return DocumentMetadata(
        source_path="/test/physics_textbook.pdf",
        source_type=InputFormat.PDF,
        file_hash="abc123def456",
        file_size_bytes=1024000,
        title="Introduction to Quantum Mechanics",
        authors=["David J. Griffiths"],
        collection="physics",
    )


@pytest.fixture
def sample_content_blocks() -> list[ContentBlock]:
    """Create sample content blocks with math and code."""
    return [
        ContentBlock(
            block_id="h1",
            block_type="heading",
            content="Chapter 1: The Wave Function",
            section_path=["Chapter 1"],
        ),
        ContentBlock(
            block_id="p1",
            block_type="text",
            content="The wave function contains all the information about a quantum system.",
            page_number=1,
            section_path=["Chapter 1"],
        ),
        ContentBlock(
            block_id="eq1",
            block_type="equation",
            content=r"$$i\hbar\frac{\partial}{\partial t}\Psi = \hat{H}\Psi$$",
            page_number=2,
            section_path=["Chapter 1", "Section 1.1"],
            is_inline=False,
        ),
        ContentBlock(
            block_id="p2",
            block_type="text",
            content="This is the time-dependent Schrödinger equation, where $\\hbar$ is the reduced Planck constant.",
            page_number=2,
            section_path=["Chapter 1", "Section 1.1"],
        ),
        ContentBlock(
            block_id="code1",
            block_type="code",
            content="```python\nimport numpy as np\n\ndef wave_function(x, t):\n    return np.exp(1j * (k*x - omega*t))\n```",
            page_number=3,
            section_path=["Chapter 1", "Section 1.2"],
            language="python",
        ),
    ]


@pytest.fixture
def sample_parsed_document(
    sample_metadata: DocumentMetadata,
    sample_content_blocks: list[ContentBlock],
) -> ParsedDocument:
    """Create a sample parsed document."""
    return ParsedDocument(
        metadata=sample_metadata,
        content_blocks=sample_content_blocks,
        table_of_contents=[
            {"level": 1, "title": "Chapter 1: The Wave Function", "block_id": "h1"},
        ],
        raw_markdown="\n\n".join(b.content for b in sample_content_blocks),
        quality_score=0.95,
        status=ParserStatus.SUCCESS,
        parser_used="docling-2.0",
    )


@pytest.fixture
def sample_pdf_path(temp_dir: Path) -> Path:
    """Create a sample PDF file path (file won't actually exist)."""
    return temp_dir / "sample.pdf"


@pytest.fixture
def sample_markdown_content() -> str:
    """Sample markdown content with math and code."""
    return r'''# Quantum Mechanics

## The Schrödinger Equation

The time-independent Schrödinger equation is:

$$\hat{H}\psi = E\psi$$

where $\hat{H}$ is the Hamiltonian operator:

$$\hat{H} = -\frac{\hbar^2}{2m}\nabla^2 + V(\mathbf{r})$$

## Python Implementation

```python
import numpy as np
from scipy.linalg import eigh

def solve_schrodinger(H):
    """Solve the time-independent Schrödinger equation."""
    energies, wavefunctions = eigh(H)
    return energies, wavefunctions
```

The eigenvalues are the energy levels of the system.
'''


@pytest.fixture
def sample_markdown_file(temp_dir: Path, sample_markdown_content: str) -> Path:
    """Create a sample markdown file."""
    path = temp_dir / "sample.md"
    path.write_text(sample_markdown_content, encoding="utf-8")
    return path


@pytest.fixture
def sample_pdf_with_math(temp_dir: Path) -> Path:
    """Create a sample PDF-like content with math equations."""
    path = temp_dir / "math_document.pdf"
    # Write mock PDF content - in real tests this would be mocked by parsers
    content = b"%PDF-1.4\n% Mock PDF with math content\n%%EOF"
    path.write_bytes(content)
    return path


@pytest.fixture
def sample_pdf_with_code(temp_dir: Path) -> Path:
    """Create a sample PDF-like content with code blocks."""
    path = temp_dir / "code_document.pdf"
    # Write mock PDF content - in real tests this would be mocked by parsers
    content = b"%PDF-1.4\n% Mock PDF with code blocks\n%%EOF"
    path.write_bytes(content)
    return path


@pytest.fixture
def corrupted_file(temp_dir: Path) -> Path:
    """Create a corrupted/invalid file."""
    path = temp_dir / "corrupted.pdf"
    # Write invalid/corrupted content
    content = b"\x00\x01\x02\x03CORRUPTED\xff\xfe\xfd"
    path.write_bytes(content)
    return path


@pytest.fixture
def sample_epub_content() -> str:
    """Sample EPUB-like content."""
    return """<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0">
    <metadata>
        <dc:title>Sample EPUB Document</dc:title>
        <dc:creator>Test Author</dc:creator>
    </metadata>
    <manifest>
        <item id="chapter1" href="chapter1.xhtml" media-type="application/xhtml+xml"/>
    </manifest>
</package>
"""


@pytest.fixture
def large_document_content() -> str:
    """Large document content for performance/edge testing."""
    sections = []
    for i in range(50):
        sections.append(f"""## Section {i}: Advanced Topics

This is section {i} containing substantial content for testing chunking behavior.
The content includes multiple paragraphs to ensure realistic testing scenarios.

### Subsection {i}.1: Theory

Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor
incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud
exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.

The fundamental equation for this section is:

$$E_{i} = \\frac{{1}}{{2}}mv_{i}^2 + V(x_{i})$$

where $v_{i}$ is the velocity and $V(x_{i})$ is the potential energy function.

### Subsection {i}.2: Implementation

Here's a sample implementation:

```python
def compute_energy_{i}(mass, velocity, position):
    '''Compute total energy for section {i}.'''
    kinetic = 0.5 * mass * velocity**2
    potential = compute_potential(position)
    return kinetic + potential

class Simulation_{i}:
    def __init__(self, params):
        self.params = params
        self.timestep = 0.01

    def run(self, iterations):
        for i in range(iterations):
            self.step()
```

### Subsection {i}.3: Results

The analysis shows that the system behaves according to theoretical predictions.
Additional validation is required to ensure robustness across edge cases.

""")
    return "\n\n".join(sections)


@pytest.fixture
def temp_chromadb(temp_dir: Path) -> Generator[Path, None, None]:
    """Create isolated ChromaDB for testing."""
    db_path = temp_dir / "chroma_test_db"
    db_path.mkdir(exist_ok=True)
    yield db_path
    # Cleanup happens automatically via temp_dir cleanup
