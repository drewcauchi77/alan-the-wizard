import sys
import asyncio
import json
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup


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

            # Find and click the first button.horizontal-menu-item__trigger element
            try:
                await page.wait_for_selector('button.horizontal-menu-item__trigger', timeout=10000)
                first_menu_trigger = page.locator('button.horizontal-menu-item__trigger').first
                await first_menu_trigger.click()
                print("Clicked first horizontal menu item trigger", file=sys.stderr)
                await page.wait_for_timeout(2000)  # Wait for any animations or content loading
            except Exception as e:
                print(f"Failed to find or click horizontal menu trigger: {str(e)}", file=sys.stderr)

            # Get the HTML content after clicking
            html_content = await page.content()
            
            await context.close()
            return html_content

        except Exception as err:
            print(f"Error: {str(err)}", file=sys.stderr)
            raise err
        finally:
            await browser.close()


def obtain_menu_data(html):
    soup = BeautifulSoup(html, 'html.parser')
    
    # Find all elements with class horizontal-menu-item__content
    menu_items = soup.find_all(class_='horizontal-menu-item__content')
    
    menu_data = []
    
    for item in menu_items:
        # Find anchor element with classes that include link and link--primary
        anchor = item.find('a', class_=['link', 'link--primary'])
        
        # Find .feature-link__label element
        label_element = item.find(class_='feature-link__label')
        
        if anchor and label_element:
            href = anchor.get('href')
            name = label_element.get_text(strip=True)
            
            if href and name:
                dropdown_menu = item.find(class_='horizontal-menu-section__wrapper')
                dropdown_lists = dropdown_menu.findAll(class_='horizontal-menu-link-list')
                children = []

                for dropdown_item in dropdown_lists:
                    column_title = dropdown_item.find('a', class_='horizontal-menu-link horizontal-menu-link--primary')

                    if column_title:
                        column_title_anchor = column_title.get('href')
                        column_text = column_title.find(class_='horizontal-menu-link__label')

                        if column_text:
                            column_name = column_text.get_text(strip=True)

                            sub_column_items = dropdown_item.findAll('a', class_='horizontal-menu-link horizontal-menu-link--secondary')

                            subchildren = []

                            for subcol in sub_column_items:
                                colanchor = subcol.get('href')
                                coltext = subcol.find(class_='horizontal-menu-link__label')

                                if coltext:
                                    colname = coltext.get_text(strip=True)

                                    has_icon_right = subcol.find(class_='horizontal-menu-link__icon-right')

                                    if has_icon_right:
                                        subchildren.append({
                                            'link': colanchor,
                                            'name': colname,
                                            'isViewAll': True
                                        })
                                    else: 
                                        subchildren.append({
                                            'link': colanchor,
                                            'name': colname
                                        })

                            children.append({
                                'link': column_title_anchor,
                                'name': column_name,
                                'children': subchildren
                            })

                menu_data.append({
                    'link': href,
                    'name': name,
                    'children': children
                })
    
    # Save JSON data
    with open('menu-data.json', 'w', encoding='utf-8') as f:
        json.dump(menu_data, f, indent=2, ensure_ascii=False)
    
    print(f"Extracted {len(menu_data)} menu items and saved to menu-data.json", file=sys.stderr)  


async def main():
    try:
        html = await fetch_html("https://www.decathlon.co.uk/")
        obtain_menu_data(html)
    except Exception as e:
        print(f"Failed to fetch HTML: {str(e)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())