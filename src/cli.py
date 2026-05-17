from __future__ import annotations
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console

load_dotenv()

app = typer.Typer(
    name="noledge",
    help="Noledge: surface contradictions in your team's Slack history.",
    add_completion=False,
)
console = Console()


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context) -> None:
    """Noledge CLI — run a subcommand. Use --help for available commands."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


@app.command()
def ingest(
    source: Path = typer.Option(
        ..., "--source", help="Path to Slack export channel JSON file"
    ),
    output: Path = typer.Option(
        Path("output/raw/slack/processed"),
        "--output",
        help="Directory to write normalized RawMessage JSON files",
    ),
    users_file: Path = typer.Option(
        None,
        "--users",
        help="Path to users.json (defaults to source.parent.parent/users.json)",
    ),
) -> None:
    """Parse a Slack export channel JSON file and write normalized RawMessage records."""
    from src.pipeline.slack_ingestor import SlackIngestor, load_users
    from src.storage.store import save_messages

    if not source.exists():
        console.print(f"[red]Error:[/red] Source file not found: {source}")
        raise typer.Exit(code=1)

    users_path = users_file or source.parent.parent / "users.json"
    users = load_users(users_path)
    ingestor = SlackIngestor(users=users)
    messages = ingestor.ingest(source)

    output.mkdir(parents=True, exist_ok=True)
    out_file = output / f"{source.stem}.json"
    save_messages(messages, out_file)

    console.print(
        f"[green]Ingested[/green] {len(messages)} messages "
        f"[dim]→ {out_file}[/dim]"
    )


if __name__ == "__main__":
    app()
