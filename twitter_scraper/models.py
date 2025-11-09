from django.db import models
from django.utils import timezone


class ProxyServer(models.Model):
    """Model to store proxy server configurations for IP rotation"""
    PROXY_TYPES = [
        ('http', 'HTTP'),
        ('https', 'HTTPS'),
        ('socks4', 'SOCKS4'),
        ('socks5', 'SOCKS5'),
    ]
    
    host = models.CharField(max_length=255)
    port = models.IntegerField()
    proxy_type = models.CharField(max_length=10, choices=PROXY_TYPES, default='http')
    username = models.CharField(max_length=255, blank=True, null=True)
    password = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    last_used = models.DateTimeField(null=True, blank=True)
    success_count = models.IntegerField(default=0)
    failure_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Proxy Server"
        verbose_name_plural = "Proxy Servers"
        ordering = ['-success_count', '-last_used']
    
    def __str__(self):
        return f"{self.proxy_type}://{self.host}:{self.port}"
    
    def get_proxy_string(self):
        """Returns proxy string in format required by Selenium"""
        if self.username and self.password:
            return f"{self.proxy_type}://{self.username}:{self.password}@{self.host}:{self.port}"
        return f"{self.proxy_type}://{self.host}:{self.port}"


class ScrapingSession(models.Model):
    """Model to track scraping sessions"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('logged_in', 'Logged In'),
        ('scraping', 'Scraping'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    session_id = models.CharField(max_length=255, unique=True)
    proxy = models.ForeignKey(ProxyServer, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    twitter_username = models.CharField(max_length=255, blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = "Scraping Session"
        verbose_name_plural = "Scraping Sessions"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Session {self.session_id} - {self.status}"


class ScrapedData(models.Model):
    """Model to store scraped Twitter data"""
    session = models.ForeignKey(ScrapingSession, on_delete=models.CASCADE, related_name='scraped_data')
    tweet_id = models.CharField(max_length=255, blank=True, null=True)
    username = models.CharField(max_length=255)
    content = models.TextField()
    timestamp = models.DateTimeField(null=True, blank=True)
    likes = models.IntegerField(default=0)
    retweets = models.IntegerField(default=0)
    replies = models.IntegerField(default=0)
    scraped_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Scraped Data"
        verbose_name_plural = "Scraped Data"
        ordering = ['-scraped_at']
        indexes = [
            models.Index(fields=['session', 'scraped_at']),
            models.Index(fields=['username', 'scraped_at']),
        ]
    
    def __str__(self):
        return f"Tweet from {self.username} - {self.scraped_at}"
