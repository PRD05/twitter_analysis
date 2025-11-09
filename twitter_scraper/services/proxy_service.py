"""
Proxy service for IP rotation with Webshare integration
"""
import random
import logging
from django.utils import timezone
from ..models import ProxyServer

logger = logging.getLogger(__name__)


class ProxyService:
    """Service for managing proxy rotation with Webshare support"""
    
    @staticmethod
    def get_random_proxy(use_webshare=True):
        """Get a random active proxy, optionally from Webshare
        
        Args:
            use_webshare: If True, try to get proxy from Webshare first (default: True)
        """
        # Try Webshare first if enabled
        if use_webshare:
            try:
                from .webshare_service import WebshareService
                webshare_proxy = WebshareService.get_webshare_proxy()
                if webshare_proxy:
                    logger.info(f"Using Webshare proxy: {webshare_proxy.get_proxy_string()}")
                    return webshare_proxy
            except Exception as e:
                logger.warning(f"Failed to get Webshare proxy: {str(e)}. Falling back to database proxies...")
        
        # Fallback to database proxies
        active_proxies = ProxyServer.objects.filter(is_active=True)
        if not active_proxies.exists():
            return None
        
        # Prefer proxies with higher success rate
        proxies = list(active_proxies)
        # Weight by success count (simple weighted random)
        weights = [p.success_count + 1 for p in proxies]
        return random.choices(proxies, weights=weights, k=1)[0]
    
    @staticmethod
    def get_next_proxy(current_proxy=None):
        """Get next proxy in rotation, avoiding the current one"""
        active_proxies = ProxyServer.objects.filter(is_active=True)
        
        if current_proxy:
            active_proxies = active_proxies.exclude(id=current_proxy.id)
        
        if not active_proxies.exists():
            # If no other proxies, return current or None
            return current_proxy if current_proxy else None
        
        proxies = list(active_proxies)
        weights = [p.success_count + 1 for p in proxies]
        return random.choices(proxies, weights=weights, k=1)[0]
    
    @staticmethod
    def mark_proxy_success(proxy):
        """Mark proxy as successfully used"""
        if proxy:
            proxy.success_count += 1
            proxy.last_used = timezone.now()
            proxy.save(update_fields=['success_count', 'last_used'])
    
    @staticmethod
    def mark_proxy_failure(proxy):
        """Mark proxy as failed"""
        if proxy:
            proxy.failure_count += 1
            proxy.last_used = timezone.now()
            
            # Deactivate proxy if failure rate is too high
            total_uses = proxy.success_count + proxy.failure_count
            if total_uses > 10 and proxy.failure_count / total_uses > 0.5:
                proxy.is_active = False
            
            proxy.save(update_fields=['failure_count', 'last_used', 'is_active'])
    
    @staticmethod
    def get_proxy_options(proxy):
        """Get proxy options for Selenium Chrome options"""
        if not proxy:
            return {}
        
        proxy_string = proxy.get_proxy_string()
        return {
            'proxy': {
                'httpProxy': proxy_string if proxy.proxy_type in ['http', 'https'] else None,
                'sslProxy': proxy_string if proxy.proxy_type == 'https' else None,
                'proxyType': proxy.proxy_type.upper() if proxy.proxy_type in ['socks4', 'socks5'] else 'MANUAL',
            }
        }

