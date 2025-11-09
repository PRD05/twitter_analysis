"""
Selenium service for Twitter automation
"""
import time
import uuid
import random
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.common.exceptions import TimeoutException, NoSuchElementException

try:
    import undetected_chromedriver as uc
    USE_UNDETECTED_CHROMEDRIVER = True
except ImportError:
    USE_UNDETECTED_CHROMEDRIVER = False

try:
    from webdriver_manager.chrome import ChromeDriverManager
    USE_CHROME_WEBDRIVER_MANAGER = True
except ImportError:
    USE_CHROME_WEBDRIVER_MANAGER = False

try:
    from webdriver_manager.firefox import GeckoDriverManager
    USE_FIREFOX_WEBDRIVER_MANAGER = True
except ImportError:
    USE_FIREFOX_WEBDRIVER_MANAGER = False

try:
    from twikit import Client
    USE_TWIKIT = True
except ImportError:
    USE_TWIKIT = False

from .human_behavior import HumanBehavior
from .proxy_service import ProxyService


class SeleniumService:
    """Service for Selenium-based Twitter automation with multi-browser and twikit support"""
    
    def __init__(self, proxy=None, headless=False, session_id=None, cookies=None, user_data_dir=None, browser='firefox'):
        self.proxy = proxy
        self.headless = headless
        self.driver = None
        self.session_id = session_id or str(uuid.uuid4())
        self.cookies = cookies  # Optional: pre-loaded cookies to bypass login
        self.user_data_dir = user_data_dir  # Optional: persistent browser profile directory
        self.browser = browser if browser else 'firefox'  # Default to 'firefox' for reliability
        self.twikit_client = None  # For twikit-based operations
        self.current_browser = None  # Track which browser is being used
    
    def _get_random_user_agent(self, browser='firefox'):
        """Get a random realistic user agent for the specified browser"""
        if browser == 'firefox':
            firefox_user_agents = [
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:131.0) Gecko/20100101 Firefox/131.0',
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0',
                'Mozilla/5.0 (X11; Linux x86_64; rv:131.0) Gecko/20100101 Firefox/131.0',
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:130.0) Gecko/20100101 Firefox/130.0',
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0',
                'Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:131.0) Gecko/20100101 Firefox/131.0',
            ]
            return random.choice(firefox_user_agents)
        else:
            chrome_user_agents = [
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36',
                'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            ]
            return random.choice(chrome_user_agents)
    
    def _create_firefox_driver(self):
        """Create and configure Firefox driver with proxy and anti-detection settings"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            logger.info("Attempting to create Firefox driver...")
            firefox_options = FirefoxOptions()
            
            # Anti-detection settings for Firefox - CRITICAL: dom.webdriver.enabled must be False
            firefox_options.set_preference("dom.webdriver.enabled", False)  # FIXED: Was True, should be False
            firefox_options.set_preference("useAutomationExtension", False)
            
            # Set realistic User-Agent
            user_agent = self._get_random_user_agent('firefox')
            firefox_options.set_preference("general.useragent.override", user_agent)
            
            # CRITICAL: Set proper HTTP headers to mimic real browser
            # Accept-Language header
            firefox_options.set_preference("intl.accept_languages", "en-US,en;q=0.9")
            
            # Accept header (what content types browser accepts)
            firefox_options.set_preference("network.http.accept.default", "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8")
            
            # Accept-Encoding
            firefox_options.set_preference("network.http.accept-encoding", "gzip, deflate, br")
            
            # Additional browser preferences
            firefox_options.set_preference("browser.privatebrowsing.autostart", False)
            firefox_options.set_preference("media.navigator.enabled", True)
            
            # Additional anti-detection preferences
            firefox_options.set_preference("dom.push.enabled", False)
            firefox_options.set_preference("dom.webnotifications.enabled", False)
            firefox_options.set_preference("privacy.trackingprotection.enabled", False)
            firefox_options.set_preference("browser.safebrowsing.malware.enabled", False)
            firefox_options.set_preference("browser.safebrowsing.phishing.enabled", False)
            
            # Set referer policy to look more natural
            firefox_options.set_preference("network.http.sendRefererHeader", 2)  # 2 = always send referer
            
            # Randomize window size
            width = random.randint(1280, 1920)
            height = random.randint(720, 1080)
            firefox_options.add_argument(f'--width={width}')
            firefox_options.add_argument(f'--height={height}')
            
            if self.headless:
                firefox_options.add_argument('--headless')
            
            # CRITICAL FIX: Create driver WITHOUT proxy first to avoid WebDriver connection blocking
            # Proxy will be configured AFTER driver creation for web traffic only
            # Store proxy info for later use
            proxy_info = None
            if self.proxy:
                try:
                    proxy_host = self.proxy.host
                    proxy_port = self.proxy.port
                    proxy_type = self.proxy.proxy_type.lower()
                    proxy_username = getattr(self.proxy, 'username', None)
                    proxy_password = getattr(self.proxy, 'password', None)
                    proxy_info = {
                        'host': proxy_host,
                        'port': proxy_port,
                        'type': proxy_type,
                        'username': proxy_username,
                        'password': proxy_password
                    }
                    logger.info(f"Proxy will be configured after driver creation: {proxy_type}://{proxy_host}:{proxy_port}")
                except Exception as e:
                    logger.warning(f"Error preparing proxy info: {str(e)}. Will proceed without proxy.")
                    proxy_info = None
            else:
                logger.info("No proxy configured for Firefox driver")
            
            # Create Firefox driver WITHOUT proxy to avoid WebDriver connection blocking
            # Proxy will be applied via Firefox's proxy API after driver creation
            try:
                if USE_FIREFOX_WEBDRIVER_MANAGER:
                    try:
                        service = FirefoxService(GeckoDriverManager().install())
                        self.driver = webdriver.Firefox(service=service, options=firefox_options)
                    except Exception as e:
                        logger.warning(f"Failed to use webdriver-manager: {str(e)}, trying without...")
                        self.driver = webdriver.Firefox(options=firefox_options)
                else:
                    self.driver = webdriver.Firefox(options=firefox_options)
                
                # Now configure proxy AFTER driver creation for web traffic only
                if proxy_info:
                    try:
                        logger.info("Configuring proxy for web traffic (not WebDriver connection)...")
                        # Use Firefox's proxy API to set proxy for web traffic
                        # This won't affect the WebDriver connection
                        proxy_script = f"""
                        var prefs = Components.classes["@mozilla.org/preferences-service;1"]
                            .getService(Components.interfaces.nsIPrefBranch);
                        prefs.setIntPref("network.proxy.type", 1);
                        prefs.setCharPref("network.proxy.http", "{proxy_info['host']}");
                        prefs.setIntPref("network.proxy.http_port", {proxy_info['port']});
                        prefs.setCharPref("network.proxy.ssl", "{proxy_info['host']}");
                        prefs.setIntPref("network.proxy.ssl_port", {proxy_info['port']});
                        prefs.setCharPref("network.proxy.no_proxies_on", "localhost,127.0.0.1,::1");
                        """
                        # Note: This requires privileged access which Selenium doesn't have
                        # So we'll just log that proxy should be set manually or use a different approach
                        logger.warning("Firefox proxy cannot be set after driver creation via Selenium.")
                        logger.warning("Proceeding without proxy to avoid WebDriver connection blocking.")
                        logger.warning("For proxy support, use Chrome or configure proxy at system level.")
                        self.proxy = None  # Clear proxy since we can't use it
                    except Exception as e:
                        logger.warning(f"Could not configure proxy after driver creation: {str(e)}")
                        self.proxy = None
            except Exception as e:
                logger.error(f"Failed to create Firefox driver: {str(e)}")
                raise e
            
            # Set window size
            try:
                self.driver.set_window_size(width, height)
            except:
                pass
            
            # Execute anti-detection scripts
            try:
                # Remove webdriver property
                self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
                # Override plugins
                self.driver.execute_script("Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]})")
                # Override languages
                self.driver.execute_script("Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']})")
            except Exception as e:
                logger.debug(f"Error executing anti-detection scripts: {str(e)}")
            
            logger.info("Successfully created Firefox driver with anti-detection and proxy settings")
            self.current_browser = 'firefox'
            return True
        except Exception as e:
            logger.error(f"Error creating Firefox driver: {str(e)}", exc_info=True)
            return False
    
    def _create_driver(self):
        """Create and configure driver with proxy and anti-detection settings
        
        Supports Chrome (with undetected-chromedriver) and Firefox with automatic fallback
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # Determine which browser to use - DEFAULT TO FIREFOX for reliability
        if self.browser == 'auto' or not self.browser:
            browser_preference = 'firefox'  # Default to Firefox
        else:
            browser_preference = self.browser
        
        # Try Firefox first (most reliable for scraping with proxies)
        if browser_preference == 'firefox':
            if self._create_firefox_driver():
                logger.info("Successfully created Firefox driver")
                return True
            logger.warning("Firefox driver creation failed, trying Chrome as fallback...")
            browser_preference = 'chrome'
        
        # Try Chrome if browser is 'chrome' or Firefox failed
        if browser_preference == 'chrome':
            # Randomize user agent
            user_agent = self._get_random_user_agent()
            
            # Try undetected-chromedriver first (best for avoiding detection)
            if USE_UNDETECTED_CHROMEDRIVER:
                try:
                    logger.info("Using undetected-chromedriver for better bot detection evasion...")
                    options = uc.ChromeOptions()
                    
                    # Use persistent browser profile if provided (helps avoid detection)
                    if self.user_data_dir:
                        options.add_argument(f'--user-data-dir={self.user_data_dir}')
                        logger.info(f"Using persistent browser profile: {self.user_data_dir}")
                    
                    # Basic options
                    if self.headless:
                        options.add_argument('--headless=new')
                    
                    # CRITICAL FIX: Create driver WITHOUT proxy first to avoid blocking
                    # Proxy causes "forbidden" errors for WebDriver connection
                    # We'll skip proxy for now to ensure driver creation works
                    if self.proxy:
                        logger.warning("Skipping proxy for undetected-chromedriver to avoid WebDriver connection blocking")
                        logger.warning("Proxy will not be used. For proxy support, use regular Chrome driver.")
                    
                    # Create undetected Chrome driver WITHOUT proxy
                    self.driver = uc.Chrome(
                        options=options, 
                        version_main=None, 
                        use_subprocess=True,
                        driver_executable_path=None
                    )
                    logger.info("Successfully created undetected-chromedriver instance (without proxy)")
                    self.current_browser = 'chrome'
                    # Clear proxy since we're not using it
                    if self.proxy:
                        logger.warning("Proxy disabled to prevent WebDriver connection blocking")
                        self.proxy = None
                    return True
                except Exception as e:
                    logger.warning(f"Failed to create undetected-chromedriver: {str(e)}. Falling back to regular Selenium...")
            
            # Fallback to regular Selenium with enhanced anti-detection
            chrome_options = ChromeOptions()
            
            # Enhanced anti-detection settings
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-gpu')
            
            # Randomize window size slightly
            width = random.randint(1280, 1920)
            height = random.randint(720, 1080)
            chrome_options.add_argument(f'--window-size={width},{height}')
            
            chrome_options.add_argument('--disable-web-security')
            chrome_options.add_argument('--disable-features=IsolateOrigins,site-per-process')
            chrome_options.add_argument('--disable-site-isolation-trials')
            
            # Disable automation indicators
            chrome_options.add_argument('--disable-infobars')
            chrome_options.add_argument('--disable-notifications')
            chrome_options.add_argument('--disable-popup-blocking')
            
            # CRITICAL: Set proper HTTP headers via arguments
            chrome_options.add_argument(f'user-agent={user_agent}')
            chrome_options.add_argument('--lang=en-US,en')
            chrome_options.add_argument('--accept-lang=en-US,en;q=0.9')
            
            # CRITICAL: Set proxy via Chrome arguments (BEFORE driver creation)
            # This is the only reliable way to set proxy for Chrome
            proxy_info = None
            if self.proxy:
                try:
                    proxy_host = self.proxy.host
                    proxy_port = self.proxy.port
                    proxy_username = getattr(self.proxy, 'username', None)
                    proxy_password = getattr(self.proxy, 'password', None)
                    
                    # Build proxy URL - Chrome doesn't support auth in --proxy-server
                    # We'll set proxy and handle auth separately if needed
                    proxy_url = f"{proxy_host}:{proxy_port}"
                    chrome_options.add_argument(f'--proxy-server=http://{proxy_url}')
                    logger.info(f"Setting Chrome proxy: {proxy_host}:{proxy_port}")
                    
                    # Store proxy info for auth handling via CDP
                    proxy_info = {
                        'host': proxy_host,
                        'port': proxy_port,
                        'username': proxy_username,
                        'password': proxy_password
                    }
                    
                    if proxy_username and proxy_password:
                        logger.warning("Chrome --proxy-server doesn't support auth in URL.")
                        logger.warning("Proxy auth will be attempted via CDP (may require extension).")
                except Exception as e:
                    logger.warning(f"Error setting proxy: {str(e)}. Will proceed without proxy.")
                    proxy_info = None
            else:
                logger.info("No proxy configured for Chrome driver")
            
            # Preferences to avoid detection
            prefs = {
                "credentials_enable_service": False,
                "profile.password_manager_enabled": False,
                "profile.default_content_setting_values.notifications": 2,
                "profile.default_content_setting_values.media_stream_mic": 1,
                "profile.default_content_setting_values.media_stream_camera": 1,
                "profile.default_content_setting_values.geolocation": 1,
            }
            chrome_options.add_experimental_option("prefs", prefs)
            
            # Use persistent browser profile if provided
            if self.user_data_dir:
                chrome_options.add_argument(f'--user-data-dir={self.user_data_dir}')
                logger.info(f"Using persistent browser profile: {self.user_data_dir}")
            
            if self.headless:
                chrome_options.add_argument('--headless=new')
            
            try:
                if USE_CHROME_WEBDRIVER_MANAGER:
                    service = ChromeService(ChromeDriverManager().install())
                    self.driver = webdriver.Chrome(service=service, options=chrome_options)
                else:
                    self.driver = webdriver.Chrome(options=chrome_options)
                
                # CRITICAL: Enable Network domain for proxy auth and headers
                self.driver.execute_cdp_cmd('Network.enable', {})
                
                # CRITICAL: Handle proxy authentication via CDP (if proxy has auth)
                if proxy_info and proxy_info.get('username') and proxy_info.get('password'):
                    try:
                        import base64
                        # Set proxy authentication header for requests
                        auth_string = f"{proxy_info['username']}:{proxy_info['password']}"
                        auth_b64 = base64.b64encode(auth_string.encode()).decode()
                        
                        # Note: Chrome's --proxy-server doesn't support auth in URL
                        # We need to handle auth via CDP or use a proxy extension
                        # For now, we'll set it in headers (though this may not work for proxy auth)
                        logger.info(f"Proxy authentication configured for: {proxy_info['host']}:{proxy_info['port']}")
                        logger.warning("Chrome proxy auth may require extension or system-level proxy configuration")
                    except Exception as e:
                        logger.warning(f"Failed to configure proxy auth: {str(e)}")
                
                # CRITICAL: Set proper HTTP headers via CDP to avoid bot detection
                # These headers make the browser look like a real user
                self.driver.execute_cdp_cmd('Network.setUserAgentOverride', {
                    "userAgent": user_agent,
                    "acceptLanguage": "en-US,en;q=0.9"
                })
                
                # Set extra headers for all requests
                self.driver.execute_cdp_cmd('Network.setExtraHTTPHeaders', {
                    "headers": {
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                        "Accept-Language": "en-US,en;q=0.9",
                        "Accept-Encoding": "gzip, deflate, br, zstd",
                        "Referer": "https://twitter.com/",
                        "Sec-Fetch-Dest": "document",
                        "Sec-Fetch-Mode": "navigate",
                        "Sec-Fetch-Site": "same-origin",
                        "Sec-Fetch-User": "?1",
                        "Upgrade-Insecure-Requests": "1",
                        "Cache-Control": "max-age=0"
                    }
                })
                logger.info("Set realistic HTTP headers via CDP to avoid bot detection")
                
                # Enhanced stealth scripts to avoid detection
                self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                    'source': '''
                        Object.defineProperty(navigator, 'webdriver', {
                            get: () => undefined
                        });
                        
                        // Override permissions
                        const originalQuery = window.navigator.permissions.query;
                        window.navigator.permissions.query = (parameters) => (
                            parameters.name === 'notifications' ?
                                Promise.resolve({ state: Notification.permission }) :
                                originalQuery(parameters)
                        );
                        
                        // Override plugins
                        Object.defineProperty(navigator, 'plugins', {
                            get: () => [1, 2, 3, 4, 5]
                        });
                        
                        // Override languages
                        Object.defineProperty(navigator, 'languages', {
                            get: () => ['en-US', 'en']
                        });
                        
                        // Chrome runtime
                        window.chrome = {
                            runtime: {}
                        };
                        
                        // Override webdriver property
                        Object.defineProperty(navigator, 'webdriver', {
                            get: () => false
                        });
                    '''
                })
                
                logger.info("Successfully created regular Chrome driver with anti-detection")
                self.current_browser = 'chrome'
                return True
            except Exception as e:
                logger.error(f"Error creating Chrome driver: {str(e)}")
                # If browser is 'auto', try Firefox as fallback
                if browser_preference == 'auto':
                    logger.info("Chrome failed, attempting Firefox as fallback...")
                    return self._create_firefox_driver()
                return False
        
        # If browser preference is Firefox, try Firefox directly
        if browser_preference == 'firefox':
            return self._create_firefox_driver()
        
        return False
    
    def _login_with_twikit(self, username, password, email=None, mobile_number=None):
        """Login using twikit library (bypasses bot detection)
        
        Twikit v2.3+ uses auth_info_1 and auth_info_2 parameters
        """
        import logging
        import asyncio
        logger = logging.getLogger(__name__)
        
        if not USE_TWIKIT:
            return False, "Twikit library not available. Install with: pip install twikit"
        
        try:
            logger.info("Attempting login with twikit (bypasses bot detection)...")
            self.twikit_client = Client()
            
            # Configure proxy if available
            if self.proxy:
                try:
                    proxy_url = self.proxy.get_proxy_string()
                    # Twikit v2.3+ uses set_proxy method
                    if hasattr(self.twikit_client, 'set_proxy'):
                        self.twikit_client.set_proxy(proxy_url)
                        logger.info(f"Twikit using proxy: {proxy_url}")
                    else:
                        logger.warning("Twikit client doesn't support set_proxy method")
                except Exception as e:
                    logger.warning(f"Failed to set proxy for twikit: {str(e)}")
            
            # Twikit v2.3+ uses auth_info_1 and auth_info_2 parameters
            # auth_info_1: username/email/phone (primary identifier)
            # auth_info_2: optional second identifier (email/phone if different from auth_info_1)
            auth_info_1 = username
            auth_info_2 = None
            
            # Determine which identifier to use
            if '@' in username:
                # Username is an email
                auth_info_1 = username
                if mobile_number:
                    auth_info_2 = mobile_number
            elif any(c.isdigit() for c in username) and len(username) >= 10:
                # Username looks like a phone number
                auth_info_1 = username
                if email:
                    auth_info_2 = email
            else:
                # Username is a Twitter handle
                auth_info_1 = username
                # Use email or mobile_number as auth_info_2 if provided
                if email:
                    auth_info_2 = email
                elif mobile_number:
                    auth_info_2 = mobile_number
            
            logger.info(f"Twikit login with auth_info_1: {auth_info_1[:3]}***, auth_info_2: {auth_info_2[:3] + '***' if auth_info_2 else 'None'}")
            
            # Check if login is async (twikit v2.0+)
            import inspect
            if inspect.iscoroutinefunction(self.twikit_client.login):
                # Async version - run in event loop
                logger.info("Twikit login is async, running in event loop...")
                try:
                    # Try to get existing event loop
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        # If loop is already running, create a new one in a thread
                        import concurrent.futures
                        with concurrent.futures.ThreadPoolExecutor() as executor:
                            future = executor.submit(asyncio.run, self._twikit_login_async(auth_info_1, auth_info_2, password))
                            result = future.result()
                            if result:
                                logger.info("Successfully logged in with twikit (async)")
                                return True, "Login successful via twikit"
                            else:
                                return False, "Twikit async login failed"
                    else:
                        # Run in existing loop
                        result = loop.run_until_complete(self._twikit_login_async(auth_info_1, auth_info_2, password))
                        if result:
                            logger.info("Successfully logged in with twikit (async)")
                            return True, "Login successful via twikit"
                        else:
                            return False, "Twikit async login failed"
                except Exception as e:
                    logger.error(f"Error running async twikit login: {str(e)}")
                    return False, f"Twikit async login error: {str(e)}"
            else:
                # Sync version
                logger.info("Twikit login is sync...")
                result = self.twikit_client.login(
                    auth_info_1=auth_info_1,
                    auth_info_2=auth_info_2,
                    password=password
                )
                
                # Check if login was successful
                if result and isinstance(result, dict):
                    logger.info("Successfully logged in with twikit (sync)")
                    return True, "Login successful via twikit"
                else:
                    logger.warning("Twikit login returned unexpected result")
                    return False, "Twikit login returned unexpected result"
                    
        except Exception as e:
            logger.error(f"Twikit login failed: {str(e)}", exc_info=True)
            return False, f"Twikit login failed: {str(e)}"
    
    async def _twikit_login_async(self, auth_info_1, auth_info_2, password):
        """Async wrapper for twikit login"""
        import logging
        logger = logging.getLogger(__name__)
        try:
            result = await self.twikit_client.login(
                auth_info_1=auth_info_1,
                auth_info_2=auth_info_2,
                password=password
            )
            return result is not None
        except Exception as e:
            logger.error(f"Twikit async login error: {str(e)}")
            return False
    
    def _inject_cookies(self):
        """Inject pre-loaded cookies to bypass login if available"""
        import logging
        logger = logging.getLogger(__name__)
        
        if not self.cookies:
            return False
        
        try:
            # Navigate to Twitter first to set domain
            self.driver.get("https://twitter.com")
            HumanBehavior.random_delay(2, 3)
            
            # Add cookies
            for cookie in self.cookies:
                try:
                    self.driver.add_cookie(cookie)
                except Exception as e:
                    logger.warning(f"Failed to add cookie: {str(e)}")
            
            # Refresh to apply cookies
            self.driver.refresh()
            HumanBehavior.random_delay(2, 3)
            
            # Check if we're logged in
            current_url = self.driver.current_url
            if "login" not in current_url.lower():
                logger.info("Successfully injected cookies - appears to be logged in")
                return True
            else:
                logger.warning("Cookies injected but still on login page - cookies may be expired")
                return False
        except Exception as e:
            logger.error(f"Error injecting cookies: {str(e)}")
            return False
    
    def _check_for_error_page(self):
        """Check if Twitter is showing an error page or rate limit error"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Check page title and content for error messages
            page_text = self.driver.find_element(By.TAG_NAME, "body").text
            page_text_lower = page_text.lower()
            page_title = self.driver.title.lower() if self.driver.title else ''
            
            # Also check page source for error messages (banner errors might not be in body text immediately)
            page_source = self.driver.page_source.lower()
            
            error_indicators = [
                'something went wrong',
                'try again',
                'privacy related extensions',
                'disable them',
                'don\'t fret',
                'could not log you in',
                'please try again later',
                'unusual activity',
                'automated behavior',
                'rate limit',
                'g;',  # Twitter error code pattern (e.g., g;176267372814075526)
                'could not log you in now'
            ]
            
            # Check for error banner/notification elements
            try:
                error_banners = self.driver.find_elements(By.XPATH, 
                    '//div[contains(@class, "error") or contains(@class, "alert") or contains(@role, "alert")] | '
                    '//span[contains(text(), "Could not log") or contains(text(), "try again later")] | '
                    '//div[contains(text(), "Could not log") or contains(text(), "try again later")]'
                )
                for banner in error_banners:
                    if banner.is_displayed():
                        banner_text = banner.text.lower()
                        if any(indicator in banner_text for indicator in ['could not log', 'try again later', 'g;']):
                            logger.error(f"Error banner detected: {banner.text}")
                            return True, f"Error banner: {banner.text}"
            except:
                pass
            
            # Check page text and source
            combined_text = page_text_lower + " " + page_source
            
            for indicator in error_indicators:
                if indicator in combined_text or indicator in page_title:
                    logger.warning(f"Error detected: '{indicator}' found in page")
                    # Try to extract the full error message
                    if 'could not log you in' in combined_text:
                        # Find the specific error message
                        lines = page_text.split('\n')
                        for line in lines:
                            if 'could not log you in' in line.lower() or 'try again later' in line.lower():
                                logger.error(f"Twitter rate limit error: {line}")
                                # Also check for error code pattern
                                if 'g;' in line:
                                    logger.error(f"Twitter error code detected in message: {line}")
                                return True, f"Rate limit: {line}"
                        # If not in lines, check page source
                        if 'g;' in page_source:
                            # Extract error code
                            import re
                            error_code_match = re.search(r'g;[^:\s]+', page_source)
                            if error_code_match:
                                error_code = error_code_match.group()
                                logger.error(f"Twitter error code found: {error_code}")
                                return True, f"Rate limit with error code: {error_code}"
                    return True, page_text[:200] if page_text else "Error detected"
            
            # Check for "Try again" button
            try:
                try_again_button = self.driver.find_element(By.XPATH, 
                    '//button[contains(text(), "Try again")] | //span[contains(text(), "Try again")]/ancestor::button | //div[@role="button" and contains(., "Try again")]')
                if try_again_button and try_again_button.is_displayed():
                    logger.warning("Found 'Try again' button - error page detected")
                    return True, "Error page with Try again button"
            except NoSuchElementException:
                pass
            
            # Check for specific error messages in span elements
            try:
                error_spans = self.driver.find_elements(By.XPATH, 
                    '//span[contains(text(), "could not") or contains(text(), "try again") or contains(text(), "later") or contains(text(), "g;")]')
                for span in error_spans:
                    if span.is_displayed():
                        error_text = span.text
                        if error_text and len(error_text) > 10:
                            logger.error(f"Error message found: {error_text}")
                            # Check for Twitter error code pattern (g; followed by numbers)
                            if 'g;' in error_text and any(char.isdigit() for char in error_text):
                                logger.error(f"Twitter error code detected: {error_text}")
                            return True, error_text
            except:
                pass
            
            # Check for error messages in div elements (Twitter sometimes uses divs)
            try:
                error_divs = self.driver.find_elements(By.XPATH, 
                    '//div[contains(text(), "could not") or contains(text(), "try again") or contains(text(), "later")]')
                for div in error_divs:
                    if div.is_displayed():
                        error_text = div.text
                        if error_text and ('could not' in error_text.lower() or 'try again' in error_text.lower()):
                            logger.error(f"Error message found in div: {error_text}")
                            return True, error_text
            except:
                pass
            
            return False, None
        except Exception as e:
            logger.debug(f"Error checking for error page: {str(e)}")
            return False, None
    
    def _handle_error_page(self):
        """Handle Twitter error page by clicking 'Try again' button"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Look for "Try again" button
            try_again_selectors = [
                (By.XPATH, '//button[contains(text(), "Try again")]'),
                (By.XPATH, '//span[contains(text(), "Try again")]/ancestor::button'),
                (By.XPATH, '//div[@role="button" and contains(., "Try again")]'),
                (By.XPATH, '//a[contains(text(), "Try again")]'),
            ]
            
            for selector_type, selector_value in try_again_selectors:
                try:
                    try_again_button = WebDriverWait(self.driver, 3).until(
                        EC.element_to_be_clickable((selector_type, selector_value))
                    )
                    if try_again_button.is_displayed():
                        logger.info("Clicking 'Try again' button...")
                        try_again_button.click()
                        HumanBehavior.random_delay(3, 5)
                        return True
                except (TimeoutException, NoSuchElementException):
                    continue
            
            # If no button found, try refreshing the page
            logger.info("No 'Try again' button found - refreshing page...")
            self.driver.refresh()
            HumanBehavior.random_delay(3, 5)
            return True
        except Exception as e:
            logger.error(f"Error handling error page: {str(e)}")
            return False
    
    def _detect_page_type_from_placeholder(self):
        """Detect page type by reading placeholder/help text, name attribute, labels, and page context
        
        Returns:
            dict: {
                'page_type': 'initial_login' | 'verification' | 'password' | 'unknown',
                'input_element': WebElement or None,
                'placeholder_text': str or None,
                'input_type': str or None,
                'autocomplete': str or None
            }
        """
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Get all visible input fields
            all_inputs = self.driver.find_elements(By.XPATH, '//input[@type="text" or @type="tel" or @type="password" or @type="email"]')
            
            # Also check page context (title, headings, labels)
            page_title = self.driver.title.lower() if self.driver.title else ''
            current_url = self.driver.current_url.lower()
            
            # Try to find label text near inputs
            def get_label_text(input_element):
                """Get label text associated with input"""
                try:
                    # Check for aria-label
                    aria_label = input_element.get_attribute('aria-label') or ''
                    if aria_label:
                        return aria_label.lower()
                    
                    # Check for associated label element
                    input_id = input_element.get_attribute('id')
                    if input_id:
                        try:
                            label = self.driver.find_element(By.XPATH, f'//label[@for="{input_id}"]')
                            if label:
                                return label.text.lower()
                        except:
                            pass
                    
                    # Check for parent label
                    try:
                        parent_label = input_element.find_element(By.XPATH, './ancestor::label')
                        if parent_label:
                            return parent_label.text.lower()
                    except:
                        pass
                    
                    # Check for nearby text/span elements
                    try:
                        nearby_text = input_element.find_element(By.XPATH, './preceding-sibling::span[1] | ./following-sibling::span[1]')
                        if nearby_text:
                            return nearby_text.text.lower()
                    except:
                        pass
                except:
                    pass
                return ''
            
            for inp in all_inputs:
                if not inp.is_displayed() or not inp.is_enabled():
                    continue
                
                placeholder = inp.get_attribute('placeholder') or ''
                input_type = inp.get_attribute('type') or ''
                autocomplete = inp.get_attribute('autocomplete') or ''
                name = inp.get_attribute('name') or ''
                aria_label = inp.get_attribute('aria-label') or ''
                
                placeholder_lower = placeholder.lower()
                name_lower = name.lower()
                aria_label_lower = aria_label.lower()
                label_text = get_label_text(inp)
                
                logger.info(f"Input found - placeholder: '{placeholder}', type: '{input_type}', autocomplete: '{autocomplete}', name: '{name}', aria-label: '{aria_label}'")
                
                # Check for password field
                if (input_type == 'password' or 
                    'password' in placeholder_lower or 
                    'password' in name_lower or
                    'password' in aria_label_lower or
                    'password' in label_text):
                    logger.info("PAGE TYPE: password (detected from placeholder/type/name/label)")
                    return {
                        'page_type': 'password',
                        'input_element': inp,
                        'placeholder_text': placeholder or aria_label,
                        'input_type': input_type,
                        'autocomplete': autocomplete
                    }
                
                # Check for initial login (phone/email/username)
                # Check placeholder, name='text', autocomplete='username', or label text
                if (any(keyword in placeholder_lower for keyword in ['phone', 'email address', 'username', 'email', 'or username']) or
                    name == 'text' or  # Twitter uses name='text' for initial login
                    autocomplete == 'username' or
                    any(keyword in label_text for keyword in ['phone', 'email', 'username', 'sign in']) or
                    any(keyword in aria_label_lower for keyword in ['phone', 'email', 'username'])):
                    logger.info(f"PAGE TYPE: initial_login (detected from placeholder/name/autocomplete/label)")
                    return {
                        'page_type': 'initial_login',
                        'input_element': inp,
                        'placeholder_text': placeholder or aria_label or 'Phone, email address, or username',
                        'input_type': input_type,
                        'autocomplete': autocomplete
                    }
                
                # Check for verification (phone/email specific)
                if ('phone' in placeholder_lower or 
                    'tel' in autocomplete.lower() or 
                    input_type == 'tel' or
                    'phone' in label_text or
                    'phone' in aria_label_lower):
                    logger.info("PAGE TYPE: verification - phone (detected from placeholder/type/label)")
                    return {
                        'page_type': 'verification',
                        'input_element': inp,
                        'placeholder_text': placeholder or aria_label,
                        'input_type': input_type,
                        'autocomplete': autocomplete,
                        'verification_type': 'phone'
                    }
                
                if ('email' in placeholder_lower or 
                    autocomplete == 'email' or 
                    input_type == 'email' or
                    'email' in label_text or
                    'email' in aria_label_lower):
                    logger.info("PAGE TYPE: verification - email (detected from placeholder/type/label)")
                    return {
                        'page_type': 'verification',
                        'input_element': inp,
                        'placeholder_text': placeholder or aria_label,
                        'input_type': input_type,
                        'autocomplete': autocomplete,
                        'verification_type': 'email'
                    }
                
                # Generic text input (could be verification)
                if input_type == 'text' and (placeholder or aria_label or label_text):
                    logger.info(f"PAGE TYPE: verification - generic text (placeholder: '{placeholder}', label: '{label_text}')")
                    return {
                        'page_type': 'verification',
                        'input_element': inp,
                        'placeholder_text': placeholder or aria_label,
                        'input_type': input_type,
                        'autocomplete': autocomplete,
                        'verification_type': 'generic'
                    }
            
            # If no input found, check for password field separately
            try:
                password_inputs = self.driver.find_elements(By.XPATH, '//input[@type="password"]')
                visible_password = [p for p in password_inputs if p.is_displayed() and p.is_enabled()]
                if visible_password:
                    logger.info("PAGE TYPE: password (found password input)")
                    return {
                        'page_type': 'password',
                        'input_element': visible_password[0],
                        'placeholder_text': None,
                        'input_type': 'password',
                        'autocomplete': None
                    }
            except:
                pass
            
            # Last resort: Check if we're on login URL and have a text input with name='text'
            # This is likely the initial login page
            if 'login' in current_url:
                try:
                    text_input = self.driver.find_element(By.XPATH, '//input[@name="text" and @type="text"]')
                    if text_input and text_input.is_displayed():
                        logger.info("PAGE TYPE: initial_login (detected from URL + name='text')")
                        return {
                            'page_type': 'initial_login',
                            'input_element': text_input,
                            'placeholder_text': 'Phone, email address, or username',
                            'input_type': 'text',
                            'autocomplete': 'username'
                        }
                except:
                    pass
            
            logger.warning("PAGE TYPE: unknown (no recognizable input found)")
            return {
                'page_type': 'unknown',
                'input_element': None,
                'placeholder_text': None,
                'input_type': None,
                'autocomplete': None
            }
            
        except Exception as e:
            logger.error(f"Error detecting page type: {str(e)}")
            return {
                'page_type': 'unknown',
                'input_element': None,
                'placeholder_text': None,
                'input_type': None,
                'autocomplete': None
            }
    
    def login_to_twitter(self, username, password, email=None, mobile_number=None, use_twikit=False, use_webshare=True, max_retries=3, browser='firefox'):
        """Login to Twitter with Webshare proxy support using Firefox
        
        Tries in order:
        1. Twikit (bypasses bot detection) - with Webshare proxy if available
        2. Selenium with Firefox (default, most reliable) - with Webshare proxy
        3. Selenium with Chrome (fallback if Firefox fails) - with Webshare proxy
        
        Args:
            username: Twitter username
            password: Twitter password
            email: Optional email for verification
            mobile_number: Optional mobile number for verification
            use_twikit: Whether to try twikit first (default: True)
            use_webshare: Whether to use Webshare proxies (default: True)
            max_retries: Maximum number of retries with different proxies (default: 3)
            browser: Browser to use - 'firefox' (default), 'chrome', or 'auto'
        """
        import logging
        logger = logging.getLogger(__name__)
        
        # CRITICAL: Force Chrome for proxy support (Firefox proxy doesn't work)
        # Set browser preference - use Chrome if proxy is needed
        if browser:
            self.browser = browser
        elif not self.browser or self.browser == 'auto':
            # If proxy is needed, use Chrome (Firefox proxy doesn't work with Selenium)
            if webshare_proxy or self.proxy:
                logger.info("Proxy detected - using Chrome for better proxy support")
                self.browser = 'chrome'
            else:
                self.browser = 'firefox'  # Default to Firefox for reliability
        
        # Get Webshare proxy if enabled
        webshare_proxy = None
        if use_webshare:
            try:
                from .webshare_service import WebshareService
                webshare_proxy = WebshareService.get_webshare_proxy()
                if webshare_proxy:
                    logger.info(f"Using Webshare proxy: {webshare_proxy.get_proxy_string()}")
                    # Update self.proxy to use Webshare proxy
                    self.proxy = webshare_proxy
                else:
                    logger.warning("No Webshare proxy available, proceeding without proxy...")
            except Exception as e:
                logger.warning(f"Failed to get Webshare proxy: {str(e)}. Proceeding without proxy...")
        
        # Try twikit first (best for bypassing bot detection)
        if use_twikit and USE_TWIKIT:
            logger.info("Attempting login with twikit (bypasses bot detection)...")
            success, message = self._login_with_twikit(username, password, email, mobile_number)
            if success:
                logger.info("Login successful via twikit")
                if webshare_proxy:
                    ProxyService.mark_proxy_success(webshare_proxy)
                return True, "Login successful via twikit"
            else:
                logger.warning(f"Twikit login failed: {message}. Falling back to Selenium...")
        
        # Retry loop with different proxies if login fails
        for attempt in range(max_retries):
            if attempt > 0:
                logger.info(f"Login attempt {attempt + 1}/{max_retries} with new proxy...")
                # Get a new proxy for retry
                if use_webshare:
                    try:
                        from .webshare_service import WebshareService
                        webshare_proxy = WebshareService.get_webshare_proxy()
                        if webshare_proxy:
                            logger.info(f"Using new Webshare proxy: {webshare_proxy.get_proxy_string()}")
                            self.proxy = webshare_proxy
                            # Close existing driver to use new proxy
                            if self.driver:
                                try:
                                    self.driver.quit()
                                except:
                                    pass
                                self.driver = None
                    except Exception as e:
                        logger.warning(f"Failed to get new Webshare proxy: {str(e)}")
            
            # Fallback to Selenium-based login
            if not self.driver:
                logger.info(f"Creating Selenium driver for login (attempt {attempt + 1})...")
                if not self._create_driver():
                    logger.error("Failed to create Selenium driver")
                    # If Chrome failed and browser is 'auto', try Firefox explicitly
                    if self.browser == 'auto' and self.current_browser != 'firefox':
                        logger.info("Chrome failed, trying Firefox explicitly...")
                        self.browser = 'firefox'
                        if self._create_firefox_driver():
                            logger.info("Firefox driver created successfully")
                        else:
                            if attempt < max_retries - 1:
                                continue  # Try next proxy
                            return False, "Failed to create driver (both Chrome and Firefox failed)"
                    else:
                        if attempt < max_retries - 1:
                            continue  # Try next proxy
                        return False, "Failed to create driver"
        
            try:
                # Try to inject cookies first if available (bypass login)
                if self.cookies:
                    logger.info("Attempting to use pre-loaded cookies to bypass login...")
                    if self._inject_cookies():
                        # Check if we're logged in
                        current_url = self.driver.current_url
                        if "login" not in current_url.lower() and ("home" in current_url.lower() or "twitter.com" in current_url):
                            logger.info("Successfully logged in using cookies - bypassing login form")
                            if webshare_proxy:
                                ProxyService.mark_proxy_success(webshare_proxy)
                            return True, "Login successful via cookies"
                
                # Navigate to Twitter login page with proper headers
                login_url = "https://twitter.com/i/flow/login"
                logger.info(f"Navigating to Twitter login page: {login_url}")
                
                # CRITICAL: Visit twitter.com first to establish session and proper referer
                # This makes the browser look more like a real user
                try:
                    logger.info("Visiting twitter.com first to establish session...")
                    self.driver.get("https://twitter.com")
                    HumanBehavior.random_delay(2, 4)
                    logger.info("Session established, now navigating to login page...")
                except Exception as e:
                    logger.warning(f"Error visiting twitter.com first: {str(e)}")
                
                # Add random delay before navigation to appear more human
                HumanBehavior.random_delay(1, 3)
                
                # Navigate to login page (will have proper referer from previous visit)
                self.driver.get(login_url)
                HumanBehavior.random_delay(2, 4)
                current_url = self.driver.current_url
                logger.info(f"=== SELENIUM URL AFTER NAVIGATION ===")
                logger.info(f"URL: {current_url}")
                logger.info(f"Title: {self.driver.title}")
                logger.info(f"======================================")
                
                # Check for error page immediately after navigation
                has_error, error_info = self._check_for_error_page()
                if has_error:
                    logger.warning("Error page detected after navigation - attempting to handle...")
                    max_retries = 3
                    for retry in range(max_retries):
                        if self._handle_error_page():
                            HumanBehavior.random_delay(2, 3)
                            has_error, error_info = self._check_for_error_page()
                            if not has_error:
                                logger.info("Error page handled successfully")
                                break
                            else:
                                logger.warning(f"Error page still present after retry {retry + 1}/{max_retries}")
                        else:
                            logger.warning(f"Failed to handle error page on retry {retry + 1}/{max_retries}")
                    
                    # Final check
                    has_error, error_info = self._check_for_error_page()
                    if has_error:
                        if webshare_proxy:
                            ProxyService.mark_proxy_failure(webshare_proxy)
                        if attempt < max_retries - 1:
                            logger.warning(f"Error page persists on attempt {attempt + 1}. Trying with new proxy...")
                            continue
                        return False, f"Twitter is showing an error page: {error_info}. This may be due to bot detection. Try using a proxy or wait before retrying."
                
                # Check if this is the "Sign in to X" page (new Twitter login page)
                logger.info("Checking for login page type...")
                is_sign_in_page = False
                try:
                    sign_in_title = self.driver.find_element(By.XPATH, '//span[contains(text(), "Sign in to X") or contains(text(), "Sign in")]')
                    if sign_in_title:
                        is_sign_in_page = True
                        logger.info("Detected 'Sign in to X' page - input accepts phone, email, or username")
                except NoSuchElementException:
                    logger.info("Standard login page detected")
                
                # Wait for username/phone/email input field
                logger.info("Waiting for input field (accepts phone, email, or username)...")
                username_input = None
                input_selectors = [
                    (By.CSS_SELECTOR, 'input[autocomplete="username"]'),
                    (By.CSS_SELECTOR, 'input[placeholder*="Phone, email"]'),
                    (By.CSS_SELECTOR, 'input[placeholder*="phone"]'),
                    (By.CSS_SELECTOR, 'input[placeholder*="email"]'),
                    (By.CSS_SELECTOR, 'input[placeholder*="username"]'),
                    (By.NAME, "text"),
                    (By.CSS_SELECTOR, 'input[type="text"]'),
                    (By.XPATH, '//input[@placeholder and (contains(@placeholder, "Phone") or contains(@placeholder, "email") or contains(@placeholder, "username"))]'),
                ]
                
                for selector_type, selector_value in input_selectors:
                    try:
                        username_input = WebDriverWait(self.driver, 5).until(
                            EC.presence_of_element_located((selector_type, selector_value))
                        )
                        if username_input.is_displayed():
                            logger.info(f"Found input field using: {selector_value}")
                            break
                    except TimeoutException:
                        continue
                
                if not username_input:
                    logger.error("Could not find input field. Page source snippet:")
                    logger.error(self.driver.page_source[:500] if self.driver.page_source else "No page source")
                    if webshare_proxy:
                        ProxyService.mark_proxy_failure(webshare_proxy)
                    if attempt < max_retries - 1:
                        logger.warning(f"Input field not found on attempt {attempt + 1}. Trying with new proxy...")
                        continue
                    return False, "Could not find input field. Twitter page structure may have changed."
                
                HumanBehavior.random_mouse_movement(self.driver)
                HumanBehavior.random_wait_before_action()
                
                # Determine which value to use: username > email > mobile_number
                input_value = None
                input_type_used = None
                
                if username:
                    input_value = username
                    input_type_used = "username"
                    logger.info("Using username for login")
                elif email:
                    input_value = email
                    input_type_used = "email"
                    logger.info("Using email for login (username not provided)")
                elif mobile_number:
                    input_value = mobile_number
                    input_type_used = "mobile_number"
                    logger.info("Using mobile_number for login (username and email not provided)")
                else:
                    if webshare_proxy:
                        ProxyService.mark_proxy_failure(webshare_proxy)
                    if attempt < max_retries - 1:
                        continue
                    return False, "Please provide at least one of: username, email, or mobile_number"
                
                # Type the value with human-like behavior
                logger.info(f"Entering {input_type_used} into input field...")
                
                # Move mouse to input field first (more human-like)
                HumanBehavior.random_mouse_movement(self.driver)
                HumanBehavior.random_delay(0.3, 0.8)
                
                username_input.click()
                HumanBehavior.random_delay(0.5, 1.2)
                username_input.clear()
                
                # Type with extra randomization and pauses
                HumanBehavior.human_type(username_input, input_value, self.driver)
                
                # Random delay after typing (simulate reading/verification)
                HumanBehavior.random_delay(1.5, 2.5)
                
                # Sometimes move mouse away (human behavior)
                if random.random() > 0.5:
                    HumanBehavior.random_mouse_movement(self.driver)
                
                logger.info(f"Successfully entered {input_type_used}")
                
                # Click next button - try multiple selectors
                logger.info("Looking for Next button...")
                next_button = None
                next_button_selectors = [
                    (By.XPATH, '//span[text()="Next"]/ancestor::div[@role="button"]'),
                    (By.XPATH, '//div[@role="button"]//span[text()="Next"]'),
                    (By.XPATH, '//button//span[text()="Next"]'),
                    (By.XPATH, '//div[@data-testid="LoginForm_Login_Button"]'),
                    (By.XPATH, '//button[@data-testid="LoginForm_Login_Button"]'),
                    (By.XPATH, '//div[@role="button" and contains(., "Next")]'),
                    (By.XPATH, '//button[contains(., "Next")]'),
                    (By.CSS_SELECTOR, 'div[role="button"]:has(span:contains("Next"))'),
                    (By.XPATH, '//*[@role="button" and (contains(text(), "Next") or .//span[contains(text(), "Next")])]'),
                ]
                
                for selector_type, selector_value in next_button_selectors:
                    try:
                        if selector_type == By.CSS_SELECTOR:
                            # CSS selector might not work with :has() in all browsers
                            continue
                        next_button = WebDriverWait(self.driver, 3).until(
                            EC.element_to_be_clickable((selector_type, selector_value))
                        )
                        logger.info(f"Found Next button using selector: {selector_value}")
                        break
                    except (TimeoutException, NoSuchElementException):
                        continue
                
                if not next_button:
                    # Last resort: try to find any button and check if it's clickable
                    try:
                        buttons = self.driver.find_elements(By.XPATH, '//div[@role="button"] | //button')
                        for btn in buttons:
                            if btn.is_displayed() and btn.is_enabled():
                                btn_text = btn.text.lower()
                                if 'next' in btn_text or btn.get_attribute('data-testid'):
                                    next_button = btn
                                    logger.info(f"Found Next button by text/attribute: {btn.text}")
                                    break
                    except Exception as e:
                        logger.warning(f"Error finding button by text: {str(e)}")
                
                if not next_button:
                    logger.error("Could not find Next button. Available buttons on page:")
                    try:
                        buttons = self.driver.find_elements(By.XPATH, '//div[@role="button"] | //button')
                        for i, btn in enumerate(buttons[:5]):  # Show first 5 buttons
                            logger.error(f"  Button {i+1}: text='{btn.text}', testid='{btn.get_attribute('data-testid')}'")
                    except:
                        pass
                    if webshare_proxy:
                        ProxyService.mark_proxy_failure(webshare_proxy)
                    if attempt < max_retries - 1:
                        logger.warning(f"Next button not found on attempt {attempt + 1}. Trying with new proxy...")
                        continue
                    return False, "Could not find Next button after entering username. Twitter page structure may have changed."
                
                # Check for rate limit error BEFORE clicking Next (sometimes it appears before clicking)
                logger.info("Checking for rate limit errors before clicking Next...")
                has_error_before, error_info_before = self._check_for_error_page()
                if has_error_before and error_info_before and ('could not log you in' in error_info_before.lower() or 'try again later' in error_info_before.lower()):
                    logger.warning("Rate limit error detected before clicking - will implement retry strategy")
                
                # Add extra human-like delay before clicking (longer delay to appear more human)
                HumanBehavior.random_delay(1.5, 3.0)
                
                # Scroll slightly to simulate reading
                try:
                    self.driver.execute_script("window.scrollBy(0, 50);")
                    HumanBehavior.random_delay(0.3, 0.7)
                    self.driver.execute_script("window.scrollBy(0, -50);")
                except:
                    pass
                
                # Hover over button before clicking (more human-like)
                try:
                    actions = ActionChains(self.driver)
                    actions.move_to_element(next_button).perform()
                    HumanBehavior.random_delay(0.5, 1.0)
                except:
                    pass
                
                next_button.click()
                logger.info("Clicked Next button")
                
                # Wait for page transition with longer delay (give Twitter time to process)
                HumanBehavior.random_delay(5, 8)
                
                # Check current URL after clicking Next
                current_url_after_next = self.driver.current_url
                logger.info(f"=== SELENIUM URL AFTER CLICKING NEXT ===")
                logger.info(f"URL: {current_url_after_next}")
                logger.info(f"Title: {self.driver.title}")
                logger.info(f"=========================================")
                
                # IMMEDIATE BLOCKING DETECTION: Check if we're still on the same login page
                if "flow/login" in current_url_after_next.lower() or "i/flow/login" in current_url_after_next.lower():
                    logger.warning("⚠️ Still on login page after clicking Next - checking for blocking...")
                    # Quick page type check
                    try:
                        page_info_quick = self._detect_page_type_from_placeholder()
                        if page_info_quick['page_type'] == 'initial_login':
                            logger.error("🚫 BLOCKING CONFIRMED: Still on initial login page after Next click")
                            if use_webshare and attempt < max_retries - 1:
                                logger.warning("Immediately switching to new Webshare proxy due to blocking...")
                                if webshare_proxy:
                                    ProxyService.mark_proxy_failure(webshare_proxy)
                                # Close driver and get new proxy
                                if self.driver:
                                    try:
                                        self.driver.quit()
                                    except:
                                        pass
                                    self.driver = None
                                
                                try:
                                    from .webshare_service import WebshareService
                                    webshare_proxy = WebshareService.get_webshare_proxy()
                                    if webshare_proxy:
                                        logger.info(f"Got new Webshare proxy: {webshare_proxy.get_proxy_string()}")
                                        self.proxy = webshare_proxy
                                        # Break out to retry with new proxy
                                        continue
                                except Exception as e:
                                    logger.error(f"Error getting new proxy: {str(e)}")
                            else:
                                logger.error("🚫 BLOCKED: No more retries available or Webshare disabled")
                                return False, "Twitter is blocking login. Same page after Next click indicates bot detection. Try: 1) Wait 30-60 minutes, 2) Use different account, 3) Use cookie-based login."
                    except Exception as e:
                        logger.debug(f"Error in quick blocking check: {str(e)}")
                
                # Check if driver still exists (might have been closed during proxy switch)
                if not self.driver:
                    logger.warning("Driver was closed during proxy switch, recreating...")
                    if not self._create_driver():
                        if attempt < max_retries - 1:
                            logger.warning(f"Failed to recreate driver on attempt {attempt + 1}. Trying with new proxy...")
                            continue
                        return False, "Failed to recreate driver after proxy switch"
                    # Navigate to login page again
                    login_url = "https://twitter.com/i/flow/login"
                    self.driver.get(login_url)
                    HumanBehavior.random_delay(3, 5)
                    # Continue to next attempt
                    continue
                
                # Check for error page after clicking Next (specifically for rate limit errors)
                # Wait a moment for error banner to appear
                HumanBehavior.random_delay(2, 3)
                has_error, error_info = self._check_for_error_page()
                if has_error:
                    logger.error(f"Twitter error detected after clicking Next: {error_info}")
                    
                    # Check if it's the specific "Could not log you in" rate limit error
                    # Also check for error code pattern (g; followed by numbers)
                    is_rate_limit = False
                    if error_info:
                        error_lower = error_info.lower()
                        is_rate_limit = (
                            'could not log you in' in error_lower or 
                            'try again later' in error_lower or 
                            'g;' in error_lower
                        )
                    
                    if is_rate_limit:
                        logger.error("🚫 RATE LIMIT/BLOCKING DETECTED: Twitter is blocking login attempts")
                        logger.error(f"Error details: {error_info}")
                        
                        # This is a hard block from Twitter - account/IP is temporarily blocked
                        # The error banner shows "Could not log you in now. Please try again later."
                        # with error code like "g;176269106912470969:-1762691070855:..."
                        
                        if webshare_proxy:
                            ProxyService.mark_proxy_failure(webshare_proxy)
                        
                        # Return immediately - retrying won't help, need to wait or use different approach
                        if attempt < max_retries - 1:
                            logger.warning(f"Twitter blocking detected on attempt {attempt + 1}/{max_retries}")
                            logger.warning("This account/IP is temporarily blocked by Twitter.")
                            logger.warning("Recommendations:")
                            logger.warning("  1. Wait 30-60 minutes before trying again")
                            logger.warning("  2. Use a different Twitter account")
                            logger.warning("  3. Use cookie-based authentication (export cookies from browser)")
                            logger.warning("  4. Try from a different IP address/network")
                            # Still try with new proxy, but likely will fail
                            continue
                        else:
                            return False, f"Twitter is blocking login: {error_info}. Account/IP temporarily blocked. Wait 30-60 minutes, use different account/IP, or use cookie-based login."
                    
                    # For other errors, implement retry strategy with exponential backoff
                    else:
                        logger.warning("Other error detected, attempting retry with exponential backoff...")
                        max_retries_inner = 2
                        retry_delay_base = 10  # Start with 10 seconds
                        
                        for retry_attempt in range(max_retries_inner):
                            wait_time = retry_delay_base * (2 ** retry_attempt)  # Exponential backoff: 10s, 20s
                            logger.warning(f"Rate limit detected. Waiting {wait_time} seconds before retry {retry_attempt + 1}/{max_retries}...")
                            
                            # Wait with exponential backoff
                            time.sleep(wait_time)
                            
                            # Refresh the page
                            logger.info("Refreshing page after wait...")
                            self.driver.refresh()
                            HumanBehavior.random_delay(3, 5)
                            
                            # Check if error is gone
                            has_error_after_wait, error_info_after_wait = self._check_for_error_page()
                            if not has_error_after_wait:
                                logger.info("Rate limit error cleared after wait - continuing login...")
                                # Re-enter username and try again
                                try:
                                    username_input_retry = self.driver.find_element(By.XPATH, '//input[@name="text" or @autocomplete="username"]')
                                    if username_input_retry and username_input_retry.is_displayed():
                                        username_input_retry.click()
                                        HumanBehavior.random_delay(0.5, 1)
                                        username_input_retry.clear()
                                        HumanBehavior.human_type(username_input_retry, input_value, self.driver)
                                        HumanBehavior.random_delay(1, 2)
                                        
                                        # Find and click Next again
                                        next_button_retry = None
                                        for selector_type, selector_value in next_button_selectors:
                                            try:
                                                if selector_type == By.CSS_SELECTOR:
                                                    continue
                                                next_button_retry = WebDriverWait(self.driver, 5).until(
                                                    EC.element_to_be_clickable((selector_type, selector_value))
                                                )
                                                break
                                            except:
                                                continue
                                        
                                        if next_button_retry:
                                            HumanBehavior.random_delay(1, 2)
                                            next_button_retry.click()
                                            HumanBehavior.random_delay(5, 7)
                                            # Break out of retry loop and continue with normal flow
                                            break
                                except Exception as e:
                                    logger.warning(f"Error during retry: {str(e)}")
                            
                            # Check error again
                            has_error_after_wait, error_info_after_wait = self._check_for_error_page()
                            if has_error_after_wait and ('could not log you in' in error_info_after_wait.lower() or 'try again later' in error_info_after_wait.lower()):
                                if retry_attempt < max_retries - 1:
                                    logger.warning(f"Rate limit still active after {wait_time}s wait. Will retry...")
                                    continue
                                else:
                                    logger.error("Rate limit persists after all retries")
                                    if webshare_proxy:
                                        ProxyService.mark_proxy_failure(webshare_proxy)
                                    if attempt < max_retries - 1:
                                        logger.warning(f"Rate limit persists on attempt {attempt + 1}. Trying with new proxy...")
                                        continue
                                    return False, f"Twitter rate limit persists: {error_info_after_wait}. Account/IP is temporarily blocked. Wait 30-60 minutes, use a different IP/proxy, or use cookie-based login."
                            else:
                                # Error cleared, break retry loop
                                break
                        
                        # If we get here and still have error, return failure
                        has_error_final, error_info_final = self._check_for_error_page()
                        if has_error_final and ('could not log you in' in error_info_final.lower() or 'try again later' in error_info_final.lower()):
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                logger.warning(f"Rate limit error persists on attempt {attempt + 1}. Trying with new proxy...")
                                continue
                            return False, f"Twitter rate limit: {error_info_final}. Account/IP blocked. Wait 30-60 minutes, use different IP/proxy, or cookie-based login."
                    
                    # Try to handle other errors
                    logger.warning("Attempting to handle error page...")
                    if self._handle_error_page():
                        HumanBehavior.random_delay(2, 3)
                        has_error, error_info = self._check_for_error_page()
                        if has_error:
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                logger.warning(f"Error persists on attempt {attempt + 1}. Trying with new proxy...")
                                continue
                            return False, f"Twitter error persists: {error_info}. Bot detection or rate limiting is active."
                
                # Check what page we're on now - could be password, verification, or still on login
                logger.info("Determining next step after clicking Next...")
                
                # Ensure driver still exists (might have been closed during proxy switch)
                if not self.driver:
                    logger.warning("Driver was closed, recreating...")
                    if not self._create_driver():
                        if attempt < max_retries - 1:
                            logger.warning(f"Failed to recreate driver on attempt {attempt + 1}. Trying with new proxy...")
                            continue
                        return False, "Failed to recreate driver after proxy switch"
                    # Navigate to login page again
                    login_url = "https://twitter.com/i/flow/login"
                    self.driver.get(login_url)
                    HumanBehavior.random_delay(3, 5)
                    # Continue to next attempt
                    continue
                
                # Loop detection: Track how many times we've seen the same initial login page
                max_initial_login_attempts = 2  # Reduced to 2 - if stuck twice, it's blocked
                initial_login_attempts = 0
                
                # Keep checking and handling until we progress or hit max attempts
                while initial_login_attempts < max_initial_login_attempts:
                    # Wait a moment for page to load
                    HumanBehavior.random_delay(2, 3)
                    
                    # Check driver exists before accessing
                    if not self.driver:
                        logger.error("Driver is None - cannot continue")
                        if attempt < max_retries - 1:
                            continue
                        return False, "Driver was closed unexpectedly"
                    
                    current_url = self.driver.current_url
                    logger.info(f"Current URL in loop check: {current_url}")
                    
                    # Use placeholder/help text to determine page type and logic
                    logger.info("=== DETECTING PAGE TYPE FROM PLACEHOLDER TEXT ===")
                    page_info = self._detect_page_type_from_placeholder()
                    page_type = page_info['page_type']
                    input_element = page_info['input_element']
                    placeholder_text = page_info['placeholder_text']
                    
                    logger.info(f"Detected page type: {page_type}")
                    logger.info(f"Placeholder text: {placeholder_text}")
                    
                    # If we're not on initial_login anymore, break out of loop
                    if page_type != 'initial_login':
                        logger.info(f"Progressed past initial login page. Page type: {page_type}")
                        break
                    
                    # We're still on initial_login page - BLOCKING DETECTED
                    initial_login_attempts += 1
                    logger.error(f"🚫 BLOCKING DETECTED: Still on initial login page (attempt {initial_login_attempts}/{max_initial_login_attempts})")
                    
                    # If stuck on same page, immediately try new proxy
                    if initial_login_attempts >= 1 and use_webshare:
                        logger.warning("Immediately switching to new Webshare proxy due to blocking...")
                        try:
                            from .webshare_service import WebshareService
                            # Close current driver
                            if self.driver:
                                try:
                                    self.driver.quit()
                                except:
                                    pass
                                self.driver = None
                            
                            # Get new proxy
                            webshare_proxy = WebshareService.get_webshare_proxy()
                            if webshare_proxy:
                                logger.info(f"Got new Webshare proxy: {webshare_proxy.get_proxy_string()}")
                                self.proxy = webshare_proxy
                                
                                # Create new driver with new proxy
                                if self._create_driver():
                                    logger.info("Created new driver with new proxy, navigating to login...")
                                    login_url = "https://twitter.com/i/flow/login"
                                    self.driver.get(login_url)
                                    HumanBehavior.random_delay(3, 5)
                                    # Reset attempt counter for new proxy
                                    initial_login_attempts = 0
                                    continue  # Start fresh with new proxy
                                else:
                                    logger.error("Failed to create new driver with new proxy")
                            else:
                                logger.warning("No new Webshare proxy available")
                        except Exception as e:
                            logger.error(f"Error switching proxy: {str(e)}")
                    
                    # If we've tried multiple times and still on same page, it's likely a loop
                    if initial_login_attempts >= max_initial_login_attempts:
                        logger.error(f"🚫 BLOCKED: Same initial login page appeared {max_initial_login_attempts} times - Twitter is blocking")
                        if webshare_proxy:
                            ProxyService.mark_proxy_failure(webshare_proxy)
                        if attempt < max_retries - 1:
                            logger.warning(f"Blocking detected on attempt {attempt + 1}. Trying with new proxy...")
                            continue
                        return False, f"Twitter is blocking login attempts. Same page appeared {max_initial_login_attempts} times. This indicates bot detection. Try: 1) Wait 30-60 minutes, 2) Use different account, 3) Use cookie-based login, 4) Check Webshare proxy quality."
                    
                    # Check if input field already has a value
                    input_value_in_field = None
                    if input_element:
                        try:
                            input_value_in_field = input_element.get_attribute('value') or ''
                            logger.info(f"Input field value: '{input_value_in_field[:10]}***' (length: {len(input_value_in_field)})")
                        except:
                            pass
                    
                    # Check for error messages first
                    try:
                        error_msg = self.driver.find_element(By.XPATH, '//span[contains(text(), "error") or contains(text(), "incorrect") or contains(text(), "try again") or contains(text(), "not found") or contains(text(), "doesn")]')
                        if error_msg:
                            error_text = error_msg.text
                            logger.error(f"Found error message: {error_text}")
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                logger.warning(f"Error message found on attempt {attempt + 1}. Trying with new proxy...")
                                continue
                            return False, f"Login error: {error_text}"
                    except NoSuchElementException:
                        pass
                    
                    # If input field has the username value, this is Twitter's second username prompt
                    if input_value_in_field and input_value_in_field.strip() == input_value.strip():
                        logger.info("Input field already contains the username - clicking Next again...")
                        
                        # Click Next button again
                        next_button = None
                        next_button_selectors = [
                            (By.XPATH, '//span[text()="Next"]/ancestor::div[@role="button"]'),
                            (By.XPATH, '//div[@role="button"]//span[text()="Next"]'),
                            (By.XPATH, '//button//span[text()="Next"]'),
                            (By.XPATH, '//button[contains(., "Next")]'),
                            (By.XPATH, '//div[@role="button" and contains(., "Next")]'),
                        ]
                        
                        for selector_type, selector_value in next_button_selectors:
                            try:
                                next_button = WebDriverWait(self.driver, 5).until(
                                    EC.element_to_be_clickable((selector_type, selector_value))
                                )
                                logger.info(f"Found Next button: {selector_value}")
                                break
                            except (TimeoutException, NoSuchElementException):
                                continue
                        
                        if next_button:
                            next_button.click()
                            logger.info("Clicked Next button again")
                            HumanBehavior.random_delay(3, 4)
                            # Continue loop to check again
                            continue
                        else:
                            logger.warning("Could not find Next button - may be stuck")
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                logger.warning(f"Next button not found on attempt {attempt + 1}. Trying with new proxy...")
                                continue
                            return False, "Could not find Next button on second username prompt. Twitter may be blocking the login flow."
                    else:
                        # Input field is empty or different - might need to re-enter
                        logger.info("Input field is empty or different - re-entering username...")
                        if input_element:
                            input_element.click()
                            HumanBehavior.random_delay(0.5, 1)
                            input_element.clear()
                            HumanBehavior.human_type(input_element, input_value, self.driver)
                            HumanBehavior.random_delay(1, 2)
                            
                            # Click Next again
                            next_button = None
                            for selector_type, selector_value in next_button_selectors:
                                try:
                                    next_button = WebDriverWait(self.driver, 5).until(
                                        EC.element_to_be_clickable((selector_type, selector_value))
                                    )
                                    break
                                except (TimeoutException, NoSuchElementException):
                                    continue
                            
                            if next_button:
                                next_button.click()
                                HumanBehavior.random_delay(3, 4)
                                # Continue loop to check again
                                continue
                            else:
                                if webshare_proxy:
                                    ProxyService.mark_proxy_failure(webshare_proxy)
                                if attempt < max_retries - 1:
                                    logger.warning(f"Next button not found after re-entering on attempt {attempt + 1}. Trying with new proxy...")
                                    continue
                                return False, "Could not find Next button after re-entering username"
                        else:
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                logger.warning(f"Input element not found on attempt {attempt + 1}. Trying with new proxy...")
                                continue
                            return False, "Input element not found - cannot proceed"
                
                # After breaking out of loop, re-check page type one more time
                HumanBehavior.random_delay(1, 2)
                page_info = self._detect_page_type_from_placeholder()
                page_type = page_info['page_type']
                placeholder_text = page_info['placeholder_text']
                input_element = page_info['input_element']
                
                logger.info(f"Final page type after loop: {page_type}, placeholder: {placeholder_text}")
                
                # Check if we need verification (phone/email input) BEFORE password
                logger.info("Checking for verification prompts or input fields...")
                
                # First, check if there's an input field visible (might be verification)
                verification_input = None
                verification_value = None
                
                # Try to find any visible input field that might be for verification
                input_selectors = [
                    (By.CSS_SELECTOR, 'input[type="text"]'),
                    (By.CSS_SELECTOR, 'input[type="tel"]'),
                    (By.CSS_SELECTOR, 'input[autocomplete="tel"]'),
                    (By.CSS_SELECTOR, 'input[autocomplete="email"]'),
                    (By.CSS_SELECTOR, 'input[name="text"]'),
                    (By.XPATH, '//input[@type="text"]'),
                    (By.XPATH, '//input[@type="tel"]'),
                    (By.XPATH, '//input[not(@type="password") and not(@type="hidden")]'),
                ]
                
                for selector_type, selector_value in input_selectors:
                    try:
                        inputs = self.driver.find_elements(selector_type, selector_value)
                        for inp in inputs:
                            if inp.is_displayed() and inp.is_enabled():
                                # Check if this is not the username field (already filled)
                                try:
                                    if inp.get_attribute('value') == username or inp.get_attribute('autocomplete') == 'username':
                                        continue
                                except:
                                    pass
                                verification_input = inp
                                logger.info(f"Found input field using: {selector_value}")
                                break
                        if verification_input:
                            break
                    except Exception:
                        continue
                
                # If we found an input field, check if we need to fill it
                if verification_input and verification_input.is_displayed():
                    logger.info("Input field detected - checking if verification is needed...")
                    
                    # Try to detect what type of verification is needed
                    try:
                        # Check for verification prompt text
                        verification_prompt = self.driver.find_element(By.XPATH, '//span[contains(text(), "unusual activity") or contains(text(), "verify") or contains(text(), "phone") or contains(text(), "email") or contains(text(), "Enter your") or contains(text(), "We sent")]')
                        prompt_text = verification_prompt.text.lower() if verification_prompt else ""
                        
                        if 'phone' in prompt_text or 'mobile' in prompt_text or 'number' in prompt_text or 'sms' in prompt_text:
                            if mobile_number:
                                verification_value = mobile_number
                                logger.info("Twitter is asking for phone number - using provided mobile_number")
                            else:
                                logger.warning("Twitter is asking for phone number but none provided")
                                if webshare_proxy:
                                    ProxyService.mark_proxy_failure(webshare_proxy)
                                if attempt < max_retries - 1:
                                    continue
                                return False, "Twitter requires phone number verification. Please provide mobile_number in the request."
                        elif 'email' in prompt_text:
                            if email:
                                verification_value = email
                                logger.info("Twitter is asking for email - using provided email")
                            else:
                                logger.warning("Twitter is asking for email but none provided")
                                if webshare_proxy:
                                    ProxyService.mark_proxy_failure(webshare_proxy)
                                if attempt < max_retries - 1:
                                    continue
                                return False, "Twitter requires email verification. Please provide email in the request."
                        else:
                            # Generic input field - try email first, then mobile
                            if email:
                                verification_value = email
                                logger.info("Generic input field detected - trying email first")
                            elif mobile_number:
                                verification_value = mobile_number
                                logger.info("Generic input field detected - trying mobile_number")
                    except NoSuchElementException:
                        # No specific prompt found, but input field exists
                        # Try to determine from input attributes
                        input_type = verification_input.get_attribute('type')
                        input_autocomplete = verification_input.get_attribute('autocomplete')
                        
                        if input_autocomplete == 'tel' or input_type == 'tel':
                            if mobile_number:
                                verification_value = mobile_number
                                logger.info("Input field appears to be for phone - using mobile_number")
                            else:
                                if webshare_proxy:
                                    ProxyService.mark_proxy_failure(webshare_proxy)
                                if attempt < max_retries - 1:
                                    continue
                                return False, "Twitter requires phone number verification. Please provide mobile_number in the request."
                        elif input_autocomplete == 'email':
                            if email:
                                verification_value = email
                                logger.info("Input field appears to be for email - using email")
                            else:
                                if webshare_proxy:
                                    ProxyService.mark_proxy_failure(webshare_proxy)
                                if attempt < max_retries - 1:
                                    continue
                                return False, "Twitter requires email verification. Please provide email in the request."
                        else:
                            # Generic text input - try email first, then mobile
                            if email:
                                verification_value = email
                                logger.info("Generic text input detected - trying email")
                            elif mobile_number:
                                verification_value = mobile_number
                                logger.info("Generic text input detected - trying mobile_number")
                    
                    # Fill the input field if we have a value
                    if verification_value:
                        try:
                            logger.info(f"Filling input field with: {verification_value[:3]}***")
                            verification_input.click()
                            HumanBehavior.random_delay(0.5, 1)
                            verification_input.clear()
                            HumanBehavior.human_type(verification_input, verification_value, self.driver)
                            HumanBehavior.random_delay(1, 2)
                            logger.info("Successfully filled verification input field")
                            
                            # Find and click Next/Continue button
                            logger.info("Looking for Next/Continue button after verification input...")
                            next_button_selectors = [
                                (By.XPATH, '//span[text()="Next"]/ancestor::div[@role="button"]'),
                                (By.XPATH, '//span[text()="Continue"]/ancestor::div[@role="button"]'),
                                (By.XPATH, '//div[@role="button"]//span[text()="Next"]'),
                                (By.XPATH, '//div[@role="button"]//span[text()="Continue"]'),
                                (By.XPATH, '//button//span[text()="Next"]'),
                                (By.XPATH, '//button//span[text()="Continue"]'),
                                (By.XPATH, '//button[contains(., "Next")]'),
                                (By.XPATH, '//button[contains(., "Continue")]'),
                                (By.XPATH, '//div[@role="button" and contains(., "Next")]'),
                                (By.XPATH, '//div[@role="button" and contains(., "Continue")]'),
                            ]
                            
                            next_button = None
                            for selector_type, selector_value in next_button_selectors:
                                try:
                                    next_button = WebDriverWait(self.driver, 5).until(
                                        EC.element_to_be_clickable((selector_type, selector_value))
                                    )
                                    logger.info(f"Found Next/Continue button using: {selector_value}")
                                    break
                                except (TimeoutException, NoSuchElementException):
                                    continue
                            
                            if not next_button:
                                # Try finding by text
                                try:
                                    buttons = self.driver.find_elements(By.XPATH, '//div[@role="button"] | //button')
                                    for btn in buttons:
                                        if btn.is_displayed() and btn.is_enabled():
                                            btn_text = btn.text.lower()
                                            if 'next' in btn_text or 'continue' in btn_text:
                                                next_button = btn
                                                logger.info(f"Found Next/Continue button by text: {btn.text}")
                                                break
                                except Exception as e:
                                    logger.warning(f"Error finding button by text: {str(e)}")
                            
                            if next_button:
                                next_button.click()
                                logger.info("Clicked Next/Continue button after verification")
                                HumanBehavior.random_delay(2, 4)
                                
                                # Log URL after clicking
                                current_url = self.driver.current_url
                                logger.info(f"=== SELENIUM URL AFTER VERIFICATION ===")
                                logger.info(f"URL: {current_url}")
                                logger.info(f"======================================")
                            else:
                                logger.warning("Could not find Next/Continue button - trying Enter key")
                                verification_input.send_keys(Keys.RETURN)
                                HumanBehavior.random_delay(2, 4)
                        except Exception as e:
                            logger.error(f"Error filling verification input: {str(e)}")
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                logger.warning(f"Verification input error on attempt {attempt + 1}. Trying with new proxy...")
                                continue
                            return False, f"Error during verification input: {str(e)}"
                else:
                    logger.warning("Input field detected but no email or mobile_number provided")
                    if webshare_proxy:
                        ProxyService.mark_proxy_failure(webshare_proxy)
                    if attempt < max_retries - 1:
                        logger.warning(f"Verification required but no credentials on attempt {attempt + 1}. Trying with new proxy...")
                        continue
                    return False, "Twitter requires verification (email or phone). Please provide email or mobile_number in the request."
                
                # Note: The loop above already handled initial_login page type
                # Now we proceed with verification or password pages
                # Handle based on detected page type (should not be initial_login at this point)
                if page_type == 'initial_login':
                    # This should not happen after the loop, but handle it just in case
                    logger.error("Still on initial_login page after loop - this should not happen")
                    if webshare_proxy:
                        ProxyService.mark_proxy_failure(webshare_proxy)
                    if attempt < max_retries - 1:
                        logger.warning(f"Still on initial login page on attempt {attempt + 1}. Trying with new proxy...")
                        continue
                    return False, "Unable to progress past initial login page. Twitter may be blocking the login flow."
                
                elif page_type == 'verification':
                    logger.info("=== VERIFICATION PAGE DETECTED (from placeholder text) ===")
                    verification_input = input_element
                    verification_type = page_info.get('verification_type', 'generic')
                    
                    # Determine what to enter based on placeholder/autocomplete
                    verification_value = None
                    
                    if verification_type == 'phone' or 'phone' in (placeholder_text or '').lower():
                        if mobile_number:
                            verification_value = mobile_number
                            logger.info("Placeholder indicates phone - using mobile_number")
                        else:
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                continue
                            return False, f"Twitter is asking for phone verification (placeholder: '{placeholder_text}'). Please provide mobile_number."
                    elif verification_type == 'email' or 'email' in (placeholder_text or '').lower():
                        if email:
                            verification_value = email
                            logger.info("Placeholder indicates email - using email")
                        else:
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                continue
                            return False, f"Twitter is asking for email verification (placeholder: '{placeholder_text}'). Please provide email."
                    else:
                        # Generic verification - try email first, then mobile
                        if email:
                            verification_value = email
                            logger.info(f"Generic verification input (placeholder: '{placeholder_text}') - trying email")
                        elif mobile_number:
                            verification_value = mobile_number
                            logger.info(f"Generic verification input (placeholder: '{placeholder_text}') - trying mobile_number")
                        else:
                            if webshare_proxy:
                                ProxyService.mark_proxy_failure(webshare_proxy)
                            if attempt < max_retries - 1:
                                continue
                            return False, f"Twitter requires verification (placeholder: '{placeholder_text}'). Please provide email or mobile_number."
                    
                    if verification_value and verification_input:
                        # Fill the verification input
                        logger.info(f"Filling verification input (placeholder: '{placeholder_text}') with: {verification_value[:3]}***")
                        verification_input.click()
                        HumanBehavior.random_delay(0.5, 1)
                        verification_input.clear()
                        HumanBehavior.human_type(verification_input, verification_value, self.driver)
                        HumanBehavior.random_delay(1, 2)
                        
                        # Click Next/Continue button
                        logger.info("Looking for Next/Continue button after verification...")
                        next_button = None
                        next_button_selectors = [
                            (By.XPATH, '//span[text()="Next"]/ancestor::div[@role="button"]'),
                            (By.XPATH, '//span[text()="Continue"]/ancestor::div[@role="button"]'),
                            (By.XPATH, '//div[@role="button"]//span[text()="Next"]'),
                            (By.XPATH, '//div[@role="button"]//span[text()="Continue"]'),
                            (By.XPATH, '//button//span[text()="Next"]'),
                            (By.XPATH, '//button//span[text()="Continue"]'),
                        ]
                        
                        for selector_type, selector_value in next_button_selectors:
                            try:
                                next_button = WebDriverWait(self.driver, 5).until(
                                    EC.element_to_be_clickable((selector_type, selector_value))
                                )
                                logger.info(f"Found Next/Continue button: {selector_value}")
                                break
                            except (TimeoutException, NoSuchElementException):
                                continue
                        
                        if next_button:
                            next_button.click()
                            logger.info("Clicked Next/Continue after verification")
                            HumanBehavior.random_delay(3, 4)
                            current_url = self.driver.current_url
                            logger.info(f"URL after verification Next: {current_url}")
                            
                            # Check again what page we're on after verification
                            logger.info("Re-checking page type after verification...")
                            page_info = self._detect_page_type_from_placeholder()
                            page_type = page_info['page_type']
                            placeholder_text = page_info['placeholder_text']
                            logger.info(f"Page type after verification: {page_type}, placeholder: {placeholder_text}")
                        else:
                            logger.warning("Could not find Next button - trying Enter key")
                            verification_input.send_keys(Keys.RETURN)
                            HumanBehavior.random_delay(3, 4)
                            # Re-check page type
                            page_info = self._detect_page_type_from_placeholder()
                            page_type = page_info['page_type']
                            placeholder_text = page_info['placeholder_text']
                
                # NOW check if password field exists - ONLY if page type is 'password'
                if page_type == 'password':
                    logger.info("=== PASSWORD PAGE DETECTED (from placeholder text) ===")
                    password_input = input_element
                    
                    if not password_input:
                        # Fallback: try to find password input
                        try:
                            password_inputs = self.driver.find_elements(By.XPATH, '//input[@type="password"]')
                            visible_password = [p for p in password_inputs if p.is_displayed() and p.is_enabled()]
                            if visible_password:
                                password_input = visible_password[0]
                                logger.info("Found password input using fallback")
                        except:
                            pass
                else:
                    # Not a password page - check what we're actually looking at
                    logger.warning(f"Page type is '{page_type}', not 'password'. Checking if password field exists anyway...")
                    password_input = None
                    
                    # Check if password field actually exists
                    try:
                        password_inputs = self.driver.find_elements(By.XPATH, '//input[@type="password"]')
                        visible_password = [p for p in password_inputs if p.is_displayed() and p.is_enabled()]
                        if visible_password:
                            password_input = visible_password[0]
                            logger.info("Password field found despite page type detection - proceeding")
                            page_type = 'password'  # Update page type
                    except:
                        pass
                
                # If no password field found, return error with details
                if not password_input:
                    current_url = self.driver.current_url
                    logger.error("=== NO PASSWORD FIELD FOUND ===")
                    logger.error(f"URL: {current_url}")
                    logger.error(f"Detected page type: {page_type}")
                    logger.error(f"Placeholder text: {placeholder_text}")
                    try:
                        logger.error(f"Title: {self.driver.title}")
                        # Check what inputs are on the page
                        all_inputs = self.driver.find_elements(By.XPATH, '//input')
                        logger.error(f"Inputs on page: {len(all_inputs)}")
                        for i, inp in enumerate(all_inputs[:5]):
                            if inp.is_displayed():
                                logger.error(f"  Input {i+1}: type='{inp.get_attribute('type')}', placeholder='{inp.get_attribute('placeholder')}', name='{inp.get_attribute('name')}'")
                    except:
                        pass
                    logger.error(f"=================================")
                    if webshare_proxy:
                        ProxyService.mark_proxy_failure(webshare_proxy)
                    if attempt < max_retries - 1:
                        logger.warning(f"No password field found on attempt {attempt + 1}. Trying with new proxy...")
                        continue
                    return False, f"No password field found. Page type: {page_type}, Placeholder: '{placeholder_text}'. Current URL: {current_url}. Twitter may require additional steps."
                
                HumanBehavior.random_mouse_movement(self.driver)
                HumanBehavior.random_wait_before_action()
                
                # Type password
                logger.info("Entering password...")
                password_input.click()
                HumanBehavior.random_delay(0.5, 1)
                HumanBehavior.human_type(password_input, password, self.driver)
                HumanBehavior.random_delay(1, 2)
                logger.info("Password entered successfully")
                
                # Click login button - try multiple selectors
                logger.info("Looking for Login button...")
                login_button = None
                login_button_selectors = [
                    (By.XPATH, '//span[text()="Log in"]/ancestor::div[@role="button"]'),
                    (By.XPATH, '//div[@role="button"]//span[text()="Log in"]'),
                    (By.XPATH, '//button//span[text()="Log in"]'),
                    (By.XPATH, '//span[contains(text(), "Log in")]/ancestor::div[@role="button"]'),
                    (By.XPATH, '//div[@data-testid="LoginForm_Login_Button"]'),
                    (By.XPATH, '//button[@data-testid="LoginForm_Login_Button"]'),
                    (By.XPATH, '//div[@role="button" and contains(., "Log in")]'),
                    (By.XPATH, '//button[contains(., "Log in")]'),
                ]
                
                for selector_type, selector_value in login_button_selectors:
                    try:
                        login_button = WebDriverWait(self.driver, 3).until(
                            EC.element_to_be_clickable((selector_type, selector_value))
                        )
                        logger.info(f"Found Login button using selector: {selector_value}")
                        break
                    except (TimeoutException, NoSuchElementException):
                        continue
                
                if not login_button:
                    # Last resort: try to find any button with "Log in" text
                    try:
                        buttons = self.driver.find_elements(By.XPATH, '//div[@role="button"] | //button')
                        for btn in buttons:
                            if btn.is_displayed() and btn.is_enabled():
                                btn_text = btn.text.lower()
                                if 'log in' in btn_text or 'login' in btn_text:
                                    login_button = btn
                                    logger.info(f"Found Login button by text: {btn.text}")
                                    break
                    except Exception as e:
                        logger.warning(f"Error finding login button by text: {str(e)}")
                
                if not login_button:
                    logger.error("Could not find Login button. Available buttons on page:")
                    try:
                        buttons = self.driver.find_elements(By.XPATH, '//div[@role="button"] | //button')
                        for i, btn in enumerate(buttons[:5]):  # Show first 5 buttons
                            logger.error(f"  Button {i+1}: text='{btn.text}', testid='{btn.get_attribute('data-testid')}'")
                    except:
                        pass
                    if webshare_proxy:
                        ProxyService.mark_proxy_failure(webshare_proxy)
                    if attempt < max_retries - 1:
                        logger.warning(f"Login button not found on attempt {attempt + 1}. Trying with new proxy...")
                        continue
                    return False, "Could not find Login button after entering password. Twitter page structure may have changed."
                
                login_button.click()
                logger.info("Clicked Login button")
                HumanBehavior.random_delay(3, 5)
                
                # Verify login success
                current_url = self.driver.current_url
                logger.info(f"=== SELENIUM URL AFTER LOGIN ATTEMPT ===")
                logger.info(f"URL: {current_url}")
                logger.info(f"Title: {self.driver.title}")
                logger.info(f"=========================================")
                
                if "home" in current_url.lower() or ("twitter.com" in current_url and "login" not in current_url):
                    logger.info("Login successful - redirected to home page")
                    if webshare_proxy:
                        ProxyService.mark_proxy_success(webshare_proxy)
                    return True, "Login successful"
                else:
                    # Check for error messages
                    logger.warning(f"Login verification failed. Current URL: {current_url}")
                    try:
                        error_element = self.driver.find_element(By.XPATH, '//span[contains(text(), "incorrect") or contains(text(), "error") or contains(text(), "wrong")]')
                        error_text = error_element.text if error_element else "Login failed"
                        logger.error(f"Found error message: {error_text}")
                        if webshare_proxy:
                            ProxyService.mark_proxy_failure(webshare_proxy)
                        if attempt < max_retries - 1:
                            logger.warning(f"Login failed on attempt {attempt + 1}. Trying with new proxy...")
                            continue
                        return False, error_text
                    except NoSuchElementException:
                        # Try to get page title or any visible error
                        try:
                            page_title = self.driver.title
                            logger.warning(f"Page title: {page_title}")
                        except:
                            pass
                        if webshare_proxy:
                            ProxyService.mark_proxy_failure(webshare_proxy)
                        if attempt < max_retries - 1:
                            logger.warning(f"Login verification failed on attempt {attempt + 1}. Trying with new proxy...")
                            continue
                        return False, f"Login verification failed. Current URL: {current_url}"
            
            except TimeoutException as e:
                logger.error(f"TimeoutException during login: {str(e)}")
                if webshare_proxy:
                    ProxyService.mark_proxy_failure(webshare_proxy)
                if attempt < max_retries - 1:
                    logger.warning(f"Timeout on attempt {attempt + 1}. Trying with new proxy...")
                    continue
                return False, f"Login timeout: {str(e)}"
            except Exception as e:
                logger.error(f"Exception during login: {str(e)}", exc_info=True)
                if webshare_proxy:
                    ProxyService.mark_proxy_failure(webshare_proxy)
                if attempt < max_retries - 1:
                    logger.warning(f"Exception on attempt {attempt + 1}. Trying with new proxy...")
                    continue
                return False, f"Login error: {str(e)}"
        
        # If we get here, all retries failed
        logger.error("All login attempts failed with all proxies")
        return False, "Login failed after all retry attempts with different proxies"
    
    def scrape_tweets(self, username=None, max_tweets=10):
        """Scrape tweets from Twitter"""
        import logging
        logger = logging.getLogger(__name__)
        
        if not self.driver:
            return False, "Driver not initialized. Please login first."
        
        try:
            if username:
                # Navigate to user's profile
                profile_url = f"https://twitter.com/{username}"
                logger.info(f"=== SELENIUM NAVIGATING TO PROFILE ===")
                logger.info(f"URL: {profile_url}")
                logger.info(f"=====================================")
                self.driver.get(profile_url)
            else:
                # Stay on current page (home feed)
                current_url = self.driver.current_url
                logger.info(f"=== SELENIUM CURRENT URL (HOME FEED) ===")
                logger.info(f"URL: {current_url}")
                logger.info(f"========================================")
            
            HumanBehavior.random_delay(2, 4)
            current_url = self.driver.current_url
            logger.info(f"=== SELENIUM URL AFTER NAVIGATION/DELAY ===")
            logger.info(f"URL: {current_url}")
            logger.info(f"Title: {self.driver.title}")
            logger.info(f"============================================")
            HumanBehavior.simulate_reading(self.driver)
            
            tweets = []
            scroll_count = 0
            max_scrolls = 5
            
            while len(tweets) < max_tweets and scroll_count < max_scrolls:
                # Find tweet elements
                tweet_elements = self.driver.find_elements(
                    By.CSS_SELECTOR, 
                    'article[data-testid="tweet"]'
                )
                
                for tweet_element in tweet_elements:
                    if len(tweets) >= max_tweets:
                        break
                    
                    try:
                        # Extract tweet data
                        tweet_data = self._extract_tweet_data(tweet_element)
                        if tweet_data:
                            tweets.append(tweet_data)
                    except Exception as e:
                        print(f"Error extracting tweet: {str(e)}")
                        continue
                
                # Scroll down for more tweets
                if len(tweets) < max_tweets:
                    HumanBehavior.random_scroll(self.driver)
                    HumanBehavior.random_delay(2, 3)
                    scroll_count += 1
            
            return True, tweets
        
        except Exception as e:
            return False, f"Scraping error: {str(e)}"
    
    def scrape_tweets_by_hashtag(self, hashtags, max_tweets_per_hashtag=50, hours_back=48):
        """Scrape tweets by hashtag(s) from the last N hours
        
        Args:
            hashtags: List of hashtags (e.g., ['nifty50', 'sensex']) or single hashtag string
            max_tweets_per_hashtag: Maximum tweets to scrape per hashtag
            hours_back: Number of hours to look back (default 48)
        
        Returns:
            tuple: (success: bool, tweets: list or error_message: str)
        """
        import logging
        from datetime import datetime, timedelta
        logger = logging.getLogger(__name__)
        
        # Create driver if not already created (no login required for public search)
        # Force Firefox for scraping
        if not self.driver:
            logger.info("Driver not initialized. Creating Firefox driver for public hashtag search...")
            # Force Firefox for scraping
            original_browser = self.browser
            self.browser = 'firefox'
            if not self._create_driver():
                # Try Chrome as fallback
                logger.warning("Firefox failed, trying Chrome...")
                self.browser = 'chrome'
                if not self._create_driver():
                    self.browser = original_browser
                    return False, "Failed to create browser driver (both Firefox and Chrome failed)"
            self.browser = original_browser  # Restore original setting
        
        # Convert single hashtag to list
        if isinstance(hashtags, str):
            hashtags = [hashtags]
        
        # Remove # if present
        hashtags = [h.replace('#', '') if h.startswith('#') else h for h in hashtags]
        
        all_tweets = []
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        try:
            for hashtag in hashtags:
                logger.info(f"Scraping tweets for hashtag: #{hashtag}")
                
                # Navigate to hashtag search page
                search_url = f"https://twitter.com/search?q=%23{hashtag}&src=hashtag_click&f=live"
                logger.info(f"Navigating to: {search_url}")
                self.driver.get(search_url)
                HumanBehavior.random_delay(3, 5)
                
                # Wait for tweets to load
                try:
                    WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'article[data-testid="tweet"]'))
                    )
                except TimeoutException:
                    logger.warning(f"No tweets found for #{hashtag}")
                    continue
                
                HumanBehavior.simulate_reading(self.driver)
                
                tweets_for_hashtag = []
                scroll_count = 0
                max_scrolls = 20  # More scrolls for hashtag search
                last_tweet_time = None
                
                while len(tweets_for_hashtag) < max_tweets_per_hashtag and scroll_count < max_scrolls:
                    # Find tweet elements
                    tweet_elements = self.driver.find_elements(
                        By.CSS_SELECTOR, 
                        'article[data-testid="tweet"]'
                    )
                    
                    new_tweets_found = False
                    
                    for tweet_element in tweet_elements:
                        if len(tweets_for_hashtag) >= max_tweets_per_hashtag:
                            break
                        
                        try:
                            # Extract tweet data
                            tweet_data = self._extract_tweet_data_with_time(tweet_element, hashtag)
                            if tweet_data:
                                # Check if tweet is within time range
                                tweet_time = tweet_data.get('timestamp')
                                if tweet_time:
                                    if tweet_time < cutoff_time:
                                        logger.info(f"Reached tweets older than {hours_back} hours for #{hashtag}")
                                        # Stop scrolling if we've gone past the time limit
                                        if last_tweet_time and tweet_time < last_tweet_time:
                                            scroll_count = max_scrolls  # Force exit
                                            break
                                    
                                    last_tweet_time = tweet_time
                                
                                # Only add if within time range or if we can't determine time
                                if not tweet_time or tweet_time >= cutoff_time:
                                    # Check for duplicates
                                    if not any(t.get('content') == tweet_data.get('content') and 
                                              t.get('username') == tweet_data.get('username') 
                                              for t in tweets_for_hashtag):
                                        tweets_for_hashtag.append(tweet_data)
                                        new_tweets_found = True
                        except Exception as e:
                            logger.debug(f"Error extracting tweet: {str(e)}")
                            continue
                    
                    # If no new tweets found, we might have reached the end
                    if not new_tweets_found and scroll_count > 5:
                        logger.info(f"No new tweets found for #{hashtag} after {scroll_count} scrolls")
                        break
                    
                    # Scroll down for more tweets
                    if len(tweets_for_hashtag) < max_tweets_per_hashtag:
                        HumanBehavior.random_scroll(self.driver)
                        HumanBehavior.random_delay(2, 4)
                        scroll_count += 1
                
                logger.info(f"Scraped {len(tweets_for_hashtag)} tweets for #{hashtag}")
                all_tweets.extend(tweets_for_hashtag)
                
                # Small delay between hashtags
                if hashtag != hashtags[-1]:
                    HumanBehavior.random_delay(2, 4)
            
            logger.info(f"Total tweets scraped: {len(all_tweets)}")
            return True, all_tweets
        
        except Exception as e:
            logger.error(f"Error scraping hashtags: {str(e)}")
            return False, f"Scraping error: {str(e)}"
    
    def _extract_tweet_data_with_time(self, tweet_element, hashtag=None):
        """Extract data from a tweet element including timestamp"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            # Extract username
            try:
                username_elem = tweet_element.find_element(
                    By.CSS_SELECTOR, 
                    'div[data-testid="User-Name"] a'
                )
                username = username_elem.get_attribute('href').split('/')[-1]
            except:
                username = "unknown"
            
            # Extract tweet text
            try:
                text_elem = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'div[data-testid="tweetText"]'
                )
                content = text_elem.text
            except:
                content = ""
            
            # Extract timestamp
            timestamp = None
            try:
                time_elem = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'time'
                )
                datetime_str = time_elem.get_attribute('datetime')
                if datetime_str:
                    from datetime import datetime
                    timestamp = datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
            except:
                pass
            
            # Extract tweet ID
            tweet_id = None
            try:
                tweet_link = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'a[href*="/status/"]'
                )
                href = tweet_link.get_attribute('href')
                if '/status/' in href:
                    tweet_id = href.split('/status/')[-1].split('?')[0]
            except:
                pass
            
            # Extract engagement metrics
            try:
                like_elem = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'button[data-testid="like"]'
                )
                likes = like_elem.get_attribute('aria-label') or '0'
                likes = ''.join(filter(str.isdigit, likes)) or '0'
            except:
                likes = '0'
            
            try:
                retweet_elem = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'button[data-testid="retweet"]'
                )
                retweets = retweet_elem.get_attribute('aria-label') or '0'
                retweets = ''.join(filter(str.isdigit, retweets)) or '0'
            except:
                retweets = '0'
            
            try:
                reply_elem = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'button[data-testid="reply"]'
                )
                replies = reply_elem.get_attribute('aria-label') or '0'
                replies = ''.join(filter(str.isdigit, replies)) or '0'
            except:
                replies = '0'
            
            return {
                'username': username,
                'content': content,
                'hashtag': hashtag,
                'tweet_id': tweet_id,
                'timestamp': timestamp,
                'likes': int(likes) if likes else 0,
                'retweets': int(retweets) if retweets else 0,
                'replies': int(replies) if replies else 0,
            }
        except Exception as e:
            logger.debug(f"Error in _extract_tweet_data_with_time: {str(e)}")
            return None
    
    def _extract_tweet_data(self, tweet_element):
        """Extract data from a tweet element"""
        try:
            # Extract username
            username_elem = tweet_element.find_element(
                By.CSS_SELECTOR, 
                'div[data-testid="User-Name"] a'
            )
            username = username_elem.get_attribute('href').split('/')[-1]
            
            # Extract tweet text
            text_elem = tweet_element.find_element(
                By.CSS_SELECTOR,
                'div[data-testid="tweetText"]'
            )
            content = text_elem.text
            
            # Extract engagement metrics
            try:
                like_elem = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'button[data-testid="like"]'
                )
                likes = like_elem.get_attribute('aria-label') or '0'
                # Extract number from string like "1,234 likes"
                likes = ''.join(filter(str.isdigit, likes)) or '0'
            except:
                likes = '0'
            
            try:
                retweet_elem = tweet_element.find_element(
                    By.CSS_SELECTOR,
                    'button[data-testid="retweet"]'
                )
                retweets = retweet_elem.get_attribute('aria-label') or '0'
                retweets = ''.join(filter(str.isdigit, retweets)) or '0'
            except:
                retweets = '0'
            
            return {
                'username': username,
                'content': content,
                'likes': int(likes) if likes else 0,
                'retweets': int(retweets) if retweets else 0,
            }
        except Exception as e:
            print(f"Error in _extract_tweet_data: {str(e)}")
            return None
    
    def close(self):
        """Close the browser driver"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

