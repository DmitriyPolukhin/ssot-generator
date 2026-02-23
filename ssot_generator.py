"""
Single Source of Truth Generator Skill

Этот навык анализирует веб-сайт по URL или Figma файл и создает структурированный документ,
содержащий всю информацию о продукте в едином формате.

Usage:
    # Из веб-сайта
    python skills/ssot_generator.py https://example.com [--output docs/ssot/]
    
    # Из Figma файла
    python skills/ssot_generator.py --figma FILE_KEY [--token YOUR_TOKEN] [--output docs/ssot/]
"""

import asyncio
import aiohttp
import re
import json
import argparse
import os
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Any, Union

# Импорт Figma экстрактора
try:
    from figma_extractor import FigmaExtractor, FigmaSSOT
    FIGMA_AVAILABLE = True
except ImportError:
    FIGMA_AVAILABLE = False


class SSOTGenerator:
    """Генератор Single Source of Truth документа из URL."""
    
    def __init__(self, url: str, output_dir: str = "docs/ssot"):
        self.url = url
        self.domain = urlparse(url).netloc.replace('www.', '')
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.data = {
            "meta": {},
            "product": {},
            "features": [],
            "components": {
                "buttons": [],
                "forms": [],
                "navigation": [],
                "cards": [],
                "modals": []
            },
            "flows": [],
            "tokens": {
                "colors": [],
                "typography": [],
                "spacing": []
            },
            "links": {
                "internal": [],
                "external": []
            },
            "tech_stack": []
        }
    
    async def fetch_page(self, session: aiohttp.ClientSession, url: str) -> Optional[str]:
        """Загрузка страницы с обработкой ошибок."""
        try:
            async with session.get(url, timeout=30, ssl=False) as response:
                if response.status == 200:
                    return await response.text()
        except Exception as e:
            print(f"Error fetching {url}: {e}")
        return None
    
    async def scrape(self):
        """Основной метод скрапинга."""
        print(f"🔍 Analyzing: {self.url}")
        
        async with aiohttp.ClientSession() as session:
            html = await self.fetch_page(session, self.url)
            if not html:
                raise Exception(f"Failed to fetch {self.url}")
            
            soup = BeautifulSoup(html, 'html.parser')
            
            # Удаляем шум
            for tag in soup(['script', 'style', 'noscript', 'iframe']):
                tag.decompose()
            
            # Извлекаем данные
            self._extract_meta(soup)
            self._extract_product_info(soup)
            self._extract_components(soup)
            self._extract_links(soup)
            self._extract_tokens(soup, html)
            self._detect_tech_stack(html)
            
    def _extract_meta(self, soup: BeautifulSoup):
        """Извлечение мета-информации."""
        title = soup.find('title')
        description = soup.find('meta', attrs={'name': 'description'})
        keywords = soup.find('meta', attrs={'name': 'keywords'})
        og_title = soup.find('meta', attrs={'property': 'og:title'})
        og_description = soup.find('meta', attrs={'property': 'og:description'})
        og_image = soup.find('meta', attrs={'property': 'og:image'})
        
        h1 = soup.find('h1')
        h2_tags = soup.find_all('h2')
        
        self.data["meta"] = {
            "url": self.url,
            "domain": self.domain,
            "generated_at": datetime.now().isoformat(),
            "title": title.text.strip() if title else "",
            "description": description.get('content', '') if description else "",
            "keywords": keywords.get('content', '') if keywords else "",
            "og_title": og_title.get('content', '') if og_title else "",
            "og_description": og_description.get('content', '') if og_description else "",
            "og_image": og_image.get('content', '') if og_image else "",
            "h1": h1.text.strip() if h1 else "",
            "h2_count": len(h2_tags)
        }
        
    def _extract_product_info(self, soup: BeautifulSoup):
        """Извлечение информации о продукте."""
        # Ищем основной контент
        main = soup.find('main') or soup.find('div', class_=re.compile(r'content|main', re.I))
        
        # Ищем CTA
        cta_buttons = soup.find_all(['a', 'button'], string=re.compile(r'get started|sign up|try free|start free|learn more', re.I))
        
        # Ищем features section
        features_section = soup.find('section', class_=re.compile(r'feature', re.I))
        
        self.data["product"] = {
            "name": self.data["meta"].get("h1", ""),
            "tagline": self._extract_tagline(soup),
            "cta_buttons": [btn.text.strip() for btn in cta_buttons[:5]],
            "has_features_section": features_section is not None
        }
        
    def _extract_tagline(self, soup: BeautifulSoup) -> str:
        """Извлечение слогана/подзаголовка."""
        h1 = soup.find('h1')
        if h1:
            # Ищем ближайший параграф после h1
            next_p = h1.find_next('p')
            if next_p:
                return next_p.text.strip()[:200]
        return ""
    
    def _extract_components(self, soup: BeautifulSoup):
        """Извлечение UI компонентов."""
        # Buttons
        buttons = soup.find_all('button')
        for btn in buttons[:20]:
            btn_data = {
                "text": btn.text.strip()[:50],
                "type": btn.get('type', 'button'),
                "class": btn.get('class', [])
            }
            self.data["components"]["buttons"].append(btn_data)
        
        # Links as buttons
        link_buttons = soup.find_all('a', class_=re.compile(r'btn|button', re.I))
        for link in link_buttons[:20]:
            btn_data = {
                "text": link.text.strip()[:50],
                "href": link.get('href', ''),
                "class": link.get('class', [])
            }
            self.data["components"]["buttons"].append(btn_data)
        
        # Forms
        forms = soup.find_all('form')
        for form in forms[:10]:
            inputs = form.find_all(['input', 'textarea', 'select'])
            form_data = {
                "action": form.get('action', ''),
                "method": form.get('method', 'get'),
                "inputs_count": len(inputs),
                "input_types": list(set(inp.get('type', 'text') for inp in inputs if inp.name == 'input'))
            }
            self.data["components"]["forms"].append(form_data)
        
        # Navigation
        nav = soup.find('nav') or soup.find('header')
        if nav:
            nav_links = nav.find_all('a')
            self.data["components"]["navigation"] = [
                {"text": link.text.strip(), "href": link.get('href', '')}
                for link in nav_links[:20]
            ]
        
        # Cards
        cards = soup.find_all(['article', 'div'], class_=re.compile(r'card', re.I))
        self.data["components"]["cards"] = len(cards)
        
    def _extract_links(self, soup: BeautifulSoup):
        """Извлечение ссылок."""
        links = soup.find_all('a', href=True)
        
        for link in links[:50]:
            href = link.get('href', '')
            text = link.text.strip()[:50]
            
            if href.startswith('http'):
                if self.domain in href:
                    self.data["links"]["internal"].append({"text": text, "href": href})
                else:
                    self.data["links"]["external"].append({"text": text, "href": href})
            elif href.startswith('/'):
                full_url = f"https://{self.domain}{href}"
                self.data["links"]["internal"].append({"text": text, "href": full_url})
        
        # Убираем дубликаты
        self.data["links"]["internal"] = list({json.dumps(d, sort_keys=True): d for d in self.data["links"]["internal"]}.values())[:20]
        self.data["links"]["external"] = list({json.dumps(d, sort_keys=True): d for d in self.data["links"]["external"]}.values())[:10]
    
    def _extract_tokens(self, soup: BeautifulSoup, html: str):
        """Извлечение design tokens."""
        # Извлекаем цвета из CSS
        color_pattern = r'#[0-9a-fA-F]{3,6}|rgb\([^)]+\)|rgba\([^)]+\)'
        colors = set(re.findall(color_pattern, html))
        self.data["tokens"]["colors"] = list(colors)[:20]
        
        # Извлекаем шрифты
        font_pattern = r'font-family:\s*([^;]+)'
        fonts = set(re.findall(font_pattern, html))
        self.data["tokens"]["typography"] = list(fonts)[:10]
        
    def _detect_tech_stack(self, html: str):
        """Определение технологического стека."""
        tech_signatures = {
            "React": [r'react', r'_reactRoot', r'react-dom'],
            "Vue": [r'vue', r'__VUE__', r'v-cloak'],
            "Angular": [r'ng-', r'angular', r'[ng-]'],
            "Next.js": [r'__NEXT_DATA__', r'_next/'],
            "Nuxt.js": [r'__NUXT__', r'_nuxt/'],
            "Tailwind CSS": [r'tailwind', r'tw-'],
            "Bootstrap": [r'bootstrap', r'btn-'],
            "WordPress": [r'wp-', r'wordpress'],
            "Shopify": [r'shopify', r'Shopify'],
            "Webflow": [r'webflow', r'w-'],
            "Framer": [r'framer', r'__framer'],
            "Vercel": [r'vercel', r'X-Vercel'],
            "Netlify": [r'netlify'],
            "Cloudflare": [r'cloudflare'],
        }
        
        html_lower = html.lower()
        
        for tech, patterns in tech_signatures.items():
            for pattern in patterns:
                if re.search(pattern, html_lower, re.I):
                    self.data["tech_stack"].append(tech)
                    break
        
        self.data["tech_stack"] = list(set(self.data["tech_stack"]))
    
    def generate_markdown(self) -> str:
        """Генерация Markdown документа."""
        meta = self.data["meta"]
        product = self.data["product"]
        components = self.data["components"]
        links = self.data["links"]
        tokens = self.data["tokens"]
        tech_stack = self.data["tech_stack"]
        
        md = f"""# {meta.get('title', 'Unknown Product')} - Single Source of Truth

> Generated: {meta.get('generated_at', '')}
> Source: {meta.get('url', '')}

---

## 📋 Meta Information

| Field | Value |
|-------|-------|
| **Domain** | {meta.get('domain', '')} |
| **Title** | {meta.get('title', '')} |
| **Description** | {meta.get('description', '')[:100]}... |
| **H1** | {meta.get('h1', '')} |

---

## 🎯 Product Overview

### Name
{product.get('name', 'N/A')}

### Tagline
{product.get('tagline', 'N/A')}

### Primary CTAs
"""
        
        for cta in product.get('cta_buttons', [])[:5]:
            md += f"- {cta}\n"
        
        md += f"""
---

## 🧩 Components Inventory

### Buttons
Found: {len(components.get('buttons', []))} buttons

| Text | Type/Class |
|------|------------|
"""
        for btn in components.get('buttons', [])[:10]:
            class_str = ', '.join(btn.get('class', []))[:30] if btn.get('class') else btn.get('type', 'link')
            md += f"| {btn.get('text', '')[:30]} | {class_str} |\n"
        
        md += f"""
### Forms
Found: {len(components.get('forms', []))} forms

"""
        for i, form in enumerate(components.get('forms', []), 1):
            md += f"**Form {i}:** {form.get('inputs_count', 0)} inputs, method: {form.get('method', 'GET')}\n"
        
        md += f"""
### Navigation
{len(components.get('navigation', []))} navigation items

"""
        for nav in components.get('navigation', [])[:10]:
            md += f"- [{nav.get('text', '')}]({nav.get('href', '')})\n"
        
        md += f"""
### Cards
Found: {components.get('cards', 0)} card components

---

## 🔗 Links Structure

### Internal Links ({len(links.get('internal', []))})
"""
        for link in links.get('internal', [])[:10]:
            md += f"- [{link.get('text', '')}]({link.get('href', '')})\n"
        
        md += f"""
### External Links ({len(links.get('external', []))})
"""
        for link in links.get('external', [])[:5]:
            md += f"- [{link.get('text', '')}]({link.get('href', '')})\n"
        
        md += f"""
---

## 🎨 Design Tokens

### Colors
"""
        for color in tokens.get('colors', [])[:10]:
            md += f"- `{color}`\n"
        
        md += f"""
### Typography
"""
        for font in tokens.get('typography', [])[:5]:
            md += f"- {font}\n"
        
        md += f"""
---

## 🔧 Detected Tech Stack

"""
        for tech in tech_stack:
            md += f"- {tech}\n"
        
        if not tech_stack:
            md += "_No specific technologies detected_\n"
        
        md += f"""
---

## 📊 Summary

| Metric | Count |
|--------|-------|
| Buttons | {len(components.get('buttons', []))} |
| Forms | {len(components.get('forms', []))} |
| Nav Items | {len(components.get('navigation', []))} |
| Cards | {components.get('cards', 0)} |
| Internal Links | {len(links.get('internal', []))} |
| External Links | {len(links.get('external', []))} |
| Colors Found | {len(tokens.get('colors', []))} |
| Tech Stack Items | {len(tech_stack)} |

---

*This document was auto-generated by SSOT Generator Skill*
"""
        
        return md
    
    def save(self) -> Path:
        """Сохранение документа."""
        md_content = self.generate_markdown()
        
        # Создаем безопасное имя файла
        safe_domain = re.sub(r'[^\w\-]', '_', self.domain)
        output_file = self.output_dir / f"{safe_domain}.md"
        
        output_file.write_text(md_content, encoding='utf-8')
        print(f"✅ Saved: {output_file}")
        
        # Также сохраняем JSON с сырыми данными
        json_file = self.output_dir / f"{safe_domain}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        print(f"✅ Saved: {json_file}")
        
        return output_file


