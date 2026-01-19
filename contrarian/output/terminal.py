"""Terminal output formatting."""

from rich.console import Console
from rich.table import Table

from contrarian.analysis.scoring import ContrarianScore


class TerminalOutput:
    """Rich terminal output for screener results."""

    def __init__(self) -> None:
        self.console = Console()

    def print_scores(self, scores: list[ContrarianScore]) -> None:
        """Print contrarian scores in a formatted table."""
        table = Table(title="Contrarian Screener Results")

        table.add_column("Rank", style="cyan", justify="right")
        table.add_column("Ticker", style="bold")
        table.add_column("Total", justify="right")
        table.add_column("Sentiment", justify="right")
        table.add_column("Fundamental", justify="right")
        table.add_column("Technical", justify="right")

        for i, score in enumerate(sorted(scores, key=lambda s: s.total_score, reverse=True), 1):
            table.add_row(
                str(i),
                score.ticker,
                f"{score.total_score:.1f}",
                f"{score.sentiment_score:.1f}",
                f"{score.fundamental_score:.1f}",
                f"{score.technical_score:.1f}",
            )

        self.console.print(table)

    def print_message(self, message: str, style: str = "") -> None:
        """Print a styled message."""
        self.console.print(message, style=style)
