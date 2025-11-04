from __future__ import annotations

import asyncio
import logging
from typing import Dict, List

from rich.console import Console
from rich.table import Table

from .config import CriteriaConfig
from .criteria_engine import CriteriaEngine
from .linkedin_client import LinkedInClient, PendingInvitation
from .models import Decision


class ConnectionRequestAgent:
    def __init__(
        self,
        config: CriteriaConfig,
        session_cookie: str,
        headless: bool = True,
        console: Console | None = None,
    ) -> None:
        self.config = config
        self.session_cookie = session_cookie
        self.headless = headless
        self.console = console or Console()
        self.logger = logging.getLogger("linkedin.connection-agent")
        self.engine = CriteriaEngine(config)

    async def run_once(self) -> None:
        async with LinkedInClient(
            session_cookie=self.session_cookie,
            headless=self.headless,
        ) as client:
            invitations = await client.fetch_pending_invitations()

            if not invitations:
                self.console.print("[green]No pending invitations found.[/green]")
                return

            self._render_summary_table(invitations)

            stats: Dict[str, int] = {}
            for invitation in invitations:
                decision = self.engine.evaluate(invitation.request)
                stats[decision.action] = stats.get(decision.action, 0) + 1

                self.logger.info(
                    "Decision %s for %s", decision.describe(), invitation.request.full_name
                )

                await self._apply_decision(client, invitation, decision)

            self.console.print(
                f"[bold]Completed run (dry_run={self.config.dry_run}). Stats: {stats}[/bold]"
            )

    async def _apply_decision(
        self,
        client: LinkedInClient,
        invitation: PendingInvitation,
        decision: Decision,
    ) -> None:
        if self.config.dry_run:
            self.console.print(
                f"[yellow]Dry-run:[/yellow] Would {decision.action} {invitation.request.full_name}"
            )
            return

        action = decision.action
        if action == "accept":
            await client.accept(invitation)
            self.console.print(f"[green]Accepted[/green] {invitation.request.full_name}")
        elif action in {"reject", "ignore"}:
            await client.ignore(invitation)
            self.console.print(f"[red]Ignored[/red] {invitation.request.full_name}")
        elif action == "review":
            self.console.print(
                f"[cyan]Review required[/cyan] for {invitation.request.full_name}"
            )
        elif action == "message":
            self.console.print(
                f"[magenta]Message action pending manual implementation[/magenta] for "
                f"{invitation.request.full_name}"
            )
        else:  # pragma: no cover - defensive path
            raise ValueError(f"Unknown action: {action}")

    def _render_summary_table(self, invitations: List[PendingInvitation]) -> None:
        table = Table(title="Pending LinkedIn Invitations")
        table.add_column("Name", style="bold")
        table.add_column("Headline")
        table.add_column("Location")
        table.add_column("Mutual Connections", justify="right")
        table.add_column("Note", overflow="fold")

        for invitation in invitations:
            request = invitation.request
            table.add_row(
                request.full_name,
                request.headline or "—",
                request.location or "—",
                str(request.mutual_connections or "—"),
                request.note or request.message or "",
            )

        self.console.print(table)


async def run_agent(config: CriteriaConfig, session_cookie: str, headless: bool = True) -> None:
    agent = ConnectionRequestAgent(
        config=config,
        session_cookie=session_cookie,
        headless=headless,
    )
    await agent.run_once()
