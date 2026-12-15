from urllib.parse import parse_qsl, urlparse

from playwright.async_api import Page


class RefinePage:
    """Represent the property search results page."""

    def __init__(self, page: Page) -> None:
        """Initialize refine page locators."""

        self.page = page

        self.date_filter = page.locator("#standalone-dp")
        self.guest_filter = page.locator("#js-guest-picker")

    async def wait_for_refine_page(self, refine_url: str) -> None:
        """Wait for navigation to the refine page."""

        await self.page.wait_for_url(f"{refine_url}?**", wait_until="load")

    async def get_page_layout(self) -> str | None:
        """Retrieve the current page layout."""

        return await self.page.evaluate(
            "() => window.ScriptData?.pageLayout ?? null"
        )

    def get_url_parameters(self) -> dict[str, str]:
        """Extract and decode URL query parameters."""

        return dict(parse_qsl(urlparse(self.page.url).query))

    async def get_selected_dates(self) -> tuple[str, str]:
        """Extract check-in and check-out from the date filter."""

        await self.date_filter.wait_for(state="visible")
        date_range = await self.date_filter.inner_text()

        check_in, check_out = date_range.split(" - ")

        return check_in.strip(), check_out.strip()

    async def get_guest_count(self) -> int:
        """Read the displayed guest count without opening the filter.

        Raises:
            ValueError: If the visible label does not state a count.
        """
        await self.guest_filter.wait_for(state="visible")
        label = (await self.guest_filter.inner_text()).strip()
        value = label.removesuffix(" Guests").removesuffix(" Guest")
        if not value.isdecimal():
            raise ValueError(f"No guest count displayed: {label!r}")
        return int(value)
