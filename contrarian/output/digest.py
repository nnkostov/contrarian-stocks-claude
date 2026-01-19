"""Daily digest generation."""

from datetime import datetime

from contrarian.analysis.scoring import ContrarianScore


class DigestGenerator:
    """Generate daily investment digests."""

    def generate(self, scores: list[ContrarianScore], top_n: int = 10) -> str:
        """Generate a text digest of top contrarian picks."""
        sorted_scores = sorted(scores, key=lambda s: s.total_score, reverse=True)[:top_n]

        lines = [
            f"Contrarian Digest - {datetime.now().strftime('%Y-%m-%d')}",
            "=" * 50,
            "",
            f"Top {len(sorted_scores)} Contrarian Opportunities:",
            "",
        ]

        for i, score in enumerate(sorted_scores, 1):
            lines.append(f"{i}. {score.ticker} (Score: {score.total_score:.1f})")
            lines.append(f"   Sentiment: {score.sentiment_score:.1f} | "
                        f"Fundamental: {score.fundamental_score:.1f} | "
                        f"Technical: {score.technical_score:.1f}")
            lines.append("")

        return "\n".join(lines)
