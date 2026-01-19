"""Export results to various formats."""

import json
from pathlib import Path

import pandas as pd

from contrarian.analysis.scoring import ContrarianScore


class Exporter:
    """Export screener results to files."""

    def to_csv(self, scores: list[ContrarianScore], path: Path) -> None:
        """Export scores to CSV file."""
        df = pd.DataFrame([vars(s) for s in scores])
        df.to_csv(path, index=False)

    def to_json(self, scores: list[ContrarianScore], path: Path) -> None:
        """Export scores to JSON file."""
        data = [vars(s) for s in scores]
        path.write_text(json.dumps(data, indent=2))

    def to_markdown(self, scores: list[ContrarianScore], path: Path) -> None:
        """Export scores to Markdown table."""
        lines = [
            "# Contrarian Screener Results",
            "",
            "| Rank | Ticker | Total | Sentiment | Fundamental | Technical |",
            "|------|--------|-------|-----------|-------------|-----------|",
        ]

        for i, score in enumerate(sorted(scores, key=lambda s: s.total_score, reverse=True), 1):
            lines.append(
                f"| {i} | {score.ticker} | {score.total_score:.1f} | "
                f"{score.sentiment_score:.1f} | {score.fundamental_score:.1f} | "
                f"{score.technical_score:.1f} |"
            )

        path.write_text("\n".join(lines))
