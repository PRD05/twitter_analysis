from django.contrib import admin
from .models import ProxyServer, ScrapingSession, ScrapedData


@admin.register(ProxyServer)
class ProxyServerAdmin(admin.ModelAdmin):
    list_display = ['host', 'port', 'proxy_type', 'is_active', 'success_count', 'failure_count', 'last_used', 'created_at']
    list_filter = ['is_active', 'proxy_type', 'created_at']
    search_fields = ['host', 'port']
    readonly_fields = ['success_count', 'failure_count', 'last_used', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Connection Details', {
            'fields': ('host', 'port', 'proxy_type', 'username', 'password')
        }),
        ('Status', {
            'fields': ('is_active', 'success_count', 'failure_count', 'last_used')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(ScrapingSession)
class ScrapingSessionAdmin(admin.ModelAdmin):
    list_display = ['session_id', 'status', 'twitter_username', 'proxy', 'created_at', 'completed_at']
    list_filter = ['status', 'created_at', 'completed_at']
    search_fields = ['session_id', 'twitter_username']
    readonly_fields = ['session_id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Session Info', {
            'fields': ('session_id', 'status', 'twitter_username', 'proxy')
        }),
        ('Status', {
            'fields': ('error_message', 'created_at', 'updated_at', 'completed_at')
        }),
    )


@admin.register(ScrapedData)
class ScrapedDataAdmin(admin.ModelAdmin):
    list_display = ['username', 'content_preview', 'likes', 'retweets', 'session', 'scraped_at']
    list_filter = ['scraped_at', 'session']
    search_fields = ['username', 'content', 'tweet_id']
    readonly_fields = ['scraped_at']
    
    def content_preview(self, obj):
        return obj.content[:100] + '...' if len(obj.content) > 100 else obj.content
    content_preview.short_description = 'Content'
