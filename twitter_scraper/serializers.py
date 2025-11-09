"""
Serializers for Twitter Scraper API
"""
from rest_framework import serializers
from .models import ProxyServer, ScrapingSession, ScrapedData


class ProxyServerSerializer(serializers.ModelSerializer):
    """Serializer for ProxyServer model"""
    proxy_string = serializers.SerializerMethodField()
    
    class Meta:
        model = ProxyServer
        fields = [
            'id', 'host', 'port', 'proxy_type', 'username', 
            'is_active', 'last_used', 'success_count', 
            'failure_count', 'created_at', 'updated_at', 'proxy_string'
        ]
        read_only_fields = [
            'id', 'last_used', 'success_count', 'failure_count', 
            'created_at', 'updated_at', 'proxy_string'
        ]
    
    def get_proxy_string(self, obj):
        """Return formatted proxy string"""
        return obj.get_proxy_string()


class ScrapingSessionSerializer(serializers.ModelSerializer):
    """Serializer for ScrapingSession model"""
    proxy = ProxyServerSerializer(read_only=True)
    proxy_id = serializers.PrimaryKeyRelatedField(
        queryset=ProxyServer.objects.all(),
        source='proxy',
        write_only=True,
        required=False,
        allow_null=True
    )
    scraped_count = serializers.SerializerMethodField()
    
    class Meta:
        model = ScrapingSession
        fields = [
            'id', 'session_id', 'proxy', 'proxy_id', 'status',
            'twitter_username', 'error_message', 'created_at',
            'updated_at', 'completed_at', 'scraped_count'
        ]
        read_only_fields = [
            'id', 'session_id', 'status', 'error_message',
            'created_at', 'updated_at', 'completed_at', 'scraped_count'
        ]
    
    def get_scraped_count(self, obj):
        """Return count of scraped data for this session"""
        return obj.scraped_data.count()


class ScrapedDataSerializer(serializers.ModelSerializer):
    """Serializer for ScrapedData model"""
    session = ScrapingSessionSerializer(read_only=True)
    session_id = serializers.PrimaryKeyRelatedField(
        queryset=ScrapingSession.objects.all(),
        source='session',
        write_only=True
    )
    
    class Meta:
        model = ScrapedData
        fields = [
            'id', 'session', 'session_id', 'tweet_id', 'username',
            'content', 'timestamp', 'likes', 'retweets', 'replies',
            'scraped_at'
        ]
        read_only_fields = [
            'id', 'timestamp', 'scraped_at'
        ]


# Request/Response serializers for API endpoints
class LoginRequestSerializer(serializers.Serializer):
    """Serializer for login request"""
    username = serializers.CharField(required=True, help_text="Twitter username")
    password = serializers.CharField(required=True, write_only=True, help_text="Twitter password")
    email = serializers.EmailField(required=False, allow_blank=True, help_text="Email address for verification (if Twitter asks)")
    mobile_number = serializers.CharField(required=False, allow_blank=True, max_length=20, help_text="Mobile number for verification (if Twitter asks)")
    use_proxy = serializers.BooleanField(default=True, help_text="Whether to use proxy")
    headless = serializers.BooleanField(default=False, help_text="Run browser in headless mode")


class ScrapeRequestSerializer(serializers.Serializer):
    """Serializer for scrape request"""
    session_id = serializers.CharField(required=True, help_text="Session ID from login")
    username = serializers.CharField(required=False, allow_blank=True, help_text="Optional: specific username to scrape")
    max_tweets = serializers.IntegerField(default=10, min_value=1, max_value=100, help_text="Maximum number of tweets to scrape")
    use_proxy = serializers.BooleanField(default=True, help_text="Whether to use proxy")
    headless = serializers.BooleanField(default=False, help_text="Run browser in headless mode")


class LoginAndScrapeRequestSerializer(serializers.Serializer):
    """Serializer for combined login and scrape request"""
    username = serializers.CharField(required=True, help_text="Twitter username")
    password = serializers.CharField(required=True, write_only=True, help_text="Twitter password")
    email = serializers.EmailField(required=False, allow_blank=True, help_text="Email address for verification (if Twitter asks)")
    mobile_number = serializers.CharField(required=False, allow_blank=True, max_length=20, help_text="Mobile number for verification (if Twitter asks)")
    scrape_username = serializers.CharField(required=False, allow_blank=True, help_text="Optional: specific username to scrape")
    max_tweets = serializers.IntegerField(default=10, min_value=1, max_value=100, help_text="Maximum number of tweets to scrape")
    use_proxy = serializers.BooleanField(default=True, help_text="Whether to use proxy")
    headless = serializers.BooleanField(default=False, help_text="Run browser in headless mode")


class TweetDataSerializer(serializers.Serializer):
    """Serializer for scraped tweet data"""
    username = serializers.CharField(help_text="Twitter username")
    content = serializers.CharField(help_text="Tweet content")
    likes = serializers.IntegerField(help_text="Number of likes")
    retweets = serializers.IntegerField(help_text="Number of retweets")


class LoginResponseSerializer(serializers.Serializer):
    """Serializer for login response"""
    success = serializers.BooleanField()
    message = serializers.CharField()
    session_id = serializers.CharField()
    proxy_used = serializers.CharField(allow_null=True)


class ScrapeResponseSerializer(serializers.Serializer):
    """Serializer for scrape response"""
    success = serializers.BooleanField()
    message = serializers.CharField()
    tweets = TweetDataSerializer(many=True)
    count = serializers.IntegerField()


class HashtagScrapeRequestSerializer(serializers.Serializer):
    """Serializer for hashtag scrape request - no login required"""
    hashtags = serializers.ListField(
        child=serializers.CharField(),
        help_text="List of hashtags to scrape (e.g., ['nifty50', 'sensex', 'intraday', 'banknifty']). Can include or exclude # symbol."
    )
    max_tweets_per_hashtag = serializers.IntegerField(default=50, min_value=1, max_value=200, help_text="Maximum tweets to scrape per hashtag")
    hours_back = serializers.IntegerField(default=48, min_value=1, max_value=168, help_text="Number of hours to look back (default 48)")
    use_proxy = serializers.BooleanField(default=True, help_text="Whether to use proxy")
    headless = serializers.BooleanField(default=False, help_text="Run browser in headless mode")


class HashtagTweetDataSerializer(serializers.Serializer):
    """Serializer for hashtag tweet data"""
    username = serializers.CharField(help_text="Twitter username")
    content = serializers.CharField(help_text="Tweet content")
    hashtag = serializers.CharField(help_text="Hashtag this tweet belongs to")
    tweet_id = serializers.CharField(allow_null=True, help_text="Tweet ID")
    timestamp = serializers.DateTimeField(allow_null=True, help_text="Tweet timestamp")
    likes = serializers.IntegerField(help_text="Number of likes")
    retweets = serializers.IntegerField(help_text="Number of retweets")
    replies = serializers.IntegerField(help_text="Number of replies")


class HashtagScrapeResponseSerializer(serializers.Serializer):
    """Serializer for hashtag scrape response"""
    success = serializers.BooleanField()
    message = serializers.CharField()
    tweets = HashtagTweetDataSerializer(many=True)
    count = serializers.IntegerField()
    hashtags_scraped = serializers.ListField(child=serializers.CharField(), help_text="List of hashtags that were scraped")

