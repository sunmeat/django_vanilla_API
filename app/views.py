from datetime import datetime
from pickle import GET
from django.shortcuts import render
from django.http import HttpRequest
from django.http import JsonResponse
import requests
import time

# класичний vanilla Django підхід для API (без DRF, без async views)
# підійде для простих проєктів або для демонстрації базових принципів роботи з API, але для більш складних проєктів краще використовувати Django REST Framework (DRF) або FastAPI, які мають вбудовану підтримку API, серіалізації, аутентифікації, throttling і багато іншого

GITHUB_USER = "sunmeat"

HEADERS = {
    "Accept": "application/vnd.github.v3+json", # стандартний заголовок для GitHub API v3
    "User-Agent": "Django-GitHub-Demo",
    "Authorization": "token github_pat_11AB3FBJA0ginW50oP7GI6_Xs44zNx4JD9XZT6ZtPXUVSYgODRIfVxLALALA"
    # отримати свій персональний токен можна тут: https://github.com/settings/personal-access-tokens
    # токен треба винести в змінні середовища або файл конфігурації, але для простоти прикладу він тут прописаний прямо в коді (НЕ РЕКОМЕНДУЄТЬСЯ для реальних проєктів!!!)
    # наприклад, можна створити файл .env з рядком GITHUB_TOKEN=ваш_токен і завантажувати його через бібліотеку python-dotenv або os.environ.get('GITHUB_TOKEN')
}


def home(request):
    """Головна сторінка з асинхронним завантаженням даних"""
    return render(
        request,
        'app/profile.html', # все лягає на асинхронні запити з JavaScript, тому в шаблон можна передати лише базовий контекст
        {
            'title': 'GitHub API Demo',
            'year': datetime.now().year,
        }
    )


def github_demo(request): # тут ми робимо всі запити до GitHub API на сервері і передаємо всі дані в шаблон, але це повільно і погано для UX, тому краще використовувати асинхронні запити з JavaScript (як у функції home)
    """Завантажує всі дані з GitHub на сервері і передає в шаблон, АЛЕ це повільно і погано для UX!!!"""
    context = {
        'title': 'GitHub API Demo - sunmeat',
        'year': datetime.now().year,
    }
    
    try:
        # 1. інформація про користувача
        user_resp = get_github_data(f"https://api.github.com/users/{GITHUB_USER}")
        context['user'] = user_resp.json()

        # 2. репозиторії
        repos = []
        url = f"https://api.github.com/users/{GITHUB_USER}/repos"
        params = {'per_page': 30, 'sort': 'updated'}
        
        while url and len(repos) < 90:
            resp = get_github_data(url, params)
            repos.extend(resp.json())
            url, _ = parse_link_header(resp)
            params = None # після першого запиту params передаються в Link
        
        context['repositories'] = repos[:60]

        # 3. зірки
        starred = []
        url = f"https://api.github.com/users/{GITHUB_USER}/starred"
        params = {'per_page': 30}
        
        while url and len(starred) < 60:
            resp = get_github_data(url, params)
            starred.extend(resp.json())
            url, _ = parse_link_header(resp)
            params = None
        
        context['starred'] = starred[:30]

        # 4. гісти
        gists = []
        url = f"https://api.github.com/users/{GITHUB_USER}/gists"
        params = {'per_page': 30}
        
        while url and len(gists) < 60:
            resp = get_github_data(url, params)
            gists.extend(resp.json())
            url, _ = parse_link_header(resp)
            params = None
        
        context['gists'] = gists[:30]

    except Exception as e:
        context['error'] = str(e)

    return render(request, 'app/profile.html', context)


# ============ API-ендпоінти для асинхронного завантаження даних з JavaScript ============

def github_user_api(request):
    try:
        resp = get_github_data(f"https://api.github.com/users/{GITHUB_USER}")
        return JsonResponse(resp.json())
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


def github_repos_api(request):
    try:
        params = {'per_page': 14, 'sort': 'updated'} 
        resp = get_github_data(f"https://api.github.com/users/{GITHUB_USER}/repos", params)
        return JsonResponse(resp.json(), safe=False)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


def github_starred_api(request):
    try:
        params = {'per_page': 13}
        resp = get_github_data(f"https://api.github.com/users/{GITHUB_USER}/starred", params)
        return JsonResponse(resp.json(), safe=False)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


def github_gists_api(request):
    try:
        params = {'per_page': 15}
        resp = get_github_data(f"https://api.github.com/users/{GITHUB_USER}/gists", params)
        return JsonResponse(resp.json(), safe=False)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


def parse_link_header(response): # Link header - це стандартний спосіб GitHub API повідомляти про наявність наступної сторінки результатів
    # якщо наступна сторінка є, то в заголовку буде посилання з rel="next", якщо це остання сторінка, то такого посилання не буде
    # зазвичай Link header виглядає так: <https://api.github.com/user/123/repos?page=2>; rel="next", <https://api.github.com/user/123/repos?page=5>; rel="last"
    """Парсинг Link header для пагінації GitHub"""
    link_header = response.headers.get('Link')
    if not link_header:
        return None, None
    
    links = {}
    for link in link_header.split(','): # Link header може містити кілька посилань, розділених комами (наприклад, next, last, prev)
        parts = link.strip().split(';')
        url = parts[0].strip('<> ')
        rel = parts[1].strip().split('=')[1].strip('"')
        links[rel] = url
    return links.get('next'), links.get('last')


def get_github_data(url, params=None):
    """Допоміжна функція з обробкою Rate Limiting"""
    response = requests.get(url, headers=HEADERS, params=params, timeout=15)
    
    # Rate Limiting обробка, якщо залишилось менше 5 запитів або отримали 429 Too Many Requests, то чекаємо до скидання ліміту
    # без DRF доводиться робити це вручну: DRF має вбудовану підтримку throttling, яка автоматично обробляє Rate Limiting і повертає 429 статус при перевищенні ліміту
    remaining = int(response.headers.get('X-RateLimit-Remaining', 1))
    if response.status_code == 429 or remaining < 5:
        reset_time = int(response.headers.get('X-RateLimit-Reset', time.time() + 60))
        wait = reset_time - int(time.time()) + 2
        print(f"GitHub Rate Limit! Чекаємо {wait} секунд(и)...")
        time.sleep(wait)
        return get_github_data(url, params) # повторний запит
    
    response.raise_for_status()
    return response

# Основні переваги використання DRF

# Перевага                  Що дає

# Serializers               Автоматична валідація, форматування, вибір полів
# ViewSets + Routers        Значно менше коду (один клас замість 4 view)
# Browseable API            Красива веб-сторінка для тестування API (/github/repos/)
# Пагінація                 Вбудована підтримка (PageNumber, LimitOffset, Cursor)
# Throttle (Rate limiting)  Захист від зловживань
# Permissions               Легко обмежувати доступ
# Exception handling        Централізована обробка помилок
# Автогенерація документації Swagger / Redoc одним рядком