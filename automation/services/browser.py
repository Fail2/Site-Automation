from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from playwright.async_api import Page, async_playwright


@asynccontextmanager
async def browser_page(
    *,
    headless: bool = False,
) -> AsyncIterator[Page]:
    """Open a page that follows the maximized window size in headed runs."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=headless,
            args=["--start-maximized"],
        )

        try:
            context = await browser.new_context(no_viewport=not headless)

            try:
                page = await context.new_page()
                page.set_default_timeout(30_000)

                yield page

            finally:
                await context.close()

        finally:
            await browser.close()
