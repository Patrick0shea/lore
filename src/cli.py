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


@app.command()
def extract(
    messages_dir: Path = typer.Option(
        Path("output/raw/slack/processed"),
        "--messages-dir",
        help="Directory containing processed message JSON files from ingest",
    ),
    output_dir: Path = typer.Option(
        Path("output/extracted"),
        "--output-dir",
        help="Directory to write extracted rule JSON files",
    ),
) -> None:
    """Extract business rules from ingested messages and write to output/extracted/."""
    import anthropic
    from src.pipeline.rule_extractor import RuleExtractor
    from src.storage.store import load_messages, save_rules

    if not messages_dir.exists():
        console.print(f"[yellow]No messages directory found at {messages_dir}[/yellow]")
        console.print("Run [bold]noledge ingest[/bold] first.")
        raise typer.Exit(code=1)

    message_files = sorted(messages_dir.glob("*.json"))
    if not message_files:
        console.print(f"[yellow]No message files found in {messages_dir}[/yellow]")
        raise typer.Exit(code=0)

    output_dir.mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic()
    extractor = RuleExtractor(client=client)
    total_rules = 0

    for msg_file in message_files:
        messages = load_messages(msg_file)
        rules = extractor.extract_all(messages)
        out_path = output_dir / msg_file.name
        save_rules(rules, out_path)
        total_rules += len(rules)
        console.print(f"[green]{msg_file.name}[/green]: extracted {len(rules)} rules -> {out_path}")

    console.print(f"\n[bold]Done.[/bold] {total_rules} rule(s) written to {output_dir}/")


@app.command()
def conflicts(
    rules_dir: Path = typer.Option(
        Path("output/extracted"),
        "--rules-dir",
        help="Directory containing extracted rule JSON files",
    ),
    role_config: Path = typer.Option(
        None,
        "--role-config",
        help="Path to role override JSON file (maps user IDs to explicit weights)",
    ),
) -> None:
    """Detect conflicts in extracted rules, display trust score breakdowns, and flag HUMAN_REQUIRED items."""
    from rich.panel import Panel
    from rich.table import Table

    from src.conflict.resolver import ConflictResolver
    from src.conflict.role_config import load_role_config
    from src.storage.store import load_rules

    # Load optional role overrides (CONFL-04)
    role_overrides: dict[str, float] | None = None
    if role_config is not None:
        if not role_config.exists():
            console.print(f"[red]Error:[/red] Role config file not found: {role_config}")
            raise typer.Exit(code=1)
        cfg = load_role_config(role_config)
        role_overrides = cfg.role_weights

    # Auto-discover all extracted rule files (CLI-02)
    if not rules_dir.exists():
        console.print(f"[yellow]No extracted rules directory found at {rules_dir}[/yellow]")
        console.print("Run [bold]noledge extract[/bold] first to populate output/extracted/.")
        raise typer.Exit(code=0)

    rule_files = sorted(rules_dir.glob("*.json"))
    if not rule_files:
        console.print(f"[yellow]No rule files found in {rules_dir}[/yellow]")
        raise typer.Exit(code=0)

    all_rules = []
    for rf in rule_files:
        all_rules.extend(load_rules(rf))

    if not all_rules:
        console.print("[green]No rules extracted -- nothing to conflict-check.[/green]")
        raise typer.Exit(code=0)

    resolver = ConflictResolver(role_overrides=role_overrides)
    groups = resolver.resolve(all_rules)

    if not groups:
        console.print("[green]No conflicts detected.[/green]")
        raise typer.Exit(code=0)

    has_human_required = False

    for group in groups:
        status_style = "red" if group.resolution_status == "HUMAN_REQUIRED" else "green"
        title = (
            f"Conflict: [bold]{group.topic_keyword}[/bold]  "
            f"[{status_style}]{group.resolution_status}[/{status_style}]"
        )

        table = Table(show_header=True, show_lines=True, expand=False)
        table.add_column("Rule", style="white", max_width=60)
        table.add_column("Author", style="cyan")
        table.add_column("Recency", justify="right", style="yellow")
        table.add_column("Role", justify="right", style="yellow")
        table.add_column("Corroboration", justify="right", style="yellow")
        table.add_column("Score", justify="right", style="bold magenta")

        for candidate in group.candidates:
            rule = candidate.rule
            trust = candidate.trust
            table.add_row(
                rule.content,
                f"{rule.author_id} ({rule.author_role or 'unknown'})",
                f"{trust.recency_component:.3f}",
                f"{trust.role_component:.3f}",
                f"{trust.corroboration_component:.3f}",
                f"{trust.total_score:.3f}",
            )

        console.print(Panel(table, title=title))

        if group.resolution_status == "HUMAN_REQUIRED":
            has_human_required = True
            console.print(
                f"[red bold]HUMAN_REQUIRED:[/red bold] Conflict on '{group.topic_keyword}' "
                "requires manual resolution before compilation can proceed."
            )

    if has_human_required:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
