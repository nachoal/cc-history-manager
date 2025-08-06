# Claude Code Session Storage & Conversation Summarization Research

## Executive Summary
Claude Code stores complete conversation history in JSONL (JSON Lines) format files, making it feasible to create a script that fetches and summarizes daily conversations using the Gemini API. The conversation data is fully accessible and well-structured.

## 1. Claude Code Session Storage

### Storage Locations
- **Primary Location**: `~/.claude/projects/[project-name]/[session-id].jsonl`
- **Project Format**: Directory names are sanitized paths (e.g., `-home-ia` for `/home/ia`)
- **Session Files**: Each conversation has a unique UUID as filename

### Current Status on This Server
- **Total Conversations**: 27 JSONL files across different projects
- **Date Range**: August 3-6, 2025
- **Projects Tracked**:
  - `-home-ia` (main workspace)
  - `-home-ia-backups`
  - `-home-ia-live-projects-ntfy`
  - `-home-ia-repos-gwt`
  - `-home-ia-repos-virtual-photo`
  - `-home-ia-repos-waifusai`

### Data Structure (JSONL Format)
Each line in the JSONL file represents a message with the following structure:
```json
{
  "parentUuid": "previous-message-uuid",
  "isSidechain": false,
  "userType": "external",
  "cwd": "/home/ia",
  "sessionId": "01437ec7-a1d4-4d47-8b27-7417911be097",
  "version": "1.0.67",
  "gitBranch": "",
  "type": "user|assistant",
  "message": {
    "role": "user|assistant",
    "content": "message text or tool calls"
  },
  "uuid": "unique-message-id",
  "timestamp": "2025-08-04T03:12:37.943Z"
}
```

### Data Retention
- **Default**: 30 days (configurable via `cleanupPeriodDays` in settings)
- **Configuration File**: `~/.claude/settings.json`

### Additional Claude Files
- `~/.claude/todos/` - Todo list JSON files for each session
- `~/.claude/shell-snapshots/` - Shell state snapshots (200KB each)
- `~/.claude/settings.json` - User settings
- `~/.claude/.credentials.json` - API credentials

## 2. Full Chat History Access

### Yes, We Have Complete Access
- ✅ Full conversation history stored locally
- ✅ Both user messages and Claude responses
- ✅ Tool calls and their results
- ✅ Timestamps for each interaction
- ✅ Session metadata (working directory, git branch, version)

### What's Included
1. **User Messages**: Complete text of user queries
2. **Assistant Responses**: Full Claude responses including:
   - Text content
   - Tool usage (file edits, bash commands, etc.)
   - Token usage statistics
3. **Metadata**: Timestamps, session IDs, working directories

## 3. Gemini API Summarization Feasibility

### Highly Feasible - Here's Why

#### Gemini API Capabilities
- **Text Summarization**: Built-in support for summarizing long texts
- **JSON Processing**: Can handle structured data like our JSONL files
- **Batch Processing**: Can summarize multiple conversations
- **Cost-Effective**: Free tier available, paid tier for higher volume
- **Python SDK**: Well-documented `google-genai` package

#### Implementation Approach
```python
# Pseudo-code for daily summarization script
import json
from datetime import datetime, timedelta
from pathlib import Path
from google import genai

def get_daily_conversations(date):
    """Extract conversations from a specific date"""
    conversations = []
    for jsonl_file in Path("~/.claude/projects").rglob("*.jsonl"):
        with open(jsonl_file) as f:
            for line in f:
                msg = json.loads(line)
                if date in msg['timestamp']:
                    conversations.append(msg)
    return conversations

def summarize_with_gemini(conversations):
    """Use Gemini to create daily summary"""
    client = genai.Client()
    
    # Format conversations for summarization
    formatted_text = format_conversations(conversations)
    
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"Summarize these developer conversations from today: {formatted_text}"
    )
    
    return response.text
```

## 4. Proposed Daily Summary Script Features

### Core Functionality
1. **Daily Collection**: Gather all conversations from past 24 hours
2. **Project Grouping**: Organize by project/directory
3. **Smart Summarization**: 
   - Key topics discussed
   - Problems solved
   - Code changes made
   - Commands executed
4. **Output Formats**:
   - Markdown daily report
   - Email summary
   - Push notification (via ntfy service)

### Advanced Features
- **Trend Analysis**: Track recurring topics/issues
- **Progress Tracking**: Monitor project advancement
- **Time Analytics**: Hours spent per project
- **Error Pattern Detection**: Identify common issues

## 5. Implementation Considerations

### Advantages
- ✅ All data stored locally (no API calls to Claude needed)
- ✅ JSONL format is easy to parse
- ✅ Gemini API has generous free tier
- ✅ Can run as cron job for automation
- ✅ Privacy maintained (summaries stay local)

### Challenges to Address
1. **Token Limits**: Long conversations may need chunking
2. **Cost Management**: Monitor Gemini API usage
3. **Data Cleaning**: Filter out tool outputs for cleaner summaries
4. **Session Linking**: Connect resumed sessions

### Security Considerations
- Store Gemini API key securely (already in `~/.env-keys`)
- Ensure summaries don't expose sensitive information
- Consider encryption for stored summaries

## 6. Recommended Next Steps

1. **Create Proof of Concept**:
   ```bash
   ~/scripts/claude-daily-summary.py
   ```

2. **Required Dependencies**:
   ```bash
   pip install google-genai
   ```

3. **Cron Job Setup** (for daily 11 PM summary):
   ```bash
   0 23 * * * /usr/bin/python3 ~/scripts/claude-daily-summary.py
   ```

4. **Integration Options**:
   - Send to Pushover (API key available)
   - Post to ntfy service (already running)
   - Save to `~/backups/claude-summaries/`

## Conclusion

Creating a daily conversation summarizer is **completely feasible** with the current setup. Claude Code stores comprehensive conversation data in accessible JSONL format, and the Gemini API provides robust summarization capabilities. The implementation would be straightforward and could provide valuable insights into daily development activities.

### Key Takeaway
You have full access to all conversation history between Claude and users on this system, stored in well-structured JSONL files at `~/.claude/projects/`. Combined with Gemini's summarization API, creating an automated daily summary system is not only possible but relatively simple to implement.