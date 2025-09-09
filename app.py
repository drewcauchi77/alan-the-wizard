import sys
import asyncio
import json
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup


async def fetch_html(url: str) -> str:
    # Sets the headers expected by the site
    context_options = {
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'locale': 'en-GB', # TO CHANGE
        'timezone_id': 'Europe/Brussels',
        'viewport': {'width': 1366, 'height': 768},
        'device_scale_factor': 1,
        'has_touch': False,
        'java_script_enabled': True,
        'extra_http_headers': {
            'Accept-Language': 'en-GB,nl;q=0.9,en;q=0.8,fr;q=0.7', # TO CHANGE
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
                    'domain': 'www.decathlon.co.uk', # TO CHANGE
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
                menu_section_wrapper = item.find(class_='horizontal-menu-section__wrapper')
                menu_link_lists = menu_section_wrapper.findAll(class_='horizontal-menu-link-list')
                main_children = []

                for link_list in menu_link_lists:
                    primary_link = link_list.find('a', class_='horizontal-menu-link horizontal-menu-link--primary')

                    if primary_link:
                        primary_href = primary_link.get('href')
                        primary_label_element = primary_link.find(class_='horizontal-menu-link__label')

                        if primary_label_element:
                            primary_name = primary_label_element.get_text(strip=True)

                            secondary_links = link_list.findAll('a', class_='horizontal-menu-link horizontal-menu-link--secondary')

                            sub_children = []

                            for secondary_link in secondary_links:
                                secondary_href = secondary_link.get('href')
                                secondary_label_element = secondary_link.find(class_='horizontal-menu-link__label')

                                if secondary_label_element:
                                    secondary_name = secondary_label_element.get_text(strip=True)

                                    has_icon_right = secondary_link.find(class_='horizontal-menu-link__icon-right')

                                    if has_icon_right:
                                        sub_children.append({
                                            'link': secondary_href,
                                            'name': secondary_name,
                                            'isViewAll': True
                                        })
                                    else: 
                                        sub_children.append({
                                            'link': secondary_href,
                                            'name': secondary_name
                                        })

                            main_children.append({
                                'link': primary_href,
                                'name': primary_name,
                                'children': sub_children
                            })

                if href == '/brands': # TO CHANGE
                    brand_items = []
                    brand_cards = menu_section_wrapper.findAll('a', class_='brand-link-card')

                    for brand_card in brand_cards:
                        brand_link = brand_card.get('href')
                        brand_title = brand_card.find(class_='vp-subtitle-m')
                        brand_subtitle = brand_card.find(class_='brand-link-card__subtitle')

                        if brand_title and brand_link and brand_subtitle:
                            brand_image = brand_card.find('img')
                            brand_title_text = brand_title.get_text(strip=True)
                            brand_subtitle_text = brand_subtitle.get_text(strip=True)
                            
                            brand_data = {
                                'link': brand_link,
                                'title': brand_title_text,
                                'subtitle': brand_subtitle_text
                            }
                            
                            if brand_image:
                                brand_image_src = brand_image.get('src')
                                brand_data['image'] = brand_image_src

                            brand_items.append(brand_data)

                    main_children.append({
                        'cards': brand_items
                    })

                second_menu_wrapper = item.findAll(class_='horizontal-menu-section__wrapper')[1]
                
                # Check if this wrapper contains thematic links (single column layout)
                thematic_links = second_menu_wrapper.findAll('a', class_='thematic-link-card')
                
                if thematic_links:
                    # Handle multiple thematic links case
                    final_column_items = []
                    
                    for thematic_link in thematic_links:
                        thematic_href = thematic_link.get('href')
                        thematic_label = thematic_link.find(class_='vp-subtitle-m')
                        thematic_image = thematic_link.find('img')

                        if thematic_image and thematic_label:
                            thematic_name = thematic_label.get_text(strip=True)
                            thematic_image_src = thematic_image.get('src')
                    
                            final_column_items.append({
                                'link': thematic_href,
                                'name': thematic_name,
                                'image': thematic_image_src
                            })
                        
                    main_children.append({
                        'isFinal': True,
                        'children': final_column_items
                    })
                else:
                    # Handle regular menu list case
                    second_menu_list = second_menu_wrapper.find(class_='horizontal-menu-link-list')
                    
                    if second_menu_list:
                        final_primary_links = second_menu_list.findAll('a', class_='horizontal-menu-link horizontal-menu-link--primary')

                        final_column_items = []

                        for final_primary_link in final_primary_links:
                            final_primary_href = final_primary_link.get('href')
                            final_primary_label = final_primary_link.find(class_='horizontal-menu-link__label')

                            if final_primary_label:
                                final_primary_name = final_primary_label.get_text(strip=True)

                                final_column_items.append({
                                    'link': final_primary_href,
                                    'name': final_primary_name
                                })

                        final_secondary_link = second_menu_list.find('a', class_='horizontal-menu-link horizontal-menu-link--secondary')

                        if final_secondary_link:
                            final_secondary_href = final_secondary_link.get('href')
                            final_secondary_label = final_secondary_link.find(class_='horizontal-menu-link__label')

                            if final_secondary_label:
                                final_secondary_name = final_secondary_label.get_text(strip=True)

                                has_icon_right = final_secondary_link.find(class_='horizontal-menu-link__icon-right')

                                if has_icon_right:
                                    final_column_items.append({
                                        'link': final_secondary_href,
                                        'name': final_secondary_name,
                                        'isViewAll': True
                                    })
                                else: 
                                    final_column_items.append({
                                        'link': final_secondary_href,
                                        'name': final_secondary_name
                                    })
                        
                        main_children.append({
                            'isFinal': True,
                            'children': final_column_items
                        })

                if href == '/brands': # TO CHANGE
                    menu_data.append({
                        'isBrands': True,
                        'link': href,
                        'name': name,
                        'children': main_children
                    })
                else:
                    menu_data.append({
                        'link': href,
                        'name': name,
                        'children': main_children
                    })
    
    # Save JSON data
    with open('menu-data.json', 'w', encoding='utf-8') as f:
        json.dump(menu_data, f, indent=2, ensure_ascii=False)
    
    print(f"Extracted {len(menu_data)} menu items and saved to menu-data.json", file=sys.stderr)  


async def main():
    try:
        html = await fetch_html("https://www.decathlon.co.uk/") # TO CHANGE
        obtain_menu_data(html)
    except Exception as e:
        print(f"Failed to fetch HTML: {str(e)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())