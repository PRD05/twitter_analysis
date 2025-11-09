"""
Webshare proxy service integration
"""
import requests
import logging
from decouple import config
from django.utils import timezone
from ..models import ProxyServer

logger = logging.getLogger(__name__)


class WebshareService:
    """Service for fetching and managing proxies from Webshare API"""
    
    API_BASE_URL = "https://proxy.webshare.io/api/v2"
    
    @staticmethod
    def get_api_token():
        """Get Webshare API token from environment"""
        return config('WEBSHARE_API_TOKEN', default='pi8z9bt9kam7an84rfd8ffuvc8l6r5hplh4deoh2')
    
    @staticmethod
    def fetch_proxies_from_webshare():
        """Fetch proxies from Webshare API and sync to database"""
        api_token = WebshareService.get_api_token()
        if not api_token:
            logger.warning("Webshare API token not configured. Set WEBSHARE_API_TOKEN in .env")
            return []
        
        try:
            headers = {
                'Authorization': f'Token {api_token}'
            }
            
            # Fetch proxy list - Webshare API requires 'mode' parameter
            response = requests.get(
                f'{WebshareService.API_BASE_URL}/proxy/list/',
                headers=headers,
                params={
                    'page': 1, 
                    'page_size': 100,
                    'mode': 'direct'  # Required parameter: 'direct' or 'backbone'
                }
            )
            
            if response.status_code != 200:
                logger.error(f"Failed to fetch proxies from Webshare: {response.status_code} - {response.text}")
                return []
            
            data = response.json()
            proxies = data.get('results', [])
            
            synced_proxies = []
            for proxy_data in proxies:
                try:
                    # Webshare proxy format
                    proxy = WebshareService._sync_proxy_to_db(proxy_data)
                    if proxy:
                        synced_proxies.append(proxy)
                except Exception as e:
                    logger.error(f"Error syncing proxy {proxy_data.get('proxy_address')}: {str(e)}")
                    continue
            
            logger.info(f"Successfully synced {len(synced_proxies)} proxies from Webshare")
            return synced_proxies
            
        except Exception as e:
            logger.error(f"Error fetching proxies from Webshare: {str(e)}")
            return []
    
    @staticmethod
    def _sync_proxy_to_db(proxy_data):
        """Sync a single proxy from Webshare API to database"""
        # Webshare proxy format: proxy_address, port, username, password, proxy_type
        proxy_address = proxy_data.get('proxy_address') or proxy_data.get('host')
        port = proxy_data.get('port')
        username = proxy_data.get('username')
        password = proxy_data.get('password')
        
        # Determine proxy type (Webshare typically provides HTTP/SOCKS5)
        proxy_type = proxy_data.get('proxy_type', 'http').lower()
        if proxy_type not in ['http', 'https', 'socks4', 'socks5']:
            proxy_type = 'http'  # Default to HTTP
        
        if not proxy_address or not port:
            logger.warning(f"Invalid proxy data: {proxy_data}")
            return None
        
        # Create or update proxy in database
        proxy, created = ProxyServer.objects.get_or_create(
            host=proxy_address,
            port=port,
            defaults={
                'proxy_type': proxy_type,
                'username': username,
                'password': password,
                'is_active': True
            }
        )
        
        if not created:
            # Update existing proxy
            proxy.proxy_type = proxy_type
            proxy.username = username
            proxy.password = password
            proxy.is_active = True
            proxy.save()
        
        return proxy
    
    @staticmethod
    def get_webshare_proxy():
        """Get a random proxy from Webshare (syncs first if needed)"""
        # Check if we have active proxies
        active_proxies = ProxyServer.objects.filter(is_active=True)
        
        if not active_proxies.exists():
            logger.info("No active proxies found. Fetching from Webshare...")
            WebshareService.fetch_proxies_from_webshare()
            active_proxies = ProxyServer.objects.filter(is_active=True)
        
        if not active_proxies.exists():
            logger.warning("No proxies available from Webshare")
            return None
        
        # Return a random active proxy
        import random
        proxies = list(active_proxies)
        return random.choice(proxies)
    
    @staticmethod
    def refresh_proxies():
        """Refresh proxy list from Webshare API"""
        logger.info("Refreshing proxies from Webshare...")
        return WebshareService.fetch_proxies_from_webshare()

