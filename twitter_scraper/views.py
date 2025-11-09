"""
API views for Twitter scraping
"""
import json
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import ScrapingSession, ScrapedData, ProxyServer
from .services import SeleniumService, ProxyService
from .serializers import (
    LoginRequestSerializer, LoginResponseSerializer,
    ScrapeRequestSerializer, ScrapeResponseSerializer,
    LoginAndScrapeRequestSerializer, ScrapedDataSerializer,
    HashtagScrapeRequestSerializer, HashtagScrapeResponseSerializer, HashtagTweetDataSerializer
)
import logging

logger = logging.getLogger(__name__)


@swagger_auto_schema(
    method='post',
    request_body=LoginRequestSerializer,
    responses={
        200: LoginResponseSerializer,
        400: openapi.Response('Bad Request', examples={
            'application/json': {
                'success': False,
                'error': 'Username and password are required'
            }
        })
    },
    operation_description="Login to Twitter using Selenium. Returns a session_id that can be used for subsequent scraping operations.",
    tags=['Authentication']
)
@api_view(['POST'])
def login_to_twitter(request):
    """API endpoint to login to Twitter"""
    try:
        data = request.data if hasattr(request, 'data') else json.loads(request.body)
        username = data.get('username')
        password = data.get('password')
        email = data.get('email', '')
        mobile_number = data.get('mobile_number', '')
        use_proxy = data.get('use_proxy', True)
        headless = data.get('headless', False)
        
        if not username or not password:
            return Response({
                'success': False,
                'error': 'Username and password are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get proxy if requested
        proxy = None
        if use_proxy:
            proxy = ProxyService.get_random_proxy()
            if not proxy:
                logger.warning("No active proxies available, proceeding without proxy")
        
        # Initialize Selenium service first to get session_id
        selenium_service = SeleniumService(proxy=proxy, headless=headless, browser='firefox')
        
        # Create scraping session
        session = ScrapingSession.objects.create(
            session_id=selenium_service.session_id,
            proxy=proxy,
            status='pending',
            twitter_username=username
        )
        
        try:
            # Attempt login
            logger.info(f"Attempting login for username: {username}")
            success, message = selenium_service.login_to_twitter(
                username, 
                password, 
                email=email if email else None,
                mobile_number=mobile_number if mobile_number else None
            )
            
            if success:
                session.status = 'logged_in'
                ProxyService.mark_proxy_success(proxy) if proxy else None
                logger.info(f"Login successful for session: {session.session_id}")
                
                return Response({
                    'success': True,
                    'message': 'Login successful',
                    'session_id': session.session_id,
                    'proxy_used': proxy.get_proxy_string() if proxy else None
                }, status=status.HTTP_200_OK)
            else:
                session.status = 'failed'
                session.error_message = message
                ProxyService.mark_proxy_failure(proxy) if proxy else None
                logger.warning(f"Login failed for username: {username}, error: {message}")
                
                return Response({
                    'success': False,
                    'error': message,
                    'session_id': session.session_id
                }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            session.status = 'failed'
            session.error_message = str(e)
            ProxyService.mark_proxy_failure(proxy) if proxy else None
            logger.error(f"Login error: {str(e)}")
            
            return Response({
                'success': False,
                'error': f'Login failed: {str(e)}',
                'session_id': session.session_id
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        finally:
            selenium_service.close()
            session.save()
    
    except json.JSONDecodeError:
        return Response({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Response({
            'success': False,
            'error': f'Unexpected error: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@swagger_auto_schema(
    method='post',
    request_body=ScrapeRequestSerializer,
    responses={
        200: ScrapeResponseSerializer,
        400: openapi.Response('Bad Request', examples={
            'application/json': {
                'success': False,
                'error': 'Session must be logged in first'
            }
        }),
        404: openapi.Response('Not Found', examples={
            'application/json': {
                'success': False,
                'error': 'Session not found'
            }
        })
    },
    operation_description="Scrape tweets from Twitter. Requires a valid session_id from the login endpoint.",
    tags=['Scraping']
)
@api_view(['POST'])
def scrape_tweets(request):
    """API endpoint to scrape tweets"""
    try:
        data = request.data if hasattr(request, 'data') else json.loads(request.body)
        session_id = data.get('session_id')
        username = data.get('username')  # Optional: specific user to scrape
        max_tweets = data.get('max_tweets', 10)
        use_proxy = data.get('use_proxy', True)
        headless = data.get('headless', False)
        
        if not session_id:
            return Response({
                'success': False,
                'error': 'session_id is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get or create session
        try:
            session = ScrapingSession.objects.get(session_id=session_id)
        except ScrapingSession.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Session not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Get proxy
        proxy = session.proxy
        if use_proxy and not proxy:
            proxy = ProxyService.get_random_proxy()
            session.proxy = proxy
            session.save()
        
        # Initialize Selenium service with session_id
        selenium_service = SeleniumService(proxy=proxy, headless=headless, session_id=session_id, browser='firefox')
        
        try:
            # Check if session is logged in
            if session.status != 'logged_in':
                return Response({
                    'success': False,
                    'error': 'Session must be logged in first. Use /api/login/ endpoint to login before scraping.'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            session.status = 'scraping'
            session.save()
            
            # Scrape tweets
            success, result = selenium_service.scrape_tweets(username=username, max_tweets=max_tweets)
            
            if success:
                # Save scraped data
                for tweet_data in result:
                    ScrapedData.objects.create(
                        session=session,
                        username=tweet_data.get('username', ''),
                        content=tweet_data.get('content', ''),
                        likes=tweet_data.get('likes', 0),
                        retweets=tweet_data.get('retweets', 0),
                    )
                
                session.status = 'completed'
                session.completed_at = timezone.now()
                ProxyService.mark_proxy_success(proxy) if proxy else None
                
                return Response({
                    'success': True,
                    'message': f'Scraped {len(result)} tweets',
                    'tweets': result,
                    'count': len(result)
                })
            else:
                session.status = 'failed'
                session.error_message = result
                ProxyService.mark_proxy_failure(proxy) if proxy else None
                
                return Response({
                    'success': False,
                    'error': result
                }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            session.status = 'failed'
            session.error_message = str(e)
            ProxyService.mark_proxy_failure(proxy) if proxy else None
            logger.error(f"Scraping error: {str(e)}")
            
            return Response({
                'success': False,
                'error': f'Scraping failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        finally:
            selenium_service.close()
            session.save()
    
    except json.JSONDecodeError:
        return Response({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Response({
            'success': False,
            'error': f'Unexpected error: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@swagger_auto_schema(
    method='get',
    manual_parameters=[
        openapi.Parameter(
            'session_id',
            openapi.IN_PATH,
            description="Session ID from login operation",
            type=openapi.TYPE_STRING,
            required=True
        )
    ],
    responses={
        200: openapi.Response('Success', examples={
            'application/json': {
                'success': True,
                'session_id': 'uuid-here',
                'status': 'logged_in',
                'twitter_username': 'username',
                'proxy': 'http://proxy:port',
                'scraped_count': 10,
                'created_at': '2024-01-01T00:00:00Z',
                'updated_at': '2024-01-01T00:00:00Z'
            }
        }),
        404: openapi.Response('Not Found', examples={
            'application/json': {
                'success': False,
                'error': 'Session not found'
            }
        })
    },
    operation_description="Get the status and details of a scraping session.",
    tags=['Sessions']
)
@api_view(['GET'])
def get_session_status(request, session_id):
    """Get status of a scraping session"""
    try:
        session = ScrapingSession.objects.get(session_id=session_id)
        scraped_count = ScrapedData.objects.filter(session=session).count()
        
        return Response({
            'success': True,
            'session_id': session.session_id,
            'status': session.status,
            'twitter_username': session.twitter_username,
            'proxy': session.proxy.get_proxy_string() if session.proxy else None,
            'scraped_count': scraped_count,
            'created_at': session.created_at.isoformat(),
            'updated_at': session.updated_at.isoformat(),
            'error_message': session.error_message
        })
    except ScrapingSession.DoesNotExist:
        return Response({
            'success': False,
            'error': 'Session not found'
        }, status=status.HTTP_404_NOT_FOUND)


@swagger_auto_schema(
    method='get',
    manual_parameters=[
        openapi.Parameter(
            'session_id',
            openapi.IN_PATH,
            description="Session ID from login operation",
            type=openapi.TYPE_STRING,
            required=True
        )
    ],
    responses={
        200: openapi.Response('Success', examples={
            'application/json': {
                'success': True,
                'session_id': 'uuid-here',
                'count': 10,
                'data': [
                    {
                        'id': 1,
                        'username': 'user123',
                        'content': 'Tweet content...',
                        'likes': 42,
                        'retweets': 5,
                        'scraped_at': '2024-01-01T00:00:00Z'
                    }
                ]
            }
        }),
        404: openapi.Response('Not Found', examples={
            'application/json': {
                'success': False,
                'error': 'Session not found'
            }
        })
    },
    operation_description="Get all scraped tweet data for a specific session.",
    tags=['Sessions']
)
@api_view(['GET'])
def get_scraped_data(request, session_id):
    """Get scraped data for a session"""
    try:
        session = ScrapingSession.objects.get(session_id=session_id)
        scraped_data = ScrapedData.objects.filter(session=session).order_by('-scraped_at')
        
        data = [{
            'id': item.id,
            'username': item.username,
            'content': item.content,
            'likes': item.likes,
            'retweets': item.retweets,
            'scraped_at': item.scraped_at.isoformat()
        } for item in scraped_data]
        
        return Response({
            'success': True,
            'session_id': session_id,
            'count': len(data),
            'data': data
        })
    except ScrapingSession.DoesNotExist:
        return Response({
            'success': False,
            'error': 'Session not found'
        }, status=status.HTTP_404_NOT_FOUND)


@swagger_auto_schema(
    method='post',
    request_body=LoginAndScrapeRequestSerializer,
    responses={
        200: openapi.Response('Success', ScrapeResponseSerializer, examples={
            'application/json': {
                'success': True,
                'message': 'Login successful and scraped 10 tweets',
                'session_id': 'uuid-here',
                'proxy_used': 'http://proxy:port',
                'tweets': [
                    {
                        'username': 'user123',
                        'content': 'Tweet content...',
                        'likes': 42,
                        'retweets': 5
                    }
                ],
                'count': 10
            }
        }),
        400: openapi.Response('Bad Request', examples={
            'application/json': {
                'success': False,
                'error': 'Username and password are required'
            }
        })
    },
    operation_description="Combined endpoint to login to Twitter and scrape tweets in a single operation. This is the recommended approach for most use cases.",
    tags=['Scraping']
)
@api_view(['POST'])
def login_and_scrape(request):
    """Combined endpoint to login and scrape in one operation"""
    try:
        data = request.data if hasattr(request, 'data') else json.loads(request.body)
        username = data.get('username')
        password = data.get('password')
        email = data.get('email', '')
        mobile_number = data.get('mobile_number', '')
        scrape_username = data.get('scrape_username')  # Optional: specific user to scrape
        max_tweets = data.get('max_tweets', 10)
        use_proxy = data.get('use_proxy', True)
        headless = data.get('headless', False)
        
        if not username or not password:
            return Response({
                'success': False,
                'error': 'Username and password are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Get proxy if requested
        proxy = None
        if use_proxy:
            proxy = ProxyService.get_random_proxy()
            if not proxy:
                logger.warning("No active proxies available, proceeding without proxy")
        
        # Initialize Selenium service
        selenium_service = SeleniumService(proxy=proxy, headless=headless, browser='firefox')
        
        # Create scraping session
        session = ScrapingSession.objects.create(
            session_id=selenium_service.session_id,
            proxy=proxy,
            status='pending',
            twitter_username=username
        )
        
        try:
            # Login first
            success, message = selenium_service.login_to_twitter(
                username, 
                password,
                email=email if email else None,
                mobile_number=mobile_number if mobile_number else None
            )
            
            if not success:
                session.status = 'failed'
                session.error_message = message
                ProxyService.mark_proxy_failure(proxy) if proxy else None
                return Response({
                    'success': False,
                    'error': message,
                    'session_id': session.session_id
                }, status=status.HTTP_400_BAD_REQUEST)
            
            session.status = 'logged_in'
            ProxyService.mark_proxy_success(proxy) if proxy else None
            session.save()
            
            # Now scrape tweets
            session.status = 'scraping'
            session.save()
            
            success, result = selenium_service.scrape_tweets(username=scrape_username, max_tweets=max_tweets)
            
            if success:
                # Save scraped data
                for tweet_data in result:
                    ScrapedData.objects.create(
                        session=session,
                        username=tweet_data.get('username', ''),
                        content=tweet_data.get('content', ''),
                        likes=tweet_data.get('likes', 0),
                        retweets=tweet_data.get('retweets', 0),
                    )
                
                session.status = 'completed'
                session.completed_at = timezone.now()
                ProxyService.mark_proxy_success(proxy) if proxy else None
                
                return Response({
                    'success': True,
                    'message': f'Login successful and scraped {len(result)} tweets',
                    'session_id': session.session_id,
                    'proxy_used': proxy.get_proxy_string() if proxy else None,
                    'tweets': result,
                    'count': len(result)
                })
            else:
                session.status = 'failed'
                session.error_message = result
                ProxyService.mark_proxy_failure(proxy) if proxy else None
                
                return Response({
                    'success': False,
                    'error': f'Login successful but scraping failed: {result}',
                    'session_id': session.session_id
                }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            session.status = 'failed'
            session.error_message = str(e)
            ProxyService.mark_proxy_failure(proxy) if proxy else None
            logger.error(f"Error in login_and_scrape: {str(e)}")
            
            return Response({
                'success': False,
                'error': f'Operation failed: {str(e)}',
                'session_id': session.session_id
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        finally:
            selenium_service.close()
            session.save()
    
    except json.JSONDecodeError:
        return Response({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}")
        return Response({
            'success': False,
            'error': f'Unexpected error: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@swagger_auto_schema(
    method='post',
    request_body=HashtagScrapeRequestSerializer,
    responses={
        200: HashtagScrapeResponseSerializer,
        400: openapi.Response('Bad Request', examples={
            'application/json': {
                'success': False,
                'error': 'Hashtags are required'
            }
        })
    },
    operation_description="Scrape tweets by hashtag(s) from the last N hours. Focus on financial hashtags like #nifty50, #sensex, #intraday, #banknifty. No login required - scrapes directly from public Twitter search.",
    tags=['Scraping']
)
@api_view(['POST'])
def scrape_by_hashtag(request):
    """API endpoint to scrape tweets by hashtag(s) - no login required"""
    try:
        data = request.data if hasattr(request, 'data') else json.loads(request.body)
        hashtags = data.get('hashtags', [])
        max_tweets_per_hashtag = data.get('max_tweets_per_hashtag', 50)
        hours_back = data.get('hours_back', 48)
        use_proxy = data.get('use_proxy', True)
        headless = data.get('headless', False)
        
        if not hashtags:
            return Response({
                'success': False,
                'error': 'Hashtags are required. Provide a list of hashtags (e.g., ["nifty50", "sensex", "intraday", "banknifty"])'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Remove # if present and normalize
        hashtags = [h.replace('#', '') if h.startswith('#') else h for h in hashtags]
        
        # Get proxy if requested
        proxy = None
        if use_proxy:
            proxy = ProxyService.get_random_proxy()
            if not proxy:
                logger.warning("No active proxies available, proceeding without proxy")
        
        selenium_service = None
        
        try:
            # Create selenium service without login - direct scraping
            logger.info(f"Creating Selenium service for direct hashtag scraping (no login required)...")
            selenium_service = SeleniumService(proxy=proxy, headless=headless, browser='firefox')
            
            # Create driver
            if not selenium_service._create_driver():
                return Response({
                    'success': False,
                    'error': 'Failed to create browser driver'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # Scrape tweets by hashtag (method will handle navigation without login)
            logger.info(f"Scraping tweets for hashtags: {hashtags}")
            success, result = selenium_service.scrape_tweets_by_hashtag(
                hashtags=hashtags,
                max_tweets_per_hashtag=max_tweets_per_hashtag,
                hours_back=hours_back
            )
            
            if success:
                return Response({
                    'success': True,
                    'message': f'Scraped {len(result)} tweets from {len(hashtags)} hashtag(s)',
                    'tweets': result,
                    'count': len(result),
                    'hashtags_scraped': hashtags
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'success': False,
                    'error': result,
                    'hashtags_scraped': hashtags
                }, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            logger.error(f"Error in scrape_by_hashtag: {str(e)}", exc_info=True)
            return Response({
                'success': False,
                'error': f'Scraping failed: {str(e)}',
                'hashtags_scraped': hashtags
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        finally:
            if selenium_service:
                selenium_service.close()
    
    except json.JSONDecodeError:
        return Response({
            'success': False,
            'error': 'Invalid JSON data',
            'hashtags_scraped': []
        }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        logger.error(f"Unexpected error in scrape_by_hashtag: {str(e)}")
        return Response({
            'success': False,
            'error': f'Unexpected error: {str(e)}',
            'hashtags_scraped': []
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@swagger_auto_schema(
    method='get',
    responses={
        200: openapi.Response('Success', examples={
            'application/json': {
                'success': True,
                'count': 5,
                'proxies': [
                    {
                        'id': 1,
                        'host': '127.0.0.1',
                        'port': 8080,
                        'proxy_type': 'http',
                        'is_active': True,
                        'success_count': 10,
                        'failure_count': 2,
                        'last_used': '2024-01-01T00:00:00Z'
                    }
                ]
            }
        })
    },
    operation_description="List all configured proxy servers with their status and usage statistics.",
    tags=['Proxies']
)
@api_view(['GET'])
def list_proxies(request):
    """List all proxy servers"""
    proxies = ProxyServer.objects.all()
    data = [{
        'id': p.id,
        'host': p.host,
        'port': p.port,
        'proxy_type': p.proxy_type,
        'is_active': p.is_active,
        'success_count': p.success_count,
        'failure_count': p.failure_count,
        'last_used': p.last_used.isoformat() if p.last_used else None
    } for p in proxies]
    
    return Response({
        'success': True,
        'count': len(data),
        'proxies': data
    })
