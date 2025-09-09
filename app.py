import sys
import asyncio
from playwright.async_api import async_playwright


async def fetch_html(url: str) -> str:
    # Sets the headers expected by the site
    context_options = {
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'locale': 'en-GB', # To change locale as needed
        'timezone_id': 'Europe/Brussels',
        'viewport': {'width': 1366, 'height': 768},
        'device_scale_factor': 1,
        'has_touch': False,
        'java_script_enabled': True,
        'extra_http_headers': {
            'Accept-Language': 'en-GB,nl;q=0.9,en;q=0.8,fr;q=0.7', # To change language as needed
            'Upgrade-Insecure-Requests': '1',
        },
    }

    async with async_playwright() as p:
        # We need to run a headless site through playwright chromium
        browser = await p.chromium.launch(
            headless=True,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
                '--disable-dev-shm-usage',
            ],
        )

        try:
            context = await browser.new_context(**context_options)

            # Set your cookies
            await context.add_cookies([
                {
                    'name': 'ecom_user_id',
                    'value': 'revamp',
                    'domain': 'www.decathlon.co.uk', # To change as needed
                    'path': '/',
                }
            ])

            # Add anti-detection scripts
            await context.add_init_script(
                """
                Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
                window.chrome = { runtime: {} };
                Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
                Object.defineProperty(navigator, 'languages', { get: () => ['nl-BE', 'nl', 'en'] });
                """
            )

            page = await context.new_page()

            # Navigate to the URL
            await page.goto(url, wait_until='domcontentloaded', timeout=45000)
            await page.wait_for_load_state('networkidle', timeout=45000)

            # We need to accept the cookie if it appears, otherwise we will not be able to navigate the page
            try:
                await page.wait_for_selector('#didomi-notice-agree-button', timeout=5000)
                agree_button = page.locator('#didomi-notice-agree-button')
                await agree_button.click()
                print("Accepted cookie consent", file=sys.stderr)
                await page.wait_for_timeout(1000)
            except Exception:
                print("No cookie banner found or failed to accept", file=sys.stderr)

            # Get the HTML content
            html_content = await page.content()
            
            await context.close()
            return html_content

        except Exception as err:
            print(f"Error: {str(err)}", file=sys.stderr)
            raise err
        finally:
            await browser.close()


async def main():
    try:
        html = await fetch_html("https://www.decathlon.co.uk/")
        print(html)
    except Exception as e:
        print(f"Failed to fetch HTML: {str(e)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())