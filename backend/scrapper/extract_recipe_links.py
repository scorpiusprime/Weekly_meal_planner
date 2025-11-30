"""
Extract all recipe links from FITTR website and save to a file.
This script will be used to get all recipe URLs for later processing.
"""
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
import time
import json
import os
import signal
import sys
from pathlib import Path

SCRAPPER_DIR = Path(__file__).parent

def setup_driver():
    """Setup Selenium WebDriver."""
    chrome_options = Options()
    chrome_options.add_argument('--headless')  # Run in background
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        return driver
    except Exception as e:
        print(f"Error setting up Chrome driver: {e}")
        print("\nTrying alternative method...")
        try:
            driver = webdriver.Chrome(options=chrome_options)
            return driver
        except Exception as e2:
            print(f"Fallback also failed: {e2}")
            return None

def scroll_to_load_content(driver, max_scrolls=15):
    """Scroll page to load lazy-loaded content."""
    last_height = driver.execute_script("return document.body.scrollHeight")
    scroll_attempts = 0
    
    while scroll_attempts < max_scrolls:
        # Scroll down
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)  # Wait for content to load
        
        # Check if new content loaded
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            scroll_attempts += 1
            if scroll_attempts >= 3:
                break
        else:
            scroll_attempts = 0
        last_height = new_height
    
    # Scroll back to top
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)

def extract_recipe_links_from_page(driver, url, page_num=1):
    """Extract recipe links from a given page."""
    recipe_links = set()
    
    try:
        print(f"  Loading page {page_num}: {url}")
        driver.get(url)
        
        # Wait for page to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Wait for JavaScript to render content
        time.sleep(3)
        
        # Scroll to load all content
        scroll_to_load_content(driver)
        
        # Extract recipe links (using /recipe/ pattern)
        links = driver.find_elements(By.CSS_SELECTOR, "a[href*='/recipe/']")
        
        for link in links:
            try:
                href = link.get_attribute('href')
                if href and '/recipe/' in href:
                    parts = href.split('/recipe/')
                    if len(parts) > 1:
                        slug = parts[1].rstrip('/').split('?')[0]  # Remove query params
                        # Make sure it's a valid recipe slug
                        if slug and len(slug) > 5:  # Recipe slugs are longer (e.g., "instant-daal-premix-4580607")
                            recipe_links.add(href)
            except Exception as e:
                continue
        
        print(f"    Found {len(recipe_links)} recipe links on page {page_num}")
        return recipe_links
        
    except Exception as e:
        print(f"    Error extracting links from {url}: {e}")
        return set()

