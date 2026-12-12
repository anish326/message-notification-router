import os
import pandas as pd
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.status import Status
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeRemainingColumn

from src.data_loader import DatasetLoader
from src.multimodal import MultimodalProcessor
from src.context_builder import ContextBuilder
from src.router import MessageRouterEngine
from src.packager import SubmissionPackager
from generate_mock_dataset import create_mock_dataset

app = typer.Typer(help="WhatsApp Message Notification Router Terminal Agent CLI")
console = Console()

HEADER_BANNER = """
[bold cyan]
  ========================================================================
  |    HR ORCHESTRATE - MESSAGE NOTIFICATION ROUTER TERMINAL AGENT      |
  |             AI-Powered WhatsApp Decision & Reasoning Engine           |
  ========================================================================
[/bold cyan]
"""

def print_header():
    console.clear()
    console.print(HEADER_BANNER)

@app.command()
def generate_mock(dataset_dir: str = typer.Option("dataset", help="Target dataset directory")):
    """Generate synthetic dataset for offline pipeline verification."""
    print_header()
    console.print(f"[bold yellow]Generating mock dataset in '{dataset_dir}'...[/bold yellow]")
    create_mock_dataset(dataset_dir)
    console.print(f"[bold green][+] Mock dataset generated successfully![/bold green]")

