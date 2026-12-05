"""Render an already-retrieved HTML snapshot without access to live browsing."""
import asyncio
import os

from playwright.async_api import async_playwright


async def snapshot_text(html):
    url = "https://snapshot.invalid/"
    async with asyncio.timeout(16), async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="msedge" if os.name == "nt" else None,
            headless=True, chromium_sandbox=True,
            args=["--disable-background-networking", "--disable-extensions",
                  "--disable-sync", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--host-resolver-rules=MAP * ~NOTFOUND"])
        try:
            context = await browser.new_context(offline=True, service_workers="block", accept_downloads=False)
            page = await context.new_page()
            served = False

            async def dispatch(route):
                nonlocal served
                if not served and route.request.url == url and route.request.is_navigation_request():
                    served = True
                    await route.fulfill(body=html, status=200, content_type="text/html; charset=utf-8",
                        headers={"Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; "
                            "style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'; "
                            "frame-src 'none'; worker-src 'none'; sandbox allow-scripts"})
                else:
                    await route.abort()

            await context.route("**/*", dispatch)
            await context.route_web_socket("**/*", lambda route: route.close())
            await page.goto(url, wait_until="domcontentloaded", timeout=7000)
            # Bound the settle time for pages that insert article text after DOMContentLoaded.
            await page.locator("body").wait_for(timeout=2000)
            await asyncio.sleep(.35)
            return (await page.locator("body").inner_text(timeout=2000))[:12000].strip()
        finally:
            await browser.close()



async def render_pdf(html):
    async with asyncio.timeout(35), async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="msedge" if os.name == "nt" else None,
                                                   chromium_sandbox=True, headless=True)
        try:
            page = await browser.new_page(java_script_enabled=False, offline=True)
            await page.route("**/*", lambda route: route.abort())
            css = ("<style>body{font:11pt/1.5 Georgia,serif;margin:0;color:#17221c;} "
                   "h1,h2,h3{break-after:avoid} blockquote,p{overflow-wrap:anywhere} "
                   "h1{font-size:22pt} h2{font-size:16pt} h3{font-size:13pt}</style>")
            page_html = html.replace("<main>", css + "<main>", 1)
            await page.set_content(page_html, wait_until="domcontentloaded")
            return await page.pdf(format="A4", margin={"top":"18mm", "bottom":"18mm",
                                                       "left":"18mm", "right":"18mm"})
        finally:
            await browser.close()
