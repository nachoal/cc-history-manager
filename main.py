#!/usr/bin/env python3
"""
Claude Daily Summary - Fetches today's Claude conversations and summarizes using Gemini
"""
import json
import os
from datetime import datetime, timedelta, date
from pathlib import Path
from typing import List, Dict, Any, Optional
import click
import google.generativeai as genai
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.table import Table


console = Console()


class ClaudeDailySummary:
    def __init__(self, verbose: bool = False):
        load_dotenv()
        self.verbose = verbose
        self.max_messages_per_session = 50  # Default value
        
        # Try multiple locations for API key
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            # Check home directory .env-keys file
            env_keys_path = Path.home() / ".env-keys"
            if env_keys_path.exists():
                with open(env_keys_path) as f:
                    for line in f:
                        if line.startswith("GEMINI_API_KEY="):
                            api_key = line.split("=", 1)[1].strip()
                            break
        
        if not api_key:
            console.print("[red]❌ GEMINI_API_KEY not found[/red]")
            console.print("Please set it in .env file or environment variables")
            console.print("Get your key at: https://aistudio.google.com/apikey")
            raise ValueError("GEMINI_API_KEY not found")
        
        genai.configure(api_key=api_key)
        
        # Configure generation parameters for better output
        generation_config = genai.GenerationConfig(
            max_output_tokens=8192,  # Maximum for Gemini 2.0 Flash
            temperature=0.7,          # Balanced creativity
            top_p=0.95,               # Nucleus sampling
            top_k=40,                 # Top-k sampling
        )
        
        self.model = genai.GenerativeModel(
            model_name='gemini-2.0-flash',
            generation_config=generation_config
        )
        self.claude_dir = Path.home() / ".claude" / "projects"
    
    def get_conversations(self, target_date: Optional[date] = None) -> List[Dict[str, Any]]:
        """Fetch all conversations from a specific date"""
        if target_date is None:
            target_date = datetime.now().date()
        
        conversations = []
        
        if not self.claude_dir.exists():
            console.print(f"[yellow]⚠️  Claude directory not found: {self.claude_dir}[/yellow]")
            return conversations
        
        errors = []
        total_files = 0
        
        # Count total files first
        for project_dir in self.claude_dir.iterdir():
            if project_dir.is_dir():
                total_files += len(list(project_dir.glob("*.jsonl")))
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            task = progress.add_task(
                f"[cyan]Scanning {total_files} conversation files...[/cyan]", 
                total=total_files
            )
            
            # Iterate through all project directories
            for project_dir in self.claude_dir.iterdir():
                if not project_dir.is_dir():
                    continue
                
                # Check all JSONL files in the project
                for jsonl_file in project_dir.glob("*.jsonl"):
                    project_name = project_dir.name
                    session_messages = []
                    
                    try:
                        with open(jsonl_file, 'r') as f:
                            for line in f:
                                if line.strip():
                                    msg = json.loads(line)
                                    # Check if message is from target date
                                    # Convert to Mexico City timezone (CT)
                                    from zoneinfo import ZoneInfo
                                    msg_datetime = datetime.fromisoformat(
                                        msg['timestamp'].replace('Z', '+00:00')
                                    )
                                    # Convert from UTC to Mexico City time
                                    msg_datetime_ct = msg_datetime.astimezone(ZoneInfo('America/Mexico_City'))
                                    msg_date = msg_datetime_ct.date()
                                    
                                    if msg_date == target_date:
                                        session_messages.append(msg)
                    
                    except Exception as e:
                        if self.verbose:
                            errors.append(f"{jsonl_file.name}: {e}")
                    
                    if session_messages:
                        conversations.append({
                            'project': project_name,
                            'session_id': jsonl_file.stem,
                            'messages': session_messages
                        })
                    
                    progress.update(task, advance=1)
        
        if errors and self.verbose:
            console.print(f"[dim]Skipped {len(errors)} files with errors[/dim]")
        
        return conversations
    
    def format_conversations_for_summary(self, conversations: List[Dict], max_tokens: int = 900000) -> tuple[str, int]:
        """Format conversations into a readable text for Gemini, respecting token limits
        
        Returns: (formatted_text, actual_message_count_included)
        """
        if not conversations:
            return "No conversations found for today.", 0
        
        # Group conversations by project
        from collections import defaultdict
        projects = defaultdict(list)
        for conv in conversations:
            projects[conv['project']].append(conv)
        
        # Start with context header
        context_parts = []
        context_parts.append(f"SUMMARY CONTEXT: Found {len(conversations)} sessions across {len(projects)} projects:")
        for project_name in projects.keys():
            context_parts.append(f"  - {project_name.replace('-', '/')}")
        context_parts.append("\nDETAILED CONVERSATIONS:\n")
        
        context_header = '\n'.join(context_parts)
        
        # Count tokens for the header
        try:
            header_tokens = self.model.count_tokens(context_header).total_tokens
            remaining_tokens = max_tokens - header_tokens - 5000  # Reserve 5k for prompt
        except Exception as e:
            console.print(f"[yellow]Warning: Could not count tokens: {e}[/yellow]")
            remaining_tokens = max_tokens - 10000  # Conservative estimate
        
        formatted = [context_header]
        total_messages_included = 0
        
        # Process each project's conversations
        for project_name, project_convs in projects.items():
            project = project_name.replace('-', '/')
            project_header = f"\n=== Project: {project} ({len(project_convs)} sessions) ==="
            
            # Check if we have tokens for this project
            try:
                project_tokens = self.model.count_tokens(project_header).total_tokens
                if project_tokens > remaining_tokens:
                    formatted.append(f"\n... (Truncated due to token limit)")
                    break
            except:
                project_tokens = len(project_header) // 4  # Rough estimate
            
            formatted.append(project_header)
            remaining_tokens -= project_tokens
            
            for conv in project_convs:
                session_header = f"Session: {conv['session_id'][:8]}..."
                formatted.append(session_header)
                remaining_tokens -= len(session_header) // 4
                
                # Process messages for this session - batch for efficiency
                batch_messages = []
                batch_size = 10
                
                for i, msg in enumerate(conv['messages']):
                    msg_text = self._format_single_message(msg)
                    if not msg_text:
                        continue
                    
                    batch_messages.append(msg_text)
                    
                    # Process batch when full or at end
                    if len(batch_messages) >= batch_size or i == len(conv['messages']) - 1:
                        batch_text = '\n'.join(batch_messages)
                        
                        # Estimate tokens (faster than API call for each message)
                        batch_tokens = len(batch_text) // 4  # Conservative estimate
                        
                        if batch_tokens > remaining_tokens:
                            formatted.append(f"... (truncated at message {total_messages_included} of {sum(len(c['messages']) for c in conversations)})")
                            return '\n'.join(formatted), total_messages_included
                        
                        formatted.extend(batch_messages)
                        remaining_tokens -= batch_tokens
                        total_messages_included += len(batch_messages)
                        batch_messages = []
                        
                        if self.verbose and total_messages_included % 100 == 0:
                            console.print(f"[dim]Processed {total_messages_included} messages[/dim]")
        
        return '\n'.join(formatted), total_messages_included
    
    def _format_single_message(self, msg: Dict) -> str:
        """Format a single message for the summary"""
        from zoneinfo import ZoneInfo
        # Convert timestamp to Mexico City time
        msg_datetime = datetime.fromisoformat(
            msg['timestamp'].replace('Z', '+00:00')
        )
        msg_datetime_ct = msg_datetime.astimezone(ZoneInfo('America/Mexico_City'))
        timestamp = msg_datetime_ct.strftime('%H:%M')
        
        if msg['type'] == 'user':
            content = msg['message'].get('content', '')
            if isinstance(content, list):
                text_parts = [
                    part.get('text', '') 
                    for part in content 
                    if part.get('type') == 'text'
                ]
                content = ' '.join(text_parts)
            return f"[{timestamp}] User: {content[:200]}..."
        
        elif msg['type'] == 'assistant':
            formatted_parts = []
            content = msg['message'].get('content', '')
            if isinstance(content, list):
                for part in content[:3]:  # Limit parts shown
                    if part.get('type') == 'text':
                        text = part.get('text', '')[:200]
                        if text:
                            formatted_parts.append(f"[{timestamp}] Claude: {text}...")
                    elif part.get('type') == 'tool_use':
                        tool_name = part.get('name', 'unknown')
                        formatted_parts.append(f"[{timestamp}] Claude used tool: {tool_name}")
            elif isinstance(content, str) and content:
                formatted_parts.append(f"[{timestamp}] Claude: {content[:200]}...")
            
            return '\n'.join(formatted_parts) if formatted_parts else ""
        
        return ""
    
    def generate_summary(self, conversations: List[Dict]) -> str:
        """Use Gemini to create a summary of the conversations"""
        formatted_text, messages_included = self.format_conversations_for_summary(conversations)
        
        if "No conversations found" in formatted_text:
            return formatted_text
        
        total_messages = sum(len(c['messages']) for c in conversations)
        
        prompt = f"""Please create a comprehensive daily summary of these Claude Code conversations.
        
IMPORTANT CONTEXT:
- Total messages in conversations: {total_messages}
- Messages included in this summary: {messages_included}
- Coverage: {(messages_included/total_messages*100):.1f}% of all messages
- Number of projects: {len(set(c['project'] for c in conversations))}

INSTRUCTIONS:
1. Include ALL projects mentioned in the SUMMARY CONTEXT section
2. For each project, provide:
   - Main tasks completed or attempted
   - Key problems solved
   - Files created or modified
   - Notable learnings or insights
   - Productivity assessment

3. REQUIRED: End with a comprehensive "OVERALL PRODUCTIVITY ANALYSIS" section that includes:
   - Overall productivity score (1-10)
   - Time management patterns
   - Task completion rate
   - Areas of strength
   - Areas for improvement
   - Specific recommendations for tomorrow
   - Patterns in debugging/problem-solving approach
   - Tool usage effectiveness

4. REQUIRED: After the productivity analysis, add a "DAILY CONCLUSION" section with:
   - Key takeaways from today
   - Most impactful achievement
   - Biggest challenge faced
   - Overall mood/energy assessment
   - One motivational insight for tomorrow
   - Final productivity verdict in one sentence

Conversations:
{formatted_text}

Please format the summary in markdown with clear sections for EACH project, followed by the OVERALL PRODUCTIVITY ANALYSIS, and ending with the DAILY CONCLUSION."""
        
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True
            ) as progress:
                progress.add_task("[cyan]Generating summary with Gemini...[/cyan]")
                response = self.model.generate_content(prompt)
            
            # Check if the response was truncated
            if response.candidates and response.candidates[0].finish_reason:
                finish_reason = response.candidates[0].finish_reason.name
                if finish_reason == "MAX_TOKENS":
                    console.print("[yellow]⚠️  Summary was truncated due to token limit[/yellow]")
                elif finish_reason != "STOP":
                    console.print(f"[yellow]⚠️  Generation ended with reason: {finish_reason}[/yellow]")
            
            # Count output tokens if available
            if hasattr(response, 'usage_metadata'):
                output_tokens = response.usage_metadata.candidates_token_count
                if self.verbose:
                    console.print(f"[dim]Generated {output_tokens} output tokens[/dim]")
            
            return response.text
        except Exception as e:
            console.print(f"[red]Error details: {str(e)}[/red]")
            return f"[red]Error generating summary:[/red] {e}"
    
    def run(self, target_date: Optional[date] = None, output_format: str = "markdown"):
        """Main execution"""
        if target_date:
            date_str = target_date.strftime("%Y-%m-%d")
            console.print(Panel(f"[bold cyan]Claude History Summary for {date_str}[/bold cyan]"))
        else:
            console.print(Panel("[bold cyan]Claude History Summary for Today[/bold cyan]"))
        
        conversations = self.get_conversations(target_date)
        
        if not conversations:
            console.print("[yellow]No conversations found for the specified date.[/yellow]")
            return
        
        # Show statistics
        total_messages = sum(len(c['messages']) for c in conversations)
        
        # Count tokens to be processed (with progress indicator)
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            progress.add_task("[cyan]Analyzing conversation size...[/cyan]")
            sample_text, sample_messages = self.format_conversations_for_summary(conversations)
        
        # Estimate tokens based on text length (faster than API call)
        input_tokens = len(sample_text) // 4
        token_info = f"~{input_tokens:,} tokens"
        
        # Create stats table
        table = Table(show_header=False, box=None)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        table.add_row("Sessions found", str(len(conversations)))
        table.add_row("Total messages", str(total_messages))
        table.add_row("Messages to process", str(sample_messages))
        table.add_row("Coverage", f"{(sample_messages/total_messages*100):.1f}%")
        table.add_row("Projects", str(len(set(c['project'] for c in conversations))))
        table.add_row("Input size", token_info)
        
        console.print(table)
        console.print()
        
        # Generate summary
        summary = self.generate_summary(conversations)
        
        # Display summary
        if output_format == "raw":
            console.print(summary)
        else:
            console.print(Panel(Markdown(summary), title="[bold]Daily Summary[/bold]", border_style="green"))


@click.command()
@click.option('--date', '-d', type=click.DateTime(formats=['%Y-%m-%d']), 
              help='Date to summarize (YYYY-MM-DD). Defaults to today.')
@click.option('--verbose', '-v', is_flag=True, help='Show verbose output including errors')
@click.option('--output', '-o', type=click.Choice(['markdown', 'raw']), default='markdown',
              help='Output format (markdown with formatting or raw text)')
@click.option('--max-messages', '-m', type=int, default=50,
              help='Maximum messages per session to include (default: 50)')
def main(date, verbose, output, max_messages):
    """Summarize Claude Code conversations using Google Gemini."""
    try:
        target_date = date.date() if date else None
        summarizer = ClaudeDailySummary(verbose=verbose)
        
        # Update the max messages in format function
        summarizer.max_messages_per_session = max_messages
        
        summarizer.run(target_date=target_date, output_format=output)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise click.Abort()


if __name__ == "__main__":
    main()
