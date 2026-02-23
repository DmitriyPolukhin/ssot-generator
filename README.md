# Single Source of Truth (SSOT) Generator

Автоматизированный инструмент для создания единой документации продукта из URL веб-сайта или Figma файла.

## 🎯 Что это такое?

SSOT Generator анализирует веб-сайт или Figma файл и создает структурированный документ, содержащий:
- Мета-информацию о продукте
- Инвентарь UI компонентов
- Структуру ссылок
- Design tokens (цвета, типографика)
- Определение технологического стека

## 🚀 Зачем это нужно?

### Проблема
При работе с существующими продуктами часто возникает проблема:
- Нет актуальной документации
- Компоненты разбросаны по кодовой базе
- Дизайн-токены не задокументированы
- Новые разработчики долго вникают в проект

### Решение
SSOT Generator создает "единый источник правды" — документ, который:
1. **Документирует текущее состояние** продукта
2. **Ускоряет онбординг** новых разработчиков
3. **Помогает при рефакторинге** — видно, что существует
4. **Используется для создания Storybook** — каталог компонентов

## 📦 Установка

```bash
# Клонируйте репозиторий
git clone https://github.com/DmitriyPolukhin/ssot-generator.git

# Установите зависимости
cd ssot-generator
pip install -r requirements.txt
```

### Зависимости

```
aiohttp>=3.9.0
beautifulsoup4>=4.12.0
lxml>=5.0.0
requests>=2.31.0  # для Figma API
```

## 🔧 Использование

### Анализ веб-сайта

```bash
python ssot_generator.py https://example.com
```

### Анализ Figma файла

```bash
# Требуется Figma Access Token
export FIGMA_TOKEN="your-figma-token"
python ssot_generator.py --figma FILE_KEY
```

### С указанием директории

```bash
python ssot_generator.py https://example.com --output docs/ssot/
```

## 📄 Выходные файлы

После запуска создаются два файла:

### 1. Markdown документ (`domain.md`)

```markdown
# Example Product - Single Source of Truth

## 📋 Meta Information
| Field | Value |
|-------|-------|
| Domain | example.com |
| Title | Example Product |

## 🎯 Product Overview
### Name
Product Name

## 🧩 Components Inventory
### Buttons
Found: 7 buttons

## 🎨 Design Tokens
### Colors
- `#00ff88` (accent)
- `#0a0a0a` (background)

## 🔧 Detected Tech Stack
- React
- Tailwind CSS
```

### 2. JSON данные (`domain.json`)

Сырые данные для программной обработки:

```json
{
  "meta": { "title": "...", "domain": "..." },
  "components": { "buttons": [...], "forms": [...] },
  "tokens": { "colors": [...], "typography": [...] },
  "tech_stack": ["React", "Tailwind"]
}
```

## 🔍 Что извлекается

### Из веб-сайта

| Тип | Что ищется |
|-----|------------|
| Buttons | `<button>`, `<a class="btn">` |
| Forms | `<form>` с input полями |
| Navigation | `<nav>`, `<header>` |
| Cards | `<article>`, `<div class="card">` |
| Colors | hex, rgb, rgba значения |
| Typography | font-family значения |

### Из Figma

| Тип | Что извлекается |
|-----|-----------------|
| Variables | Colors, Numbers, Strings |
| Styles | Text, Color, Effect styles |
| Components | Имена, описания, variants |
| Component Sets | Свойства и значения |

## 🎨 Figma MCP Integration

SSOT Generator поддерживает интеграцию с Figma через API:

```python
# Пример использования Figma API
from ssot_generator import FigmaExtractor

extractor = FigmaExtractor(token="your-token")
tokens = extractor.get_variables(file_key="ABC123")
components = extractor.get_components(file_key="ABC123")
```

### Настройка Figma

1. Получите Access Token: https://www.figma.com/developers/api#access-tokens
2. Установите переменную окружения:
   ```bash
   export FIGMA_ACCESS_TOKEN="figd_your_token"
   ```

### Сравнение источников

| Аспект | Веб-сайт | Figma |
|--------|----------|-------|
| Авторизация | Не требуется | Требуется токен |
| Design Tokens | Из CSS | Из Variables |
| Компоненты | Из DOM | Из Components |
| Точность | Средняя | Высокая |

## 🔄 Workflow: SSOT → Storybook

Рекомендуемый процесс:

```
1. SSOT Generator → Анализ существующего продукта
        ↓
