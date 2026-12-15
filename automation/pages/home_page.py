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

        self.guest_input = page.locator("#guestInput")

        self.guest_container = page.locator(".auto-guest-content.active")

        self.increase_guest_button = self.guest_container.locator(".increase-btn")

        self.save_guest_button = self.guest_container.locator(".guests-save-btn")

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

    async def open_guest_selector(self) -> None:
        """Open the guest selector and wait until it becomes visible."""

        await self.guest_input.click()
        await self.guest_container.wait_for(state="visible")

    async def select_guests(self, tap_count: int) -> None:
        """Increase the guest count and save the selection."""

        for _ in range(tap_count):
            await self.increase_guest_button.click()

        await self.save_guest_button.click()
        await self.guest_container.wait_for(state="hidden")

    async def get_guest_count(self) -> int:
        """Extract the guest count from the guest input value."""

        guest_value = await self.guest_input.input_value()

        return int(guest_value.split()[0])
