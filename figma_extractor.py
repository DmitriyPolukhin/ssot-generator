"""
Figma Extractor - извлечение design tokens и компонентов из Figma файлов.

Использует Figma API для получения:
- Variables (design tokens)
- Styles (colors, typography, effects)
- Components и их варианты
"""

import os
import json
import aiohttp
from typing import Optional
from dataclasses import dataclass, field, asdict


@dataclass
class FigmaVariable:
    """Figma Variable (design token)"""
    id: str
    name: str
    type: str  # COLOR, NUMBER, STRING, BOOLEAN
    value: any
    collection_name: Optional[str] = None
    mode_name: Optional[str] = None


@dataclass
class FigmaStyle:
    """Figma Style"""
    id: str
    name: str
    style_type: str  # FILL, TEXT, EFFECT, GRID
    description: Optional[str] = None
    values: list = field(default_factory=list)


@dataclass
class FigmaComponent:
    """Figma Component"""
    id: str
    name: str
    description: Optional[str] = None
    key: Optional[str] = None
    component_set_id: Optional[str] = None
    variants: list = field(default_factory=list)


@dataclass
class FigmaSSOT:
    """Single Source of Truth из Figma"""
    file_name: str
    file_key: str
    variables: list = field(default_factory=list)
    styles: list = field(default_factory=list)
    components: list = field(default_factory=list)
    component_sets: list = field(default_factory=list)


