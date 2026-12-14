from playwright.async_api import Error as PlaywrightError

from automation.services.browser import browser_page
from automation.services.validators import (
    CriticalCheckFailed,
    Validator,
)

SITE_NAME = "simplytravelguide.org"
BASE_URL = "https://simplytravelguide.org/"


async def run() -> bool:
    validator = Validator(site_name=SITE_NAME)
    current_url = BASE_URL

    try:
        async with browser_page() as page:
            response = await page.goto(
                BASE_URL,
                wait_until="domcontentloaded",
            )

            current_url = page.url
            status = response.status if response else None

            await validator.check(
                name="Home page HTTP status",
                url=current_url,
                passed=status == 200,
                expected=200,
                actual=status,
                critical=True,
            )

            title = await page.title()

            await validator.check(
                name="Home page title",
                url=current_url,
                passed=bool(title.strip()),
                expected="Non-empty page title",
                actual=title,
            )

    except CriticalCheckFailed:
        return False

    except PlaywrightError as error:
        await validator.check(
            name="Browser operation",
            url=current_url,
            passed=False,
            expected="Successful browser operation",
            actual=str(error),
        )
        return False

    return not validator.has_failures
