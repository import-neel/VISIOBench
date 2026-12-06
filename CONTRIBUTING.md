# Contributing to VISIOBench

Welcome to **VISIOBench**. Contributions that improve synthetic chart generation, expand benchmark coverage, strengthen evaluation reliability, or refine the research interface are welcome.

## Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- Git

### Local Setup
1. Fork the repository on GitHub.
2. Clone your fork locally:
   ```bash
   git clone https://github.com/YOUR_USERNAME/VISIOBench.git
   cd VISIOBench
   ```
3. Create a virtual environment and install development dependencies:
   ```bash
   python -m venv .venv
   ```
   ```powershell
   # Windows PowerShell
   .\.venv\Scripts\Activate.ps1
   pip install -e ".[dev]"
   ```
   ```bash
   # macOS / Linux
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```
4. Build the React frontend:
   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```
5. Copy `.env.example` to `.env` if testing live provider runs (never commit `.env` or API keys).

## Running Tests & Verification

Before opening a pull request, ensure all automated checks pass:

```bash
# Run the full backend and API test suite
pytest -v

# Run core static syntax and undefined-symbol checks
ruff check --isolated --select E9,F63,F7,F82 backend tests

# Verify the TypeScript and Vite production build
cd frontend
npm run build
cd ..
```

## Pull Request Process

1. Create a feature branch from `main` (`git checkout -b feat/your-feature`).
2. Keep changes focused, preserve deterministic ground-truth behavior, and add unit or integration tests for new logic.
3. Verify that `pytest -v`, linter checks, and `frontend` builds pass cleanly.
4. Commit with clear, descriptive messages.
5. Push your branch to your fork and open a Pull Request against the `main` branch of `import-neel/VISIOBench`.
