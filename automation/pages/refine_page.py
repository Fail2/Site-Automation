from urllib.parse import parse_qsl, urljoin, urlparse

from playwright.async_api import Locator, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError


class RefinePage:
    """Represent the property search results page."""

    def __init__(self, page: Page) -> None:
        """Initialize refine page locators."""

        self.page = page

        self.date_filter = page.locator("#standalone-dp")
        self.guest_filter = page.locator("#js-guest-picker")
        self.tiles_container = page.locator("#js-tiles-container")
        self.tile_cards = self.tiles_container.locator(".sp-property-card")

    async def wait_for_refine_page(self, refine_url: str) -> None:
        """Wait for navigation to the refine page."""

        await self.page.wait_for_url(f"{refine_url}?**", wait_until="load")

    async def get_page_layout(self) -> str | None:
        """Retrieve the current page layout."""

        return await self.page.evaluate("() => window.ScriptData?.pageLayout ?? null")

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

    async def get_tile_cards(self) -> tuple[bool, list[Locator]]:
        """Wait for the property container and retrieve its tile cards.

        Returns:
            A tuple containing the container visibility status and
            the list of available property tile locators.
        """
        try:
            await self.tiles_container.wait_for(state="visible")
        except PlaywrightTimeoutError:
            return False, []

        try:
            await self.tile_cards.first.wait_for(state="visible")
        except PlaywrightTimeoutError:
            return True, []

        return True, await self.tile_cards.all()

    async def get_image_data(self, image: Locator) -> tuple[str, str | None]:
        """Retrieve image URL and ALT attribute."""
        src = await image.get_attribute("src")
        alt_text = await image.get_attribute("alt")

        image_url = urljoin(self.page.url, src) if src else ""

        return image_url, alt_text

    def get_tile_fields(self, tile: Locator) -> dict[str, Locator]:
        """Retrieve property tile field locators."""
        return {
            "Title": tile.locator('a[aria-label="property-title"]'),
            "Rating": tile.locator(".review-general"),
            "Price": tile.locator(".listing-price .price-info"),
        }

    async def open_property_details(self, tile: Locator) -> Page:
        """Open the property details page in a new tab."""
        title = tile.locator('a[aria-label="property-title"]')

        async with self.page.expect_popup() as popup:
            await title.click()

        return await popup.value

    async def get_tile_images(self, tile: Locator) -> list[Locator]:
        """Retrieve all property slider images."""
        image_section = tile.locator(".image-section.relative")

        next_arrow = image_section.locator(
            "p.slider-next.slide-arrow:not(.slide-next-last) > svg.icon use"
        )

        if await next_arrow.is_visible():
            await next_arrow.click()

            images = image_section.locator(".slides > .slide > img")

            await images.first.wait_for(state="attached")

            return await images.all()

        featured_image = image_section.locator("img.featured-image")

        await featured_image.wait_for(state="attached")

        return [featured_image]
