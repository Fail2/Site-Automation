from playwright.async_api import Locator, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError


class HomePage:
    def __init__(self, page: Page) -> None:
        self.page = page

        self.location_input = page.get_by_placeholder("Enter a location", exact=True)

        self.location_suggestions = page.locator(
            ".pac-item.pac-location > .auto-content:visible"
        )

    async def search_location(self, keyword: str) -> None:
        await self.location_input.click()
        await self.location_input.fill(keyword)

    async def get_location_suggestions(self) -> list[Locator]:
        try:
            await self.location_suggestions.first.wait_for(state="visible")
        except PlaywrightTimeoutError:
            return []

        return await self.location_suggestions.all()

    async def get_selected_location(self) -> str:
        return (await self.location_input.input_value()).strip()