def extract_all_pages_from_url(driver, base_url, max_pages=100, existing_links=None, save_callback=None, save_interval=100, start_page=1):
    """Extract recipe links from all pages by clicking next button."""
    if existing_links is None:
        existing_links = set()
    
    all_recipe_links = existing_links.copy()
    page_num = start_page
    
    # If resuming, construct URL for the page we left off at
    if start_page > 1:
        if '?' in base_url:
            current_url = f"{base_url}&page={start_page}"
        else:
            current_url = f"{base_url}?page={start_page}"
        print(f"  Resuming from page {start_page}: {current_url}")
    else:
        current_url = base_url
    
    links_since_last_save = 0
    consecutive_no_new_links = 0  # Track consecutive pages with no new links
    
    try:
        while page_num <= max_pages:
            # Extract links from current page
            page_links = extract_recipe_links_from_page(driver, current_url, page_num)
            
            if not page_links:
                print(f"  No links found on page {page_num}, stopping.")
                break
            
            # Check if we've seen these links before
            new_links = page_links - all_recipe_links
            all_recipe_links.update(page_links)
            links_since_last_save += len(new_links)
            
            print(f"  Total unique links so far: {len(all_recipe_links)} (new: {len(new_links)}, page: {page_num})")
            
            # If no new links found, handle appropriately
            # When resuming, pages <= start_page will have no new links (they're already collected)
            # Only stop if we get an empty page (no links at all)
            if not new_links:
                # If page has no links at all, we've reached the end
                if len(page_links) == 0:
                    print(f"  Empty page {page_num} - no links found, reached end.")
                    break
                
                # If we're on a page that was already processed (page_num <= start_page), 
                # don't count it - just continue to new pages
                if page_num <= start_page:
                    # This is expected - these pages were already processed
                    consecutive_no_new_links = 0
                else:
                    # We're past the start page, track consecutive pages with no new links
                    consecutive_no_new_links += 1
                    # Only stop if we've gone many pages past start with no new links
                    # This handles the case where we've actually reached the end
                    if consecutive_no_new_links >= 5 and page_num >= start_page + 10:
                        print(f"  No new links found on {consecutive_no_new_links} consecutive pages after page {start_page + 10}, likely reached end.")
                        break
            else:
                consecutive_no_new_links = 0  # Reset counter if we found new links
            
            # Save incrementally every N new links
            if save_callback and links_since_last_save >= save_interval:
                print(f"  Saving progress ({links_since_last_save} new links since last save)...")
                save_callback(all_recipe_links, incremental=True, page_info={base_url: page_num})
                links_since_last_save = 0
            
            # Try to find and click "next" button
            next_button = None
            try:
                # Look for next button with various selectors
                # Common patterns: "next", "Next", ">", arrow icons, etc.
                next_selectors = [
                    "//button[contains(text(), 'next')]",
                    "//button[contains(text(), 'Next')]",
                    "//a[contains(text(), 'next')]",
                    "//a[contains(text(), 'Next')]",
                    "//button[@aria-label='next']",
                    "//button[@aria-label='Next']",
                    "//a[@aria-label='next']",
                    "//a[@aria-label='Next']",
                    "//button[contains(@class, 'next')]",
                    "//a[contains(@class, 'next')]",
                    "//button[contains(@class, 'MuiPaginationItem-nextButton')]",
                    "//button[contains(@class, 'MuiIconButton-root')]//*[contains(text(), '→')]",
                    "//button[contains(@class, 'MuiIconButton-root')]//*[contains(text(), '›')]",
                ]
                
                for selector in next_selectors:
                    try:
                        next_button = driver.find_element(By.XPATH, selector)
                        if next_button.is_displayed() and next_button.is_enabled():
                            break
                    except:
                        continue
                
                # Also try CSS selectors
                if not next_button:
                    css_selectors = [
                        "button[aria-label*='next' i]",
                        "a[aria-label*='next' i]",
                        "button.MuiPaginationItem-nextButton",
                        "a.MuiPaginationItem-nextButton",
                        "button:contains('next')",
                        "a:contains('next')",
                    ]
                    for css_selector in css_selectors:
                        try:
                            next_button = driver.find_element(By.CSS_SELECTOR, css_selector)
                            if next_button.is_displayed() and next_button.is_enabled():
                                break
                        except:
                            continue
                
            except Exception as e:
                pass
            
            if next_button:
                try:
                    # Scroll to button to make sure it's visible
                    driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                    time.sleep(1)
                    
                    # Check if button is disabled (indicates last page)
                    if next_button.get_attribute('disabled') == 'true' or 'disabled' in next_button.get_attribute('class'):
                        print(f"  Next button is disabled on page {page_num}, reached end.")
                        break
                    
                    # Click next button
                    driver.execute_script("arguments[0].click();", next_button)
                    time.sleep(3)  # Wait for new page to load
                    
                    # Get new URL to verify we moved to next page
                    new_url = driver.current_url
                    if new_url == current_url:
                        # URL didn't change, might be last page
                        print(f"  URL didn't change after clicking next, reached end.")
                        break
                    current_url = new_url
                    page_num += 1
                    
                except Exception as e:
                    print(f"  Error clicking next button: {e}")
                    # Try to get URL from href if it's a link
                    try:
                        href = next_button.get_attribute('href')
                        if href and href != current_url:
                            current_url = href
                            page_num += 1
                        else:
                            break
                    except:
                        break
            else:
                # No next button found, try alternative methods
                # Don't print this every time - only if we're actually trying to find pagination
                import re
                
                # Method 1: Check if URL has page parameter
                if '?page=' in current_url or '&page=' in current_url:
                    page_match = re.search(r'[?&]page=(\d+)', current_url)
                    if page_match:
                        next_page = int(page_match.group(1)) + 1
                        if '?page=' in current_url:
                            next_url = re.sub(r'[?&]page=\d+', f'?page={next_page}', current_url)
                        else:
                            next_url = re.sub(r'[?&]page=\d+', f'&page={next_page}', current_url)
                        # Only try next page if we haven't exceeded reasonable limit
                        if next_page <= 100:  # Reasonable max
                            current_url = next_url
                            page_num += 1
                        else:
                            print(f"  Reached page limit (100), stopping.")
                            break
                    else:
                        print(f"  Could not extract page number from URL, stopping.")
                        break
                # Method 2: Try adding page parameter to base URL
                elif base_url.endswith('/') or base_url.endswith('explore'):
                    next_page = page_num + 1
                    if next_page <= 100:  # Reasonable max
                        if '?' in base_url:
                            current_url = f"{base_url}&page={next_page}"
                        else:
                            current_url = f"{base_url}?page={next_page}"
                        page_num += 1
                    else:
                        print(f"  Reached page limit (100), stopping.")
                        break
                # Method 3: Look for pagination numbers/links
                else:
                    try:
                        # Try to find page number links (e.g., "2", "3", etc.)
                        page_links = driver.find_elements(By.XPATH, "//a[contains(@class, 'MuiPaginationItem')] | //button[contains(@class, 'MuiPaginationItem')]")
                        next_page_num = None
                        for link in page_links:
                            try:
                                text = link.text.strip()
                                if text.isdigit():
                                    page_num_val = int(text)
                                    if page_num_val == page_num + 1:
                                        next_page_num = page_num_val
                                        # Click the page number
                                        driver.execute_script("arguments[0].click();", link)
                                        time.sleep(3)
                                        current_url = driver.current_url
                                        page_num = next_page_num
                                        print(f"  Clicked page number {next_page_num}")
                                        break
                            except:
                                continue
                        
                        if next_page_num is None:
                            print(f"  No pagination method found, stopping at page {page_num}.")
                            print(f"  Total links collected: {len(all_recipe_links)}")
                            break
                    except Exception as e:
                        print(f"  Error trying alternative pagination: {e}")
                        print(f"  Stopping at page {page_num}. Total links: {len(all_recipe_links)}")
                        break
            
            # Safety check: if we've been on the same page for too long
            if page_num > max_pages:
                print(f"  Reached maximum page limit ({max_pages}), stopping.")
                break
        
        return all_recipe_links, page_num
        
    except Exception as e:
        print(f"  Error during pagination: {e}")
        return all_recipe_links, page_num

