"""
Management command to add proxy servers
Usage: python manage.py add_proxy --host 127.0.0.1 --port 8080 --type http --username user --password pass
"""
from django.core.management.base import BaseCommand
from twitter_scraper.models import ProxyServer


class Command(BaseCommand):
    help = 'Add a proxy server to the database'

    def add_arguments(self, parser):
        parser.add_argument('--host', type=str, required=True, help='Proxy host')
        parser.add_argument('--port', type=int, required=True, help='Proxy port')
        parser.add_argument('--type', type=str, choices=['http', 'https', 'socks4', 'socks5'], 
                          default='http', help='Proxy type')
        parser.add_argument('--username', type=str, default=None, help='Proxy username (optional)')
        parser.add_argument('--password', type=str, default=None, help='Proxy password (optional)')

    def handle(self, *args, **options):
        host = options['host']
        port = options['port']
        proxy_type = options['type']
        username = options.get('username')
        password = options.get('password')
        
        proxy, created = ProxyServer.objects.get_or_create(
            host=host,
            port=port,
            proxy_type=proxy_type,
            defaults={
                'username': username,
                'password': password,
                'is_active': True
            }
        )
        
        if created:
            self.stdout.write(
                self.style.SUCCESS(f'Successfully created proxy: {proxy.get_proxy_string()}')
            )
        else:
            # Update existing proxy
            proxy.username = username
            proxy.password = password
            proxy.is_active = True
            proxy.save()
            self.stdout.write(
                self.style.SUCCESS(f'Updated existing proxy: {proxy.get_proxy_string()}')
            )