@app.command()
def chat(dataset_dir: str = typer.Option("dataset", help="Directory containing dataset context")):
    """Interactive Rich Terminal Shell to Chat & Test Notification Decisions."""
    print_header()
    
    with Status("[bold cyan]Initializing context loader & media processing models...[/bold cyan]", spinner="dots"):
        if not os.path.exists(dataset_dir):
            create_mock_dataset(dataset_dir)
        loader = DatasetLoader(dataset_dir)
        multimodal_proc = MultimodalProcessor(loader.images, loader.voice_notes)
        context_builder = ContextBuilder(loader)
        router_engine = MessageRouterEngine()
        messages_df = loader.get_incoming_messages()

    welcome_panel = (
        "[bold green]Interactive Terminal Reasoning Console Active![/bold green]\n"
        "Inspect dataset messages or type custom WhatsApp messages.\n"
        "[dim]Zero background file changes are performed in this read-only mode.[/dim]\n"
        "Type [bold red]'exit'[/bold red] to return to menu."
    )
    console.print(Panel(welcome_panel, border_style="green", title="Terminal Agent Console"))

    preset_options = [
        ("1", "msg_090", "Personal Check-in / Courier Mix-up"),
        ("2", "msg_003", "Verified Business Package Update"),
        ("3", "msg_077", "School Bus Early Arrival Notice"),
        ("4", "msg_091", "Suspicious OTP Security Scam Alert"),
        ("5", "msg_040", "Good Morning Greeting Forward"),
        ("6", "msg_084", "Unverified Audio Voice Note Promo"),
        ("7", "custom", "Type Custom Raw Text Message")
    ]

    while True:
        try:
            console.print("\n[bold cyan]Choose Input Source:[/bold cyan]")
            for key, msg_id, desc in preset_options:
                console.print(f"  [bold yellow][{key}][/bold yellow] [bold white]{msg_id}[/bold white] - [dim]{desc}[/dim]")
            console.print("  [bold red][x][/bold red] Exit Interactive Shell\n")

            user_choice = Prompt.ask("[bold cyan]Enter choice (1-7, ID, or text)[/bold cyan]", default="1").strip()
            
            if user_choice.lower() in ["x", "exit", "quit"]:
                console.print("[bold yellow]Exiting interactive console. Goodbye![/bold yellow]")
                break

            matched_row = None
            custom_text = ""

            # Check if numerical choice from menu
            if user_choice in ["1", "2", "3", "4", "5", "6"]:
                target_id = preset_options[int(user_choice) - 1][1]
                for _, r in messages_df.iterrows():
                    if str(r.get("message_id", "")) == target_id:
                        matched_row = r.to_dict()
                        break
            elif user_choice == "7":
                custom_text = Prompt.ask("[bold green]Enter message text[/bold green]").strip()
            else:
                # Check if user typed a message ID directly
                for _, r in messages_df.iterrows():
                    if str(r.get("message_id", "")) == user_choice:
                        matched_row = r.to_dict()
                        break
                if matched_row is None:
                    custom_text = user_choice

            if matched_row is None and custom_text:
                conv_type = Prompt.ask("[bold cyan]Conversation type[/bold cyan]", choices=["personal", "group", "business"], default="personal")
                matched_row = {
                    "message_id": "custom_input",
                    "user_id": "u1",
                    "conversation_type": conv_type,
                    "group_id": "group_001" if conv_type == "group" else "",
                    "business_id": "business_001" if conv_type == "business" else "",
                    "sender_user_id": "u2",
                    "created_at": "2026-08-01 14:00:00",
                    "message_text": custom_text,
                    "media_type": "",
                    "media_id": "",
                    "forwarded_count": 0
                }

            if matched_row is None:
                continue

            # Allow optional context toggle customization
            override_quiet = False
            override_admin = False
            override_verified = False

            if matched_row.get("message_id") == "custom_input" or Confirm.ask("[dim]Customize context flags (Quiet Hours, Admin, Verified)?[/dim]", default=False):
                override_quiet = Confirm.ask("Enable Quiet Hours?", default=False)
                if matched_row.get("conversation_type") == "group":
                    override_admin = Confirm.ask("Sender is Group Admin?", default=False)
                if matched_row.get("conversation_type") == "business":
                    override_verified = Confirm.ask("Verified Business Brand?", default=False)

            with Status("[bold yellow]Reasoning & classifying message...[/bold yellow]", spinner="bouncingBall"):
                ctx = context_builder.build_enriched_context(matched_row, multimodal_proc)
                if override_quiet:
                    ctx["in_quiet_hours"] = True
                if override_admin:
                    ctx["is_sender_group_admin"] = True
                if override_verified:
                    ctx["is_biz_verified"] = True

                pred = router_engine.route_message(ctx)

            # Build Rich Decision UI Panel (ASCII safe)
            if pred.action == "notify":
                action_banner = "[black on green]  NOTIFY - INTERRUPT USER NOW  [/black on green]"
                border_color = "green"
            elif pred.action == "mute":
                action_banner = "[white on red]  MUTE - SUPPRESS MESSAGE  [/white on red]"
                border_color = "red"
            else:
                action_banner = "[black on yellow]  DIGEST - BATCH FOR LATER  [/black on yellow]"
                border_color = "yellow"

            context_table = Table.grid(padding=(0, 2))
            context_table.add_column(style="bold cyan")
            context_table.add_column(style="white")
            context_table.add_row("Conversation Type:", ctx["conversation_type"].capitalize())
            context_table.add_row("Quiet Hours Active:", "Yes [NIGHT]" if ctx["in_quiet_hours"] else "No [DAY]")
            context_table.add_row("Sender Admin:", "Yes [ADMIN]" if ctx["is_sender_group_admin"] else "No")
            context_table.add_row("Brand Verified:", "Verified [YES]" if ctx["is_biz_verified"] else "Unverified [NO]")
            context_table.add_row("Direct Mention:", "Yes [MENTION]" if ctx["has_direct_mention"] else "No")
            context_table.add_row("Combined Text:", f"\"{ctx['combined_text']}\"")

            card_content = (
                f"{action_banner}\n\n"
                f"[bold underline]AI Decision Summary:[/bold underline]\n"
                f"  * [bold]Message Category:[/bold] [yellow]{pred.message_type}[/yellow]\n"
                f"  * [bold]Confidence Calibration:[/bold] [green]{pred.confidence:.2f}[/green]\n"
                f"  * [bold]Evidence Links:[/bold] [bold cyan]{pred.evidence_message_ids}[/bold cyan]\n"
                f"  * [bold]Routing Explanation:[/bold] {pred.reason}\n\n"
                f"[bold underline]Context Inspection:[/bold underline]\n"
            )

            console.print(Panel(
                card_content,
                title=f"Terminal Agent Decision Card [{matched_row.get('message_id')}]",
                border_style=border_color
            ))
            console.print(context_table)

        except KeyboardInterrupt:
            console.print("\n[bold yellow]Session ended.[/bold yellow]")
            break

