# Twitter Scraper Django App

A Django application for scraping Twitter data using Selenium with IP rotation and human-like behavior to avoid bot detection.

## Features

- **Twitter Login**: Automated login to Twitter using Selenium
- **Tweet Scraping**: Scrape tweets from Twitter profiles or home feed
- **IP Rotation**: Automatic proxy rotation to avoid rate limiting
- **Human-like Behavior**: Simulates human actions (random delays, mouse movements, typing patterns)
- **Session Management**: Track scraping sessions and store scraped data
- **RESTful API**: Easy-to-use API endpoints for all operations

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables:
```bash
# Copy the example .env file
cp .env.example .env

# Edit .env file with your PostgreSQL database settings
# Required variables:
# DB_ENGINE=django.db.backends.postgresql
# DB_NAME=your_database_name
# DB_USER=your_database_user
# DB_PASSWORD=your_database_password
# DB_HOST=localhost (or your database host)
# DB_PORT=5432 (default PostgreSQL port)
```

**Note**: The project is configured to use PostgreSQL by default. Make sure PostgreSQL is installed and running, and the database exists before running migrations.

3. Install ChromeDriver:
   - Download ChromeDriver from https://chromedriver.chromium.org/
   - Make sure it's in your PATH or install via package manager
   - Alternatively, use `webdriver-manager` (already in requirements)

4. Create PostgreSQL database (if not already created):
```bash
# Connect to PostgreSQL and create database
psql -U postgres
CREATE DATABASE twitter_analysis;
\q
```

5. Run migrations:
```bash
python manage.py migrate
```

6. Create a superuser (optional, for admin access):
```bash
python manage.py createsuperuser
```

## Configuration

### Adding Proxy Servers

You can add proxy servers in two ways:

1. **Via Django Admin**:
   - Go to `/admin/`
   - Navigate to "Proxy Servers"
   - Add new proxy entries

2. **Via Management Command**:
```bash
python manage.py add_proxy --host 127.0.0.1 --port 8080 --type http --username user --password pass
```

3. **Programmatically**:
```python
from twitter_scraper.models import ProxyServer

ProxyServer.objects.create(
    host='127.0.0.1',
    port=8080,
    proxy_type='http',
    username='user',
    password='pass',
    is_active=True
)
```

## API Endpoints

### 1. Login to Twitter

**POST** `/api/login/`

Request body:
```json
{
    "username": "your_twitter_username",
    "password": "your_password",
    "use_proxy": true,
    "headless": false
}
```

Response:
```json
{
    "success": true,
    "message": "Login successful",
    "session_id": "uuid-here",
    "proxy_used": "http://proxy:port"
}
```

### 2. Scrape Tweets

**POST** `/api/scrape/`

Request body:
```json
{
    "session_id": "uuid-from-login",
    "username": "optional_username_to_scrape",
    "max_tweets": 10,
    "use_proxy": true,
    "headless": false
}
```

Response:
```json
{
    "success": true,
    "message": "Scraped 10 tweets",
    "tweets": [
        {
            "username": "user123",
            "content": "Tweet content here...",
            "likes": 42,
            "retweets": 5
        }
    ],
    "count": 10
}
```

### 2b. Login and Scrape (Combined)

**POST** `/api/login-and-scrape/`

This endpoint combines login and scraping in a single operation, which is more practical for most use cases.

Request body:
```json
{
    "username": "your_twitter_username",
    "password": "your_password",
    "scrape_username": "optional_username_to_scrape",
    "max_tweets": 10,
    "use_proxy": true,
    "headless": false
}
```

Response:
```json
{
    "success": true,
    "message": "Login successful and scraped 10 tweets",
    "session_id": "uuid-here",
    "proxy_used": "http://proxy:port",
    "tweets": [
        {
            "username": "user123",
            "content": "Tweet content here...",
            "likes": 42,
            "retweets": 5
        }
    ],
    "count": 10
}
```

### 3. Get Session Status

**GET** `/api/session/<session_id>/`

