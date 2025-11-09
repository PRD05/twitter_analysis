"""
URL configuration for twitter_scraper app
"""
from django.urls import path
from . import views

app_name = 'twitter_scraper'

urlpatterns = [
    path('api/login/', views.login_to_twitter, name='login'),
    path('api/scrape/', views.scrape_tweets, name='scrape'),
    path('api/login-and-scrape/', views.login_and_scrape, name='login_and_scrape'),
    path('api/scrape-hashtags/', views.scrape_by_hashtag, name='scrape_by_hashtag'),
    path('api/session/<str:session_id>/', views.get_session_status, name='session_status'),
    path('api/session/<str:session_id>/data/', views.get_scraped_data, name='scraped_data'),
    path('api/proxies/', views.list_proxies, name='list_proxies'),
]

