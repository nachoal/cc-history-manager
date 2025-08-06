# Claude History Manager

A CLI tool that fetches and summarizes daily Claude Code conversations using Google's Gemini API.

## Features

- 📊 Processes 90%+ of daily conversations within token limits
- 🤖 Generates comprehensive summaries using Gemini 2.0 Flash
- 📈 Provides productivity analysis and recommendations
- 🎨 Rich terminal output with progress indicators
- 📅 Support for historical date queries
- 💾 Smart token management for maximum coverage

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/cc-history-manager.git
cd cc-history-manager

# Install dependencies with uv
uv sync
```

## Configuration

1. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
2. Add your key to `.env` file:
```bash
echo "GEMINI_API_KEY=your_key_here" > .env
```

## Usage

```bash
# Summarize today's conversations
uv run python main.py

# Summarize yesterday's conversations
uv run python main.py --date 2025-08-04

# Show verbose output with token counts
uv run python main.py --verbose

# Output raw markdown without formatting
uv run python main.py --output raw

# Combine options
uv run python main.py -d 2025-08-04 -v
```

## Output Includes

### Per-Project Analysis
- Main tasks completed or attempted
- Key problems solved
- Files created or modified
- Notable learnings or insights
- Productivity assessment

### Overall Productivity Analysis
- Overall productivity score (1-10)
- Time management patterns
- Task completion rate
- Areas of strength and improvement
- Specific recommendations for tomorrow
- Debugging patterns analysis

### Daily Conclusion
- Key takeaways
- Most impactful achievement
- Biggest challenge faced
- Motivational insight for tomorrow

## How It Works

1. **Scans** `~/.claude/projects/` for JSONL conversation files
2. **Filters** messages by date
3. **Optimizes** token usage to include maximum messages (up to 900k tokens)
4. **Generates** summary using Gemini 2.0 Flash (8k output tokens)
5. **Displays** formatted output with rich terminal styling

## Requirements

- Python 3.11+
- uv package manager
- Claude Code installed (for conversation history)
- Gemini API key

## License

MIT