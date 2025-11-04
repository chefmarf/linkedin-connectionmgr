from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from playwright.async_api import Browser, BrowserContext, Locator, Page, async_playwright

from .models import ConnectionRequest


INVITATION_MANAGER_URL = "https://www.linkedin.com/mynetwork/invitation-manager/"


@dataclass(slots=True)
class PendingInvitation:
    request: ConnectionRequest
    card: Locator
    accept_button: Locator
    ignore_button: Locator


class LinkedInClient:
    """Minimal LinkedIn wrapper using Playwright.

    The client expects an authenticated session cookie (``li_at``) provided via
    configuration. The implementation intentionally avoids storing credentials on
    disk.
    """

    def __init__(
        self,
        session_cookie: str,
        headless: bool = True,
        slow_mo: Optional[int] = None,
        navigation_timeout_ms: int = 45_000,
    ) -> None:
        if not session_cookie:
            raise ValueError("LinkedIn session cookie (li_at) is required")

        self.session_cookie = session_cookie
        self.headless = headless
        self.slow_mo = slow_mo
        self.navigation_timeout_ms = navigation_timeout_ms

        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    async def __aenter__(self) -> "LinkedInClient":
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless, slow_mo=self.slow_mo
        )
        self._context = await self._browser.new_context()
        await self._context.add_cookies(
            [
                {
                    "name": "li_at",
                    "value": self.session_cookie,
                    "domain": ".linkedin.com",
                    "path": "/",
                    "httpOnly": True,
                    "secure": True,
                }
            ]
        )
        self.page = await self._context.new_page()
        self.page.set_default_timeout(self.navigation_timeout_ms)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def goto_invitation_manager(self) -> None:
        if not self.page:
            raise RuntimeError("Playwright page not initialized")
        await self.page.goto(INVITATION_MANAGER_URL, wait_until="networkidle")

    async def fetch_pending_invitations(self) -> List[PendingInvitation]:
        if not self.page:
            raise RuntimeError("Playwright page not initialized")

        await self.goto_invitation_manager()
        await self._dismiss_cookie_banner()

        cards = self.page.locator("li.invitation-card")
        count = await cards.count()
        invitations: List[PendingInvitation] = []

        for index in range(count):
            card = cards.nth(index)
            request = await self._parse_card(card)
            if not request:
                continue

            accept_button = card.locator("button[data-control-name*='accept']")
            ignore_button = card.locator("button[data-control-name*='ignore']")
            invitations.append(
                PendingInvitation(
                    request=request,
                    card=card,
                    accept_button=accept_button,
                    ignore_button=ignore_button,
                )
            )

        return invitations

    async def accept(self, invitation: PendingInvitation) -> None:
        await self._click_and_wait(invitation.accept_button)

    async def ignore(self, invitation: PendingInvitation) -> None:
        await self._click_and_wait(invitation.ignore_button)

    async def _dismiss_cookie_banner(self) -> None:
        if not self.page:
            return
        try:
            banner_button = self.page.locator("button.artdeco-global-alert-action").first
            if await banner_button.count() > 0:
                await banner_button.click()
        except Exception:  # pragma: no cover - best effort
            pass

    async def _click_and_wait(self, button: Locator) -> None:
        try:
            await button.click()
            await asyncio.sleep(0.75)
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(f"Failed to click action button: {exc}") from exc

    async def _parse_card(self, card: Locator) -> Optional[ConnectionRequest]:
        try:
            full_name = await card.locator("span.invitation-card__title").inner_text()
        except Exception:
            return None

        profile_url = await card.locator("a.invitation-card__picture-link").get_attribute(
            "href"
        )
        if not profile_url:
            profile_url = await card.locator("a.invitation-card__link").get_attribute(
                "href"
            )
        profile_url = profile_url or ""
        profile_id = self._extract_profile_id(profile_url) or profile_url

        headline = await self._safe_text(card, "span.invitation-card__subtitle")
        location = await self._safe_text(card, "span.invitation-card__subtitle-secondary")
        note = await self._safe_text(card, "span.invitation-card__custom-message")
        message = await self._safe_text(card, "p.invitation-card__message")
        shared_text = await self._safe_text(card, "span.invitation-card__shared-message")
        mutual_connections = self._parse_mutual_connections(shared_text)

        invited_at = await self._parse_invitation_time(card)

        return ConnectionRequest(
            profile_id=profile_id,
            full_name=full_name.strip(),
            profile_url=profile_url,
            headline=headline,
            location=location,
            company=self._extract_company_from_headline(headline),
            note=note,
            message=message,
            invited_at=invited_at,
            mutual_connections=mutual_connections,
            metadata={"shared_text": shared_text},
        )

    async def _parse_invitation_time(self, card: Locator) -> Optional[datetime]:
        timestamp_text = await self._safe_text(card, "time")
        if not timestamp_text:
            return None
        try:
            return datetime.fromisoformat(timestamp_text)
        except ValueError:
            return None

    async def _safe_text(self, card: Locator, selector: str) -> Optional[str]:
        locator = card.locator(selector).first
        try:
            if await locator.count() == 0:
                return None
            value = await locator.inner_text()
            return value.strip()
        except Exception:
            return None

    def _extract_profile_id(self, url: str) -> Optional[str]:
        match = re.search(r"/in/([a-zA-Z0-9-_%]+)/?", url)
        if match:
            return match.group(1)
        return None

    def _extract_company_from_headline(self, headline: Optional[str]) -> Optional[str]:
        if not headline:
            return None
        parts = re.split(r" at | @ ", headline, maxsplit=1)
        if len(parts) == 2:
            return parts[1].strip()
        return None

    def _parse_mutual_connections(self, text: Optional[str]) -> Optional[int]:
        if not text:
            return None
        match = re.search(r"(\d+)", text.replace(",", ""))
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                return None
        return None