def get_all_recipe_links(base_url, json_filename='recipe_links.json', save_interval=100):
    """Get all recipe links from explore page and category pages."""
    # Load existing links and progress if resuming
    existing_links, last_page_dict = load_existing_links(json_filename)
    all_recipe_links = existing_links.copy()
    
    # Warn if starting fresh when file exists but is small
    if existing_links and len(existing_links) < 50:
        print(f"\n⚠ Warning: Only {len(existing_links)} existing links found.")
        print("  This might indicate pagination didn't work previously.")
        print("  Continuing to extract more links...\n")
    
    # Track current page for each URL
    current_page_dict = last_page_dict.copy()
    
    # Create save callback function that can be accessed by signal handler
    def save_progress(links, incremental=False, page_info=None):
        page_info_to_save = current_page_dict.copy()
        if page_info:
            page_info_to_save.update(page_info)
        save_links_to_file(links, json_filename=json_filename, incremental=incremental, last_page=page_info_to_save)
    
    # Setup signal handler for graceful shutdown
    # Use a list to store reference so signal handler can access current state
    links_ref = [all_recipe_links]
    page_info_ref = [current_page_dict]
    
    def signal_handler(sig, frame):
        print("\n\n⚠ Keyboard interrupt detected. Saving progress...")
        # Save the current state - this will be updated as links are found
        current_links = links_ref[0]
        current_pages = page_info_ref[0]
        save_progress(current_links, incremental=False, page_info=current_pages)
        print(f"Progress saved. Total links: {len(current_links)}")
        print(f"Last pages: {current_pages}")
        print("You can resume by running the script again.")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    
    driver = setup_driver()
    if not driver:
        return []
    
    try:
        print("=" * 60)
        print("Extracting Recipe Links from FITTR")
        print("=" * 60)
        if existing_links:
            print(f"Resuming: Found {len(existing_links)} existing links")
            if last_page_dict:
                print(f"  Last pages recorded: {last_page_dict}")
        
        # Wrapper save callback that updates the shared reference
        def save_with_update(links, incremental=False, page_info=None):
            links_ref[0] = links  # Always update the reference
            if page_info:
                page_info_ref[0].update(page_info)
            save_progress(links, incremental, page_info)
        
        # Step 1: Extract from explore page (with pagination)
        print("\nStep 1: Extracting from explore page (all pages)...")
        start_page_explore = last_page_dict.get(base_url, 1)
        # If we have existing links but no last_page recorded, estimate start page
        # (approximately 12 links per page based on observation)
        if start_page_explore == 1 and len(existing_links) > 0:
            estimated_page = max(1, (len(existing_links) // 12) + 1)
            print(f"  No last_page recorded, estimating start from page {estimated_page} (based on {len(existing_links)} existing links)")
            start_page_explore = estimated_page
        elif start_page_explore > 1:
            print(f"  Resuming from page {start_page_explore} for {base_url}")
        explore_links, final_page_explore = extract_all_pages_from_url(
            driver, base_url, 
            existing_links=all_recipe_links,
            save_callback=save_with_update,
            save_interval=save_interval,
            start_page=start_page_explore
        )
        all_recipe_links.update(explore_links)
        links_ref[0] = all_recipe_links  # Update reference
        current_page_dict[base_url] = final_page_explore
        page_info_ref[0] = current_page_dict
        print(f"  Total from explore page: {len(all_recipe_links)} recipes (ended at page {final_page_explore})")
        
        # Final save after explore page
        if len(explore_links) > 0:
            save_with_update(all_recipe_links, incremental=False, page_info={base_url: final_page_explore})
        
        # Step 2: Extract from category pages (with pagination)
        print("\nStep 2: Extracting from category pages (all pages)...")
        category_urls = [
            'https://www.fittr.com/recipes/veg/',
            'https://www.fittr.com/recipes/non-veg/'
        ]
        
        for category_url in category_urls:
            print(f"\n  Processing category: {category_url}")
            start_page_category = current_page_dict.get(category_url, 1)
            category_links, final_page_category = extract_all_pages_from_url(
                driver, category_url,
                existing_links=all_recipe_links,
                save_callback=save_with_update,
                save_interval=save_interval,
                start_page=start_page_category
            )
            new_links = category_links - all_recipe_links
            all_recipe_links.update(category_links)
            links_ref[0] = all_recipe_links  # Update reference
            current_page_dict[category_url] = final_page_category
            page_info_ref[0] = current_page_dict
            print(f"  {category_url}: Found {len(new_links)} new recipes (ended at page {final_page_category})")
            
            # Final save after each category
            if len(new_links) > 0:
                save_with_update(all_recipe_links, incremental=False, page_info={category_url: final_page_category})
            
            time.sleep(2)  # Be polite between categories
        
        print(f"\n{'=' * 60}")
        print(f"Total unique recipe links found: {len(all_recipe_links)}")
        print(f"{'=' * 60}")
        
        return sorted(list(all_recipe_links))
        
    except KeyboardInterrupt:
        print("\n\n⚠ Keyboard interrupt detected. Saving progress...")
        # Get the most current links and page info from reference
        current_links = links_ref[0] if links_ref else all_recipe_links
        current_pages = page_info_ref[0] if page_info_ref else current_page_dict
        save_progress(current_links, incremental=False, page_info=current_pages)
        print(f"Progress saved. Total links: {len(current_links)}")
        print(f"Last pages: {current_pages}")
        print("You can resume by running the script again.")
        raise
    finally:
        # Final save before closing - ensure we have the latest state
        current_links = links_ref[0] if links_ref else all_recipe_links
        current_pages = page_info_ref[0] if page_info_ref else current_page_dict
        if current_links:
            save_progress(current_links, incremental=False, page_info=current_pages)
        driver.quit()

def load_existing_links(json_filename='recipe_links.json'):
    """Load existing recipe links and progress from JSON file if it exists."""
    if os.path.exists(json_filename):
        try:
            with open(json_filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
                links = set(data.get('links', []))
                last_page = data.get('last_page', {})  # Store last page for each URL
                print(f"Loaded {len(links)} existing links from {json_filename}")
                if last_page:
                    print(f"  Last pages: {last_page}")
                return links, last_page
        except Exception as e:
            print(f"Error loading existing links: {e}")
            return set(), {}
    return set(), {}

def save_links_to_file(recipe_links, filename='recipe_links.txt', json_filename='recipe_links.json', incremental=False, last_page=None):
    """Save recipe links to both text and JSON files."""
    sorted_links = sorted(list(recipe_links))
    
    # Save as text file (one link per line)
    mode = 'a' if incremental else 'w'
    if incremental:
        # For incremental saves, append only new links
        existing_links = set()
        if os.path.exists(filename):
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    existing_links = set(line.strip() for line in f if line.strip())
            except:
                pass
        
        new_links = recipe_links - existing_links
        if new_links:
            with open(filename, 'a', encoding='utf-8') as f:
                for link in sorted(new_links):
                    f.write(link + '\n')
            print(f"  Appended {len(new_links)} new links to {filename}")
    else:
        with open(filename, 'w', encoding='utf-8') as f:
            for link in sorted_links:
                f.write(link + '\n')
        print(f"Saved {len(recipe_links)} links to {filename}")
    
    # Save as JSON file (for easier programmatic access and resuming)
    save_data = {
        'total_recipes': len(recipe_links),
        'links': sorted_links
    }
    if last_page:
        save_data['last_page'] = last_page
    
    with open(json_filename, 'w', encoding='utf-8') as f:
        json.dump(save_data, f, indent=2, ensure_ascii=False)
    
    if not incremental:
        print(f"Saved {len(recipe_links)} links to {json_filename}")
        
        # Print first few links for verification
        print("\nSample links:")
        for i, link in enumerate(sorted_links[:5], 1):
            print(f"  {i}. {link}")
        if len(sorted_links) > 5:
            print(f"  ... and {len(sorted_links) - 5} more")

def main():
    base_url = 'https://www.fittr.com/recipes/explore/'
    
    # Extract all recipe links
    recipe_links = get_all_recipe_links(base_url)
    
    if recipe_links:
        # Save to files
        save_links_to_file(recipe_links)
        print("\n✓ Recipe links extraction completed successfully!")
    else:
        print("\n✗ No recipe links found. Please check the website structure.")

if __name__ == "__main__":
    main()