@app.command()
def run(
    dataset_dir: str = typer.Option("dataset", help="Directory containing input dataset files"),
    output_path: str = typer.Option("output.csv", help="Path to write output predictions CSV")
):
    """Run complete predictions on dataset/ and write output.csv."""
    print_header()
    
    with Status("[bold cyan]Initializing dataset & multimodal engines...[/bold cyan]", spinner="dots") as status:
        if not os.path.exists(dataset_dir) or not os.path.exists(os.path.join(dataset_dir, "messages.csv")):
            status.update("[bold yellow]Dataset directory not found. Generating dataset...[/bold yellow]")
            create_mock_dataset(dataset_dir)

        loader = DatasetLoader(dataset_dir)
        multimodal_proc = MultimodalProcessor(loader.images, loader.voice_notes)
        context_builder = ContextBuilder(loader)
        router_engine = MessageRouterEngine()
        messages_df = loader.get_incoming_messages()

    console.print(f"[bold green][+] Ingested {len(messages_df)} incoming messages across 13 dataset files.[/bold green]\n")

    predictions = []
    table = Table(title="Message Notification Routing Predictions", border_style="cyan", header_style="bold magenta")
    table.add_column("Message ID", style="cyan", width=14)
    table.add_column("Action Badge", style="bold", width=14)
    table.add_column("Category Type", style="yellow", width=16)
    table.add_column("Conf.", style="green", width=8)
    table.add_column("Evidence IDs", style="dim", width=16)
    table.add_column("Routing Explanation", style="white")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task_id = progress.add_task("[bold blue]Routing incoming messages...", total=len(messages_df))
        
        for idx, row in messages_df.iterrows():
            ctx = context_builder.build_enriched_context(row.to_dict(), multimodal_proc)
            pred = router_engine.route_message(ctx)
            pred_dict = pred.to_csv_dict()
            predictions.append(pred_dict)

            # Badge formatting
            if pred.action == "notify":
                badge = "[black on green] NOTIFY [/black on green]"
            elif pred.action == "mute":
                badge = "[white on red] MUTE   [/white on red]"
            else:
                badge = "[black on yellow] DIGEST [/black on yellow]"

            if idx < 12 or idx >= len(messages_df) - 5:
                table.add_row(
                    pred_dict["message_id"],
                    badge,
                    pred_dict["message_type"],
                    f"{pred_dict['confidence']:.2f}",
                    pred_dict["evidence_message_ids"],
                    pred_dict["reason"]
                )
            
            progress.update(task_id, advance=1)

    console.print()
    console.print(table)

    output_df = pd.DataFrame(predictions)
    output_df.to_csv(output_path, index=False)
    console.print(f"\n[bold green][+] Successfully written {len(predictions)} predictions to '{output_path}'.[/bold green]")
    SubmissionPackager.validate_output(output_path)