2. component-catalog.md → Каталог компонентов
        ↓
3. Storybook Stories → Документация компонентов
        ↓
4. Design System → Единый источник правды
```

### Пример процесса

```bash
# Шаг 1: Анализ продукта
python ssot_generator.py https://my-product.com

# Шаг 2: Создание каталога
# Используйте docs/ssot/my-product_com.md как референс

# Шаг 3: Создание Storybook
npx storybook@latest init

# Шаг 4: Создание stories по каталогу
# Начните с P0 компонентов (Button, Input, Card)
```

## 📖 Публикация Storybook

После создания Storybook его можно опубликовать для публичного доступа:

### Chromatic (Рекомендуется)

Chromatic — официальный хостинг от команды Storybook:

```bash
# Установка
npm install -D @chromatic-com/storybook

# Деплой
npx chromatic --project-token=YOUR_TOKEN
```

**Преимущества:**
- Бесплатно для open-source
- Автоматические визуальные тесты
- Review UI для команды

### GitHub Pages

```bash
# Установка
npm install -D gh-pages

# Деплой
npm run build-storybook && gh-pages -d storybook-static
```

### Vercel / Netlify

```bash
# Build
npm run build-storybook

# Деплой папки storybook-static
```

### Сравнение платформ

| Платформа | Цена | Visual Tests | CI/CD |
|-----------|------|--------------|-------|
| Chromatic | Бесплатно для OSS | ✅ | ✅ |
| GitHub Pages | Бесплатно | ❌ | ✅ |
| Vercel | Бесплатно | ❌ | ✅ |
| Netlify | Бесплатно | ❌ | ✅ |

## 🎨 Интеграция с AI

SSOT Generator отлично работает с AI-инструментами:

### С Claude Code / Cursor

```
User: Проанализируй docs/ssot/product.md и создай
      компонент Button на основе найденных токенов

AI: На основе анализа:
    - Primary color: #00ff88
    - Border radius: 8px
    - Font: Inter
    
    Создаю Button компонент...
```

### С ChatGPT

```
User: Вот SSOT документ моего продукта.
      Какие компоненты нужно создать первыми?

AI: Анализирую компоненты:
    P0 (критичные): Button, Input, Card
    P1 (важные): Modal, Badge
    P2 (второстепенные): Tooltip, Avatar
```

## 📊 Use Cases

### 1. Аудит существующего продукта
```bash
# Перед рефакторингом
python ssot_generator.py https://legacy-app.com
# → Понять, что существует
# → Спланировать миграцию
```

### 2. Анализ конкурентов
```bash
# Изучение конкурента
python ssot_generator.py https://competitor.com
# → Какие технологии используют
# → Какие UI паттерны
```

### 3. Документация для команды
```bash
# Для новых разработчиков
python ssot_generator.py https://internal-tool.company.com
# → Быстрый онбординг
# → Единый источник правды
```

### 4. Подготовка к редизайну
```bash
# Перед редизайном
python ssot_generator.py https://current-design.com
# → Зафиксировать текущее состояние
# → Сравнить с новым дизайном
```

### 5. Из Figma в код
```bash
# Извлечь дизайн-токены из Figma
python ssot_generator.py --figma FILE_KEY
# → Получить все токены
# → Создать CSS переменные
# → Сгенерировать Storybook stories
```

## ⚙️ Конфигурация

### Переменные окружения

```bash
# Для сайтов с авторизацией
export SSOT_COOKIES="session=abc123"

# Для прокси
export SSOT_PROXY="http://proxy:8080"

# Для Figma
export FIGMA_ACCESS_TOKEN="figd_your_token"
```

### Расширение функционала

Добавьте свои паттерны в `ssot_generator.py`:

```python
# Добавить новый tech stack
tech_signatures = {
    "MyFramework": [r'my-framework', r'data-my-'],
}

# Добавить новый тип компонентов
def _extract_custom_components(self, soup):
    custom = soup.find_all('div', class_='custom-widget')
    return custom
```

## 🤝 Вклад в проект

Приветствуются:
- Bug reports
- Feature requests
- Pull requests
- Документация и примеры

## 📝 Лицензия

MIT License - используйте свободно в коммерческих и личных проектах.

---

**Создано для ускорения разработки Design Systems и документации продуктов.**