Response:
```json
{
    "success": true,
    "session_id": "uuid-here",
    "status": "logged_in",
    "twitter_username": "username",
    "proxy": "http://proxy:port",
    "scraped_count": 10,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
}
```

### 4. Get Scraped Data

**GET** `/api/session/<session_id>/data/`

Response:
```json
{
    "success": true,
    "session_id": "uuid-here",
    "count": 10,
    "data": [
        {
            "id": 1,
            "username": "user123",
            "content": "Tweet content...",
            "likes": 42,
            "retweets": 5,
            "scraped_at": "2024-01-01T00:00:00Z"
        }
    ]
}
```

### 5. List Proxies

**GET** `/api/proxies/`

Response:
```json
{
    "success": true,
    "count": 5,
    "proxies": [
        {
            "id": 1,
            "host": "127.0.0.1",
            "port": 8080,
            "proxy_type": "http",
            "is_active": true,
            "success_count": 10,
            "failure_count": 2,
            "last_used": "2024-01-01T00:00:00Z"
        }
    ]
}
```

## Usage Example

### Option 1: Combined Login and Scrape (Recommended)

```python
import requests

# Login and scrape in one call
response = requests.post('http://localhost:8000/api/login-and-scrape/', json={
    'username': 'your_username',
    'password': 'your_password',
    'max_tweets': 20,
    'use_proxy': True
})

result = response.json()
if result['success']:
    tweets = result['tweets']
    session_id = result['session_id']
    print(f"Scraped {len(tweets)} tweets")
```

### Option 2: Separate Login and Scrape

```python
import requests

# 1. Login
login_response = requests.post('http://localhost:8000/api/login/', json={
    'username': 'your_username',
    'password': 'your_password',
    'use_proxy': True
})
session_id = login_response.json()['session_id']

# 2. Scrape tweets (Note: This requires maintaining session state)
# For now, use the combined endpoint instead
scrape_response = requests.post('http://localhost:8000/api/scrape/', json={
    'session_id': session_id,
    'max_tweets': 20
})
tweets = scrape_response.json()['tweets']

# 3. Get scraped data
data_response = requests.get(f'http://localhost:8000/api/session/{session_id}/data/')
all_data = data_response.json()['data']
```

## Human-like Behavior Features

The scraper implements several techniques to mimic human behavior:

1. **Random Delays**: Variable delays between actions (1-3 seconds)
2. **Human-like Typing**: Random delays between keystrokes (50-150ms)
3. **Mouse Movements**: Random mouse movements to simulate activity
4. **Scrolling**: Random scrolling to simulate reading
5. **Reading Simulation**: Pauses to simulate reading time
6. **Typing Mistakes**: Occasionally simulates typing mistakes and corrections

## IP Rotation

The proxy service automatically:
- Rotates between available proxies
- Tracks proxy success/failure rates
- Prefers proxies with higher success rates
- Automatically deactivates proxies with high failure rates (>50% after 10 uses)

## Anti-Detection Features

- Removes `webdriver` property from navigator object
- Uses realistic user agent strings
- Disables automation flags
- Configures Chrome to appear more human-like

## Important Notes

⚠️ **Legal and Ethical Considerations**:
- Ensure you comply with Twitter's Terms of Service
- Respect rate limits and don't overload Twitter's servers
- Use this tool responsibly and ethically
- Consider using Twitter's official API when possible

⚠️ **Security**:
- Never commit credentials to version control
- Store credentials securely (use environment variables)
- Consider using Django's secret key management

## Troubleshooting

1. **ChromeDriver not found**: Install ChromeDriver and ensure it's in your PATH
2. **Login fails**: Check credentials and ensure 2FA is disabled or handled
3. **No proxies available**: Add proxies using the management command or admin
4. **Scraping fails**: Check if session is logged in and Twitter hasn't changed their HTML structure

## Development

Run the development server:
```bash
python manage.py runserver
```

Access the admin panel:
```
http://localhost:8000/admin/
```

## License

This project is for educational purposes only. Use responsibly.