class FigmaExtractor:
    """
    Класс для извлечения данных из Figma через API.
    
    Использование:
        extractor = FigmaExtractor(token="your-token")
        ssot = await extractor.extract(file_key="ABC123")
    """
    
    API_BASE = "https://api.figma.com/v1"
    
    def __init__(self, token: Optional[str] = None):
        """
        Инициализация экстрактора.
        
        Args:
            token: Figma Access Token. Если не указан, берется из FIGMA_ACCESS_TOKEN env.
        """
        self.token = token or os.environ.get("FIGMA_ACCESS_TOKEN")
        if not self.token:
            raise ValueError(
                "Figma token required. Set FIGMA_ACCESS_TOKEN env or pass token parameter."
            )
        
        self.headers = {"X-Figma-Token": self.token}
        self._session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        self._session = aiohttp.ClientSession(headers=self.headers)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._session:
            await self._session.close()
    
    @property
    def session(self) -> aiohttp.ClientSession:
        if not self._session:
            self._session = aiohttp.ClientSession(headers=self.headers)
        return self._session
    
    async def _get(self, endpoint: str) -> dict:
        """Выполнить GET запрос к Figma API."""
        url = f"{self.API_BASE}{endpoint}"
        async with self.session.get(url) as response:
            if response.status == 403:
                raise PermissionError("Invalid Figma token or no access to file")
            if response.status == 404:
                raise FileNotFoundError(f"Figma resource not found: {endpoint}")
            response.raise_for_status()
            return await response.json()
    
    async def get_file(self, file_key: str) -> dict:
        """Получить информацию о файле."""
        return await self._get(f"/files/{file_key}")
    
    async def get_variables(self, file_key: str) -> list[FigmaVariable]:
        """
        Извлечь Variables (design tokens) из Figma файла.
        
        Variables в Figma — это именованные значения, которые можно использовать
        как design tokens: цвета, отступы, размеры и т.д.
        """
        try:
            data = await self._get(f"/files/{file_key}/variables/local")
        except Exception as e:
            print(f"Warning: Could not fetch variables: {e}")
            return []
        
        variables = []
        meta = data.get("meta", {})
        variable_collections = meta.get("variableCollections", {})
        variables_data = meta.get("variables", {})
        
        for var_id, var in variables_data.items():
            # Получаем значение для первого режима (обычно это default)
            values_by_mode = var.get("valuesByMode", {})
            first_mode_value = next(iter(values_by_mode.values()), None) if values_by_mode else None
            
            # Получаем имя коллекции
            collection_id = var.get("variableCollectionId")
            collection = variable_collections.get(collection_id, {})
            
            variable = FigmaVariable(
                id=var_id,
                name=var.get("name", ""),
                type=var.get("resolvedType", "UNKNOWN"),
                value=first_mode_value,
                collection_name=collection.get("name"),
                mode_name=None  # Можно добавить, если нужно
            )
            variables.append(variable)
        
        return variables
    
    async def get_styles(self, file_key: str) -> list[FigmaStyle]:
        """
        Извлечь Styles из Figma файла.
        
        Styles — это именованные стили для цветов, типографики, эффектов.
        """
        file_data = await self.get_file(file_key)
        styles = []
        
        # Styles хранятся в корне документа
        for style_id, style in file_data.get("styles", {}).items():
            figma_style = FigmaStyle(
                id=style_id,
                name=style.get("name", ""),
                style_type=style.get("styleType", "UNKNOWN"),
                description=style.get("description"),
                values=[]  # Значения нужно получать отдельно для каждого стиля
            )
            styles.append(figma_style)
        
        return styles
    
    async def get_components(self, file_key: str) -> list[FigmaComponent]:
        """
        Извлечь Components из Figma файла.
        
        Components — это переиспользуемые элементы интерфейса.
        """
        file_data = await self.get_file(file_key)
        components = []
        
        # Components хранятся в document tree
        def find_components(node: dict, parent_name: str = ""):
            """Рекурсивный поиск компонентов в дереве."""
            if node.get("type") == "COMPONENT":
                component = FigmaComponent(
                    id=node.get("id"),
                    name=node.get("name"),
                    description=node.get("description"),
                    key=node.get("key"),
                    component_set_id=node.get("componentSetId"),
                    variants=[]
                )
                components.append(component)
            
            # Ищем в детях
            for child in node.get("children", []):
                find_components(child, node.get("name", ""))
        
        document = file_data.get("document", {})
        find_components(document)
        
        return components
    
    async def get_component_sets(self, file_key: str) -> list[dict]:
        """
        Извлечь Component Sets (группы вариантов компонентов).
        
        Component Sets содержат варианты компонента (например, Button с разными states).
        """
        file_data = await self.get_file(file_key)
        component_sets = []
        
        def find_component_sets(node: dict):
            """Рекурсивный поиск component sets."""
            if node.get("type") == "COMPONENT_SET":
                # Собираем варианты
                variants = []
                for child in node.get("children", []):
                    if child.get("type") == "COMPONENT":
                        variant_info = {
                            "id": child.get("id"),
                            "name": child.get("name"),
                            "properties": child.get("componentPropertyDefinitions", {})
                        }
                        variants.append(variant_info)
                
                component_set = {
                    "id": node.get("id"),
                    "name": node.get("name"),
                    "description": node.get("description"),
                    "variants": variants
                }
                component_sets.append(component_set)
            
            for child in node.get("children", []):
                find_component_sets(child)
        
        document = file_data.get("document", {})
        find_component_sets(document)
        
        return component_sets
    
    async def extract(self, file_key: str) -> FigmaSSOT:
        """
        Полное извлечение данных из Figma файла.
        
        Args:
            file_key: Ключ Figma файла (из URL: figma.com/file/FILE_KEY/...)
        
        Returns:
            FigmaSSOT с переменными, стилями и компонентами
        """
        # Получаем базовую информацию о файле
        file_data = await self.get_file(file_key)
        file_name = file_data.get("name", "Unknown")
        
        # Извлекаем все данные
        variables = await self.get_variables(file_key)
        styles = await self.get_styles(file_key)
        components = await self.get_components(file_key)
        component_sets = await self.get_component_sets(file_key)
        
        return FigmaSSOT(
            file_name=file_name,
            file_key=file_key,
            variables=variables,
            styles=styles,
            components=components,
            component_sets=component_sets
        )
    
    def to_markdown(self, ssot: FigmaSSOT) -> str:
        """Конвертировать SSOT в Markdown формат."""
        lines = [
            f"# {ssot.file_name} - Single Source of Truth (Figma)",
            "",
            f"**File Key:** `{ssot.file_key}`",
            "",
            "## 📊 Overview",
            "",
            f"| Category | Count |",
            f"|----------|-------|",
            f"| Variables | {len(ssot.variables)} |",
            f"| Styles | {len(ssot.styles)} |",
            f"| Components | {len(ssot.components)} |",
            f"| Component Sets | {len(ssot.component_sets)} |",
            "",
        ]
        
        # Variables (Design Tokens)
        if ssot.variables:
            lines.extend([
                "## 🎨 Design Tokens (Variables)",
                "",
            ])
            
            # Группируем по типу
            by_type = {}
            for var in ssot.variables:
                var_type = var.type
                if var_type not in by_type:
                    by_type[var_type] = []
                by_type[var_type].append(var)
            
            for var_type, vars_list in by_type.items():
                lines.append(f"### {var_type}")
                lines.append("")
                lines.append("| Name | Value | Collection |")
                lines.append("|------|-------|------------|")
                
                for var in vars_list:
                    value = var.value
                    if isinstance(value, dict) and "r" in value:
                        # Цвет в формате RGB
                        r = int(value.get("r", 0) * 255)
                        g = int(value.get("g", 0) * 255)
                        b = int(value.get("b", 0) * 255)
                        a = value.get("a", 1)
                        if a < 1:
                            value = f"rgba({r}, {g}, {b}, {a})"
                        else:
                            value = f"#{r:02x}{g:02x}{b:02x}"
                    elif isinstance(value, dict):
                        value = json.dumps(value)
                    
                    lines.append(f"| `{var.name}` | `{value}` | {var.collection_name or '-'} |")
                
                lines.append("")
        
        # Styles
        if ssot.styles:
            lines.extend([
                "## 🎭 Styles",
                "",
                "| Name | Type | Description |",
                "|------|------|-------------|",
            ])
            
            for style in ssot.styles:
                desc = style.description or "-"
                lines.append(f"| `{style.name}` | {style.style_type} | {desc} |")
            
            lines.append("")
        
        # Component Sets
        if ssot.component_sets:
            lines.extend([
                "## 🧩 Component Sets",
                "",
            ])
            
            for cs in ssot.component_sets:
                lines.append(f"### {cs['name']}")
                lines.append("")
                if cs.get("description"):
                    lines.append(f"*{cs['description']}*")
                    lines.append("")
                lines.append(f"**Variants:** {len(cs['variants'])}")
                lines.append("")
                
                if cs['variants']:
                    lines.append("| Variant | Properties |")
                    lines.append("|---------|------------|")
                    for v in cs['variants']:
                        props = ", ".join(v.get("properties", {}).keys()) or "-"
                        lines.append(f"| `{v['name']}` | {props} |")
                    lines.append("")
        
        # Components
        if ssot.components:
            lines.extend([
                "## 📦 Components",
                "",
                "| Name | Description |",
                "|------|-------------|",
            ])
            
            for comp in ssot.components:
                desc = comp.description or "-"
                lines.append(f"| `{comp.name}` | {desc} |")
            
            lines.append("")
        
        # CSS Variables
        if ssot.variables:
            lines.extend([
                "## 💻 CSS Variables",
                "",
                "```css",
                ":root {",
            ])
            
            for var in ssot.variables:
                css_name = var.name.lower().replace("/", "-").replace(" ", "-")
                value = var.value
                
                if isinstance(value, dict) and "r" in value:
                    r = int(value.get("r", 0) * 255)
                    g = int(value.get("g", 0) * 255)
                    b = int(value.get("b", 0) * 255)
                    a = value.get("a", 1)
                    if a < 1:
                        value = f"rgba({r}, {g}, {b}, {a})"
                    else:
                        value = f"#{r:02x}{g:02x}{b:02x}"
                elif isinstance(value, dict):
                    value = json.dumps(value)
                
                lines.append(f"  --{css_name}: {value};")
            
            lines.extend([
                "}",
                "```",
                "",
            ])
        
        lines.extend([
            "---",
            "",
            f"*Generated from Figma file: {ssot.file_name}*",
        ])
        
        return "\n".join(lines)
    
    def to_json(self, ssot: FigmaSSOT) -> dict:
        """Конвертировать SSOT в JSON формат."""
        return {
            "file_name": ssot.file_name,
            "file_key": ssot.file_key,
            "variables": [asdict(v) for v in ssot.variables],
            "styles": [asdict(s) for s in ssot.styles],
            "components": [asdict(c) for c in ssot.components],
            "component_sets": ssot.component_sets
        }


