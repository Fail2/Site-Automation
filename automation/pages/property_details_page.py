from playwright.async_api import Locator, Page


class PropertyDetailsPage:
    """Represent the property details page."""

    def __init__(self, page: Page) -> None:
        self.page = page

        self.container = page.locator("#js-details-page-container")

        self.title = self.container.locator("h1.js-ai-content-property-name")

        self.rating = self.container.locator(
            ".rating-review .review-score, " ".rating-review .new-text"
        )

        self.price = self.container.locator(
            "#js-price-per-night:visible, " "#js-default-price:visible"
        )

    def get_fields(self) -> dict[str, Locator]:
        """Retrieve property details field locators."""
        return {
            "Title": self.title,
            "Rating": self.rating,
            "Price": self.price,
        }