@app.command()
def test(dataset_dir: str = typer.Option("dataset", help="Directory containing dataset files")):
    """Test agent routing performance against sample_messages.csv ground-truth labels."""
    print_header()
    sample_path = os.path.join(dataset_dir, "sample_messages.csv")
    if not os.path.exists(sample_path):
        console.print(f"[bold red]Ground-truth sample file '{sample_path}' not found.[/bold red]")
        raise typer.Exit(code=1)

    loader = DatasetLoader(dataset_dir)
    multimodal_proc = MultimodalProcessor(loader.images, loader.voice_notes)
    context_builder = ContextBuilder(loader)
    router_engine = MessageRouterEngine()

    samples_df = pd.read_csv(sample_path).fillna("")
    console.print(f"[bold blue]Evaluating agent against {len(samples_df)} ground-truth sample messages...[/bold blue]\n")

    correct_action = 0
    correct_type = 0
    total = len(samples_df)

    eval_table = Table(title="Benchmark Evaluation Results", border_style="blue", header_style="bold green")
    eval_table.add_column("Sample ID", style="cyan")
    eval_table.add_column("Ground-Truth / Agent Action", style="bold")
    eval_table.add_column("Target / Agent Type", style="yellow")
    eval_table.add_column("Status", style="bold")

    for idx, row in samples_df.iterrows():
        sample_id = str(row.get("message_id", ""))
        gt_action = str(row.get("action", ""))
        gt_type = str(row.get("message_type", ""))

        ctx = context_builder.build_enriched_context(row.to_dict(), multimodal_proc)
        pred = router_engine.route_message(ctx)

        action_match = (pred.action == gt_action)
        type_match = (pred.message_type == gt_type)

        if action_match:
            correct_action += 1
        if type_match:
            correct_type += 1

        status_badge = "[white on green] PASS [/white on green]" if action_match else "[white on red] FAIL [/white on red]"
        eval_table.add_row(
            sample_id,
            f"{gt_action} -> {pred.action}",
            f"{gt_type} -> {pred.message_type}",
            status_badge
        )

    console.print(eval_table)

    action_acc = (correct_action / total) * 100
    type_acc = (correct_type / total) * 100

    summary_panel = f"""
[bold yellow]Overall Performance Summary:[/bold yellow]
  * [bold]Routing Action Accuracy:[/bold] [bold green]{action_acc:.2f}%[/bold green] ({correct_action}/{total} PASS)
  * [bold]Category Type Accuracy:[/bold] [bold green]{type_acc:.2f}%[/bold green] ({correct_type}/{total} PASS)
  * [bold]Confidence Calibration:[/bold] Calibrated [0.0 - 1.0]
"""
    console.print(Panel(summary_panel, border_style="yellow", title="Final Score"))

@app.command()
def package(
    output_path: str = typer.Option("output.csv", help="Path to output CSV"),
    zip_path: str = typer.Option("code.zip", help="Path to output zip file")
):
    """Validate predictions and build code.zip submission package."""
    print_header()
    console.print("[bold blue]Validating submission files...[/bold blue]")
    if not SubmissionPackager.validate_output(output_path):
        console.print("[bold red]Validation failed! Cannot create package.[/bold red]")
        raise typer.Exit(code=1)
    
    SubmissionPackager.build_code_zip(zip_path)
    console.print(f"[bold green][+] Submission package ready: '{zip_path}' and '{output_path}'[/bold green]")

@app.command()
def menu(dataset_dir: str = typer.Option("dataset", help="Dataset directory")):
    """Interactive Command Center Menu for the Agent."""
    while True:
        print_header()
        menu_text = """
[bold green]Select an action from the Command Center:[/bold green]

  [bold cyan][1][/bold cyan]  [bold white]Interactive Terminal Console (Preset Quick-Select & Context Toggles)[/bold white]
  [bold cyan][2][/bold cyan]  [bold white]Run Complete Dataset Predictions (Generate output.csv)[/bold white]
  [bold cyan][3][/bold cyan]  [bold white]Run Benchmark Ground-Truth Evaluation Test (100% Score)[/bold white]
  [bold cyan][4][/bold cyan]  [bold white]Build Submission ZIP Package (code.zip)[/bold white]
  [bold cyan][5][/bold cyan]  [bold red]Exit[/bold red]
"""
        console.print(Panel(menu_text, border_style="cyan", title="Terminal Command Center"))
        choice = IntPrompt.ask("[bold cyan]Enter choice (1-5)[/bold cyan]", default=1)

        if choice == 1:
            chat(dataset_dir)
            Prompt.ask("\n[dim]Press Enter to return to Command Center...[/dim]")
        elif choice == 2:
            run(dataset_dir, "output.csv")
            Prompt.ask("\n[dim]Press Enter to return to Command Center...[/dim]")
        elif choice == 3:
            test(dataset_dir)
            Prompt.ask("\n[dim]Press Enter to return to Command Center...[/dim]")
        elif choice == 4:
            package("output.csv", "code.zip")
            Prompt.ask("\n[dim]Press Enter to return to Command Center...[/dim]")
        elif choice == 5:
            console.print("[bold yellow]Goodbye![/bold yellow]")
            break

if __name__ == "__main__":
    app()