async def main():
    """Пример использования."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Extract SSOT from Figma file")
    parser.add_argument("file_key", help="Figma file key")
    parser.add_argument("--token", help="Figma access token")
    parser.add_argument("--output", "-o", default=".", help="Output directory")
    parser.add_argument("--format", "-f", choices=["md", "json", "both"], default="both")
    
    args = parser.parse_args()
    
    async with FigmaExtractor(token=args.token) as extractor:
        print(f"Extracting from Figma file: {args.file_key}...")
        ssot = await extractor.extract(args.file_key)
        
        print(f"Found:")
        print(f"  - {len(ssot.variables)} variables")
        print(f"  - {len(ssot.styles)} styles")
        print(f"  - {len(ssot.components)} components")
        print(f"  - {len(ssot.component_sets)} component sets")
        
        # Сохраняем результаты
        import os
        os.makedirs(args.output, exist_ok=True)
        
        base_name = ssot.file_name.lower().replace(" ", "_")
        
        if args.format in ["md", "both"]:
            md_path = os.path.join(args.output, f"{base_name}.md")
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(extractor.to_markdown(ssot))
            print(f"Markdown saved: {md_path}")
        
        if args.format in ["json", "both"]:
            json_path = os.path.join(args.output, f"{base_name}.json")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(extractor.to_json(ssot), f, indent=2, ensure_ascii=False)
            print(f"JSON saved: {json_path}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
