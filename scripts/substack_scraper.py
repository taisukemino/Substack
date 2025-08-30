#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright
import requests
from bs4 import BeautifulSoup
import os
import re
import time
from config import SUBSTACK_URL

def sanitize_filename(title):
    """Convert title to safe filename"""
    title = re.sub(r'[<>:"/\\|?*]', "", title)
    title = re.sub(r"\s+", "_", title)
    return title[:100]


def scrape_full_post_content(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    }

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")

        title_elem = soup.find("h1", class_="post-title") or soup.find("h1")
        title = title_elem.get_text(strip=True) if title_elem else "Unknown Title"

        publish_date = ""
        date_elem = soup.find("time")
        if date_elem and date_elem.get("datetime"):
            publish_date = date_elem.get("datetime")
        
        if not publish_date:
            meta_date = soup.find("meta", {"property": "article:published_time"})
            if meta_date:
                publish_date = meta_date.get("content", "")
        
        if not publish_date:
            text = soup.get_text()
            date_patterns = [
                r'(\w{3}\s+\d{1,2},\s+\d{4})',
                r'(\d{4}-\d{2}-\d{2})',
            ]
            for pattern in date_patterns:
                match = re.search(pattern, text)
                if match:
                    publish_date = match.group(1)
                    break

        content_selectors = [
            "div.available-content",
            "div.body",
            "article",
            "div.post-content",
        ]

        content = ""
        for selector in content_selectors:
            content_div = soup.select_one(selector)
            if content_div:
                for element in content_div.find_all(
                    ["script", "style", "nav", "header", "footer"]
                ):
                    element.decompose()
                content = content_div.get_text("\n", strip=True)
                content = re.sub(r"\n\s*\n\s*\n", "\n\n", content)
                break

        return {
            "title": title,
            "content": content,
            "published": publish_date,
            "url": url,
        }

    except Exception as e:
        print(f"  Error scraping {url}: {e}")
        return None


async def get_all_posts_with_infinite_scroll(substack_url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        print(f"Loading archive page: {substack_url}/archive")
        await page.goto(f"{substack_url}/archive", wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        all_posts = []
        seen_urls = set()
        no_new_posts_count = 0

        print("Starting infinite scroll...")

        while no_new_posts_count < 5:
            post_links = await page.query_selector_all('a[href*="/p/"]')

            current_posts = []
            new_urls_found = False
            
            for link in post_links:
                href = await link.get_attribute("href")
                title = await link.text_content()

                if href and "/p/" in href:
                    if href.startswith("/"):
                        href = substack_url + href

                    if href not in seen_urls:
                        new_urls_found = True
                        seen_urls.add(href)

                        if "/comments" in href or "/comment" in href:
                            continue

                        current_posts.append({
                            "url": href,
                            "title": (title or "").strip() or "Unknown Title",
                        })

            all_posts.extend(current_posts)
            print(f"Found {len(current_posts)} new posts (total: {len(all_posts)})")

            if not new_urls_found:
                no_new_posts_count += 1
            else:
                no_new_posts_count = 0

            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(3000)

            load_more_buttons = await page.query_selector_all(
                'button:has-text("Load more"), button:has-text("Show more")'
            )
            for button in load_more_buttons:
                try:
                    await button.click()
                    await page.wait_for_timeout(2000)
                except:
                    pass

        await browser.close()
        return all_posts


async def backup_substack():
    print(f"🚀 Starting backup of: {SUBSTACK_URL}")
    print("Phase 1: Discovering all post URLs...")
    
    os.makedirs("posts", exist_ok=True)
    discovered_posts = await get_all_posts_with_infinite_scroll(SUBSTACK_URL)

    if not discovered_posts:
        print("❌ No posts discovered!")
        return

    print(f"🎯 Discovered {len(discovered_posts)} posts total!")
    print(f"Phase 2: Scraping full content from {len(discovered_posts)} posts...")

    successful_posts = 0
    failed_posts = 0
    total_chars = 0

    for i, post_info in enumerate(discovered_posts, 1):
        url = post_info["url"]
        print(f"\n[{i}/{len(discovered_posts)}] Processing: {post_info['title'][:50]}...")

        post_data = scrape_full_post_content(url)
        if not post_data:
            failed_posts += 1
            continue

        safe_title = sanitize_filename(post_data["title"])
        filename = f"posts/{safe_title}.md"

        counter = 1
        original_filename = filename
        while os.path.exists(filename):
            name_part = original_filename.replace(".md", "")
            filename = f"{name_part}_{counter}.md"
            counter += 1

        with open(filename, "w", encoding="utf-8") as f:
            f.write(f"# {post_data['title']}\n\n")
            f.write(f"**Published:** {post_data['published']}\n")
            f.write(f"**URL:** {post_data['url']}\n\n")
            f.write("---\n\n")
            f.write(post_data["content"])

        successful_posts += 1
        total_chars += len(post_data["content"])
        print(f"  ✅ Saved: {os.path.basename(filename)} ({len(post_data['content'])} chars)")
        time.sleep(1)

    print(f"\n🎉 BACKUP COMPLETE!")
    print(f"✅ Successfully saved: {successful_posts} posts")
    if failed_posts > 0:
        print(f"❌ Failed to fetch: {failed_posts} posts")
    
    print(f"📊 Total content: {total_chars:,} characters")
    print(f"📁 Files saved to: ./posts/")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_url = f"{SUBSTACK_URL}/p/from-visa-rejections-to-o-1-to-green"
        print(f"Testing date extraction on: {test_url}")
        result = scrape_full_post_content(test_url)
        if result:
            print(f"Title: {result['title']}")
            print(f"Published: '{result['published']}'")
            print(f"URL: {result['url']}")
            print(f"Content length: {len(result['content'])} chars")
        else:
            print("Failed to scrape")
    else:
        asyncio.run(backup_substack())
