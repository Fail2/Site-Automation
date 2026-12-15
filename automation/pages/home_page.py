from datetime import date
from playwright.async_api import Locator, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError


class HomePage:
    def __init__(self, page: Page) -> None:
        self.page = page

        self.location_input = page.get_by_placeholder("Enter a location", exact=True)

        self.location_suggestions = page.locator(
            ".pac-item.pac-location > .auto-content:visible"
        )

        self.date_input = page.locator("#datepicker")

        self.datepicker = page.locator("#datepicker-js-date-picker")

        self.confirm_date_button = self.datepicker.get_by_role(
            "button", name="Submit the form", exact=True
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

    async def open_calendar(self) -> None:
        """Open the calendar and wait for it to become visible."""

        await self.date_input.click()
        await self.datepicker.wait_for(state="visible")


    async def select_dates(self, check_in: date, check_out: date) -> None:
        """Select check-in and check-out dates using accessible labels."""

        await self.datepicker.get_by_role(
            "button",
            name=f"Choose {check_in:%b %d, %Y} as your check-in date",
            exact=True,
        ).click()

        await self.datepicker.get_by_role(
            "button",
            name=f"Choose {check_out:%b %d, %Y} as your check-out date",
            exact=True,
        ).click()


    async def confirm_dates(self) -> None:
        """Confirm the selected dates."""

        await self.confirm_date_button.click()


    async def get_selected_dates(self) -> tuple[str, str]:
        """Extract check-in and check-out from the date input value."""

        date_range = await self.date_input.input_value()

        check_in, check_out = date_range.split(" - ")

        return check_in.strip(), check_out.strip()