async def main():
    parser = argparse.ArgumentParser(
        description='Generate Single Source of Truth document from URL or Figma',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Analyze website
  python ssot_generator.py https://example.com
  
  # Analyze Figma file
  python ssot_generator.py --figma ABC123 --token figd_your_token
  
  # Specify output directory
  python ssot_generator.py https://example.com --output docs/ssot/
        """
    )
    
    # Источник данных (взаимоисключающие)
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument('url', nargs='?', help='URL to analyze')
    source_group.add_argument('--figma', metavar='FILE_KEY', help='Figma file key')
    
    # Опции
    parser.add_argument('--output', '-o', default='docs/ssot', help='Output directory')
    parser.add_argument('--token', help='Figma access token (or set FIGMA_ACCESS_TOKEN env)')
    parser.add_argument('--format', '-f', choices=['md', 'json', 'both'], default='both',
                        help='Output format (default: both)')
    
    args = parser.parse_args()
    
    # Создаем директорию
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    if args.figma:
        # Figma источник
        if not FIGMA_AVAILABLE:
            print("❌ Figma support not available. Install requests: pip install requests")
            return
        
        token = args.token or os.environ.get("FIGMA_ACCESS_TOKEN")
        if not token:
            print("❌ Figma token required. Set FIGMA_ACCESS_TOKEN env or use --token")
            return
        
        print(f"🎨 Extracting from Figma: {args.figma}")
        
        async with FigmaExtractor(token=token) as extractor:
            ssot = await extractor.extract(args.figma)
            
            print(f"Found:")
            print(f"  - {len(ssot.variables)} variables")
            print(f"  - {len(ssot.styles)} styles")
            print(f"  - {len(ssot.components)} components")
            print(f"  - {len(ssot.component_sets)} component sets")
            
            # Сохраняем
            base_name = ssot.file_name.lower().replace(" ", "_")
            
            if args.format in ["md", "both"]:
                md_path = output_dir / f"{base_name}.md"
                md_path.write_text(extractor.to_markdown(ssot), encoding='utf-8')
                print(f"✅ Markdown saved: {md_path}")
            
            if args.format in ["json", "both"]:
                json_path = output_dir / f"{base_name}.json"
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(extractor.to_json(ssot), f, indent=2, ensure_ascii=False)
                print(f"✅ JSON saved: {json_path}")
    
    else:
        # Web источник
        print(f"🔍 Analyzing website: {args.url}")
        
        generator = SSOTGenerator(args.url, args.output)
        await generator.scrape()
        
        # Сохраняем
        safe_domain = re.sub(r'[^\w\-]', '_', generator.domain)
        
        if args.format in ["md", "both"]:
            md_path = output_dir / f"{safe_domain}.md"
            md_path.write_text(generator.generate_markdown(), encoding='utf-8')
            print(f"✅ Markdown saved: {md_path}")
        
        if args.format in ["json", "both"]:
            json_path = output_dir / f"{safe_domain}.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(generator.data, f, ensure_ascii=False, indent=2)
            print(f"✅ JSON saved: {json_path}")


if __name__ == '__main__':
    asyncio.run(main())